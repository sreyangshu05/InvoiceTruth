"""Razorpay Payment Gateway Provider Adapter.

Razorpay API Integration - Free Test Mode

Documentation: https://razorpay.com/docs/api/
Test Mode: Free, unlimited
Production: Pay-as-you-go pricing

Supported Features:
- Payments
- Refunds
- Settlements
- Webhooks
- Customers
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from pydantic import BaseModel

from invoicetruth.integrationhub.sdk.base import (
    AuthResult,
    ConnectionValidationResult,
    DiscoveredAccount,
    ProviderAdapter,
    ProviderCapability,
    ProviderConfigurationError,
    ProviderError,
    ProviderHealth,
    ProviderRateLimitError,
    ProviderUnavailableError,
    RetrievalResult,
    SyncResult,
    WebhookRegistrationResult,
    WebhookVerificationResult,
)

_logger = logging.getLogger(__name__)


# =============================================================================
# RAZORPAY DATA MODELS
# =============================================================================


class RazorpayConfig(BaseModel):
    key_id: str
    key_secret: str
    webhook_secret: str | None = None
    environment: str = "test"  # test, production


class RazorpayPayment(BaseModel):
    id: str
    entity: str = "payment"
    amount: int
    currency: str
    status: str
    method: str | None = None
    description: str | None = None
    email: str | None = None
    contact: str | None = None
    created_at: int
    captured: bool = False


class RazorpayRefund(BaseModel):
    id: str
    entity: str = "refund"
    amount: int
    currency: str
    payment_id: str
    status: str
    speed_processed: str | None = None


class RazorpaySettlement(BaseModel):
    id: str
    entity: str = "settlement"
    amount: int
    currency: str
    status: str
    utr: str | None = None
    on_behalf_of: str | None = None
    created_at: int


class RazorpayCustomer(BaseModel):
    id: str
    entity: str = "customer"
    name: str | None = None
    email: str | None = None
    contact: str | None = None
    gstin: str | None = None
    notes: dict[str, Any] | None = None


# =============================================================================
# RAZORPAY PROVIDER ADAPTER
# =============================================================================


class RazorpayProvider(ProviderAdapter):
    """Razorpay payment gateway provider adapter with free test mode."""

    BASE_URLS = {
        "test": "https://api.razorpay.com/v1",
        "production": "https://api.razorpay.com/v1",
    }

    def __init__(self, config: RazorpayConfig | None = None):
        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._connection_clients: dict[str, httpx.AsyncClient] = {}
        self._connection_api_keys: dict[str, tuple[str, str]] = {}
        self._connection_client_keys: dict[str, tuple[str, str]] = {}

    def set_connection_api_key(self, connection_id: UUID, api_key: str) -> None:
        key_id, separator, key_secret = api_key.partition(":")
        if separator:
            self._connection_api_keys[str(connection_id)] = (key_id, key_secret)

    @property
    def provider_name(self) -> str:
        return "razorpay"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="razorpay",
            category="payment_gateway",
            auth_methods=frozenset(["api_key"]),
            supported_countries=frozenset(["IN"]),
            supported_currencies=frozenset(["INR"]),
            supported_resources=frozenset(
                [
                    "payment_gateway_account",
                    "transaction",
                    "refund",
                    "settlement",
                    "customer",
                ]
            ),
            supports_webhooks=True,
            supported_webhook_events=frozenset(
                [
                    "payment.captured",
                    "payment.failed",
                    "refund.created",
                    "refund.processed",
                    "settlement.created",
                    "settlement.processed",
                ]
            ),
            supports_historical_sync=True,
            max_historical_days=3650,
            rate_limit_rpm=100,
            rate_limit_rpd=100000,
            sandbox_available=True,  # Free test mode
            estimated_cost_per_sync="0.00",  # Free test mode
            cost_currency="INR",
        )

    @property
    def supported_capabilities(self) -> list[str]:
        return [
            "authentication",
            "connection_validator",
            "account_discovery",
            "resource_retrieval",
            "transaction_retrieval",
            "synchronization",
            "webhook_registration",
            "webhook_verification",
        ]

    # =========================================================================
    # LIFECYCLE
    # =========================================================================

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            base_url = self.BASE_URLS.get(
                self._config.environment if self._config else "test", self.BASE_URLS["test"]
            )
            if not self._config:
                raise ProviderConfigurationError(
                    provider=self.provider_name,
                    operation="get_client",
                    details={"error": "Razorpay configuration not initialized"},
                )
            self._client = httpx.AsyncClient(
                base_url=base_url,
                timeout=30.0,
                auth=(self._config.key_id, self._config.key_secret),
                headers={
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def close(self) -> None:
        for client in self._connection_clients.values():
            await client.aclose()
        self._connection_clients.clear()
        self._connection_client_keys.clear()
        if self._client:
            await self._client.aclose()
            self._client = None

    # =========================================================================
    # AUTHENTICATION (API Key)
    # =========================================================================

    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        """Validate Razorpay API key by fetching account info."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Razorpay uses key_id as username and key_secret as password
                parts = api_key.split(":")
                if len(parts) != 2:
                    return ConnectionValidationResult(
                        valid=False, error="Invalid API key format (use key_id:key_secret)"
                    )

                response = await client.get(
                    "https://api.razorpay.com/v1/account",
                    auth=(parts[0], parts[1]),
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()
                return ConnectionValidationResult(
                    valid=True,
                    provider_user_id=data.get("id"),
                    provider_org_id=data.get("id"),
                    available_scopes=["payments", "refunds", "settlements"],
                    granted_scopes=["payments", "refunds", "settlements"],
                )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def initiate_oauth(
        self,
        connection_id: UUID,
        redirect_uri: str,
        scopes: list[str],
        state: str,
        pkce_challenge: str | None = None,
        pkce_challenge_method: str | None = None,
    ) -> str:
        raise ProviderError(
            message="Razorpay uses API keys, not OAuth2",
            provider=self.provider_name,
            operation="initiate_oauth",
            error_class="ConfigurationError",
            retryable=False,
        )

    async def exchange_authorization_code(
        self,
        connection_id: UUID,
        code: str,
        redirect_uri: str,
        pkce_verifier: str | None = None,
    ) -> AuthResult:
        raise ProviderError(
            message="Razorpay uses API keys, not OAuth2",
            provider=self.provider_name,
            operation="exchange_authorization_code",
            error_class="ConfigurationError",
            retryable=False,
        )

    async def refresh_tokens(
        self,
        connection_id: UUID,
        refresh_token: str,
    ) -> AuthResult:
        """Razorpay doesn't use OAuth2 refresh tokens. This is a no-op for API key auth."""
        return AuthResult(
            success=True,
            access_token=None,
            refresh_token=None,
            error="Razorpay uses API keys, not OAuth2 refresh tokens",
        )

    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        """Razorpay API keys can be revoked via dashboard. This is a no-op for API key auth."""
        return True

    # =========================================================================
    # CONNECTION VALIDATION
    # =========================================================================

    async def _get_client(self, connection_id: UUID | None = None) -> httpx.AsyncClient:
        auth = self._connection_api_keys.get(str(connection_id)) if connection_id else None
        if auth and connection_id:
            connection_key = str(connection_id)
            client = self._connection_clients.get(connection_key)
            if client is not None and self._connection_client_keys.get(connection_key) != auth:
                await client.aclose()
                self._connection_clients.pop(connection_key, None)
                self._connection_client_keys.pop(connection_key, None)
                client = None
            if client is None:
                base_url = self.BASE_URLS.get(
                    self._config.environment if self._config else "test", self.BASE_URLS["test"]
                )
                client = httpx.AsyncClient(
                    base_url=base_url,
                    timeout=30.0,
                    auth=auth,
                    headers={"Content-Type": "application/json"},
                )
                self._connection_clients[connection_key] = client
                self._connection_client_keys[connection_key] = auth
            return client
        if self._client is None:
            base_url = self.BASE_URLS.get(
                self._config.environment if self._config else "test", self.BASE_URLS["test"]
            )
            if not self._config or not self._config.key_id or not self._config.key_secret:
                raise ProviderConfigurationError(
                    provider=self.provider_name,
                    operation="get_client",
                    details={"error": "Razorpay configuration not initialized"},
                )
            self._client = httpx.AsyncClient(
                base_url=base_url,
                timeout=30.0,
                auth=(self._config.key_id, self._config.key_secret),
                headers={
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        try:
            client = await self._get_client(connection_id)
            response = await client.get("/payments", params={"count": 1})
            response.raise_for_status()
            return ConnectionValidationResult(
                valid=True,
                provider_user_id=None,
                provider_org_id=connection_id,
                available_scopes=["payments", "refunds", "settlements"],
                granted_scopes=["payments", "refunds", "settlements"],
            )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        return ["payments", "refunds", "settlements"]

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        return True

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        """Get Razorpay account info as 'account'."""
        client = await self._get_client(connection_id)
        try:
            response = await client.get("/account")
            response.raise_for_status()
            data = response.json()

            return [
                DiscoveredAccount(
                    external_id="razorpay_account",
                    name=f"Razorpay Account ({data.get('business_name', 'Test Business')})",
                    account_type="payment_gateway",
                    currency="INR",
                    status="active",
                    metadata={"business_name": data.get("business_name")},
                    available_balances={},
                )
            ]
        except Exception as e:
            raise ProviderError(
                message=f"Failed to discover accounts: {e}",
                provider=self.provider_name,
                operation="discover_accounts",
                error_class="ProviderError",
            ) from e

    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        return None

    # =========================================================================
    # RESOURCE RETRIEVAL
    # =========================================================================

    async def list_resources(
        self,
        connection_id: UUID,
        resource_type: str,
        *,
        cursor: str | None = None,
        limit: int = 100,
        filters: dict[str, Any] | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> RetrievalResult:
        client = await self._get_client(connection_id)
        params = {"count": min(limit, 100)}
        if cursor:
            params["from"] = cursor
        if date_from:
            params["from"] = int(date_from.timestamp())
        if date_to:
            params["to"] = int(date_to.timestamp())
        if filters:
            params.update(filters)

        endpoint_map = {
            "transaction": "/payments",
            "refund": "/refunds",
            "settlement": "/settlements",
        }
        endpoint = endpoint_map.get(resource_type)
        if not endpoint:
            return RetrievalResult(resources=[], has_more=False)

        try:
            client = await self._get_client(connection_id)
            response = await client.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            return RetrievalResult(
                resources=data.get("items", []),
                next_cursor=data.get("next") if "next" in data else None,
                has_more=data.get("next") is not None,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_razorpay_error(e, "list_resources") from e

    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        endpoint_map = {
            "transaction": f"/payments/{external_id}",
            "refund": f"/refunds/{external_id}",
            "settlement": f"/settlements/{external_id}",
        }
        endpoint = endpoint_map.get(resource_type)
        if not endpoint:
            return None

        client = await self._get_client(connection_id)
        try:
            response = await client.get(endpoint)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise self._handle_razorpay_error(e, "get_resource") from e

    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        return 0

    # =========================================================================
    # TRANSACTION RETRIEVAL
    # =========================================================================

    async def list_transactions(
        self,
        connection_id: UUID,
        account_external_id: str,
        *,
        cursor: str | None = None,
        limit: int = 100,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        include_pending: bool = False,
    ) -> RetrievalResult:
        filters = {}
        if date_from:
            filters["from"] = int(date_from.timestamp())
        if date_to:
            filters["to"] = int(date_to.timestamp())
        return await self.list_resources(
            connection_id,
            "transaction",
            cursor=cursor,
            limit=limit,
            filters=filters,
            date_from=date_from,
            date_to=date_to,
        )

    async def get_transaction(
        self,
        connection_id: UUID,
        account_external_id: str,
        transaction_external_id: str,
    ) -> dict[str, Any] | None:
        return await self.get_resource(connection_id, "transaction", transaction_external_id)

    async def get_account_balances(
        self,
        connection_id: UUID,
        account_external_id: str,
    ) -> dict[str, Any]:
        return {}

    # =========================================================================
    # SYNCHRONIZATION
    # =========================================================================

    async def sync_incremental(
        self,
        connection_id: UUID,
        resource_types: list[str],
        checkpoint: str | None = None,
        date_from: datetime | None = None,
    ) -> SyncResult:
        total_created = 0
        errors = []

        for resource_type in resource_types:
            try:
                result = await self.list_resources(connection_id, resource_type, limit=1000)
                total_created += len(result.resources)
            except Exception as e:
                errors.append({"resource_type": resource_type, "error": str(e)})

        return SyncResult(
            records_processed=total_created,
            records_created=total_created,
            checkpoint=datetime.now(UTC).isoformat(),
            checkpoint_type="timestamp",
            errors=errors,
        )

    async def sync_full(
        self,
        connection_id: UUID,
        resource_types: list[str],
        date_from: datetime | None = None,
    ) -> SyncResult:
        return await self.sync_incremental(connection_id, resource_types, date_from=date_from)

    async def get_sync_checkpoint(self, connection_id: UUID, resource_type: str) -> str | None:
        return None

    async def validate_checkpoint(
        self, connection_id: UUID, resource_type: str, checkpoint: str
    ) -> bool:
        return True

    # =========================================================================
    # WEBHOOKS
    # =========================================================================

    async def register_webhook(
        self,
        connection_id: UUID,
        callback_url: str,
        events: list[str],
        secret: str | None = None,
    ) -> WebhookRegistrationResult:
        return WebhookRegistrationResult(
            success=True,
            provider_webhook_id=None,
            provider_webhook_secret=secret,
            callback_url=callback_url,
        )

    async def unregister_webhook(self, connection_id: UUID, provider_webhook_id: str) -> bool:
        return True

    async def update_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
        callback_url: str | None = None,
        events: list[str] | None = None,
    ) -> WebhookRegistrationResult:
        return await self.register_webhook(connection_id, callback_url or "", events or [])

    async def list_webhooks(self, connection_id: UUID) -> list[dict[str, Any]]:
        return []

    async def verify_webhook(
        self, connection_id: UUID, provider_webhook_id: str
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(valid=True)

    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        """Verify Razorpay webhook signature."""
        razorpay_signature = headers.get("x-razorpay-signature") or headers.get(
            "X-Razorpay-Signature"
        )
        if not razorpay_signature:
            return WebhookVerificationResult(
                valid=False, error="Missing X-Razorpay-Signature header"
            )

        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, razorpay_signature):
            return WebhookVerificationResult(valid=False, error="Invalid signature")

        try:
            webhook_data = json.loads(payload.decode())
            return WebhookVerificationResult(
                valid=True,
                event_id=webhook_data.get("id"),
                event_type=webhook_data.get("event"),
            )
        except Exception:
            return WebhookVerificationResult(valid=True)

    def extract_event_id(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("payload", {}).get("payment", {}).get("id", "") or payload.get("id", "")

    def extract_event_type(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("event", "")

    def extract_idempotency_key(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return (
            f"rzp-{payload.get('event', '')}-"
            f"{payload.get('payload', {}).get('payment', {}).get('id', '')}"
        )

    async def health_check(self) -> ProviderHealth:
        try:
            client = await self._get_client()
            response = await client.get("/payments", params={"count": 1})
            response.raise_for_status()
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=True,
                latency_ms=200,
                last_check=datetime.now(UTC).isoformat(),
            )
        except Exception as e:
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=False,
                degraded_reason=str(e),
                last_check=datetime.now(UTC).isoformat(),
            )

    def _handle_razorpay_error(self, error: httpx.HTTPStatusError, operation: str) -> ProviderError:
        status = error.response.status_code
        try:
            error_data = error.response.json()
            error_info = error_data.get("error", {})
            error_info.get("code", "UNKNOWN")
            error_message = error_info.get("description", str(error))
        except Exception:
            error_message = str(error)

        if status == 429:
            return ProviderRateLimitError(
                provider=self.provider_name, operation=operation, retry_after_seconds=60
            )
        elif status >= 500:
            return ProviderUnavailableError(provider=self.provider_name, operation=operation)
        elif status == 401:
            return ProviderError(
                message="Invalid API key",
                provider=self.provider_name,
                operation=operation,
                error_class="AuthenticationError",
                retryable=False,
            )
        else:
            return ProviderError(
                message=error_message,
                provider=self.provider_name,
                operation=operation,
                error_class="ProviderError",
                retryable=status >= 400,
            )

    def configure(self, config: RazorpayConfig) -> None:
        self._config = config
