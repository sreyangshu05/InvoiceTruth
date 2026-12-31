"""Stripe Payment Gateway Provider Adapter.

Stripe API Integration - Free Test Mode

Documentation: https://stripe.com/docs/api
Test Mode: Free, unlimited
Production: Pay-as-you-go pricing

Supported Features:
- Payment Intents
- Charges
- Customers
- Refunds
- Disputes
- Payouts
- Webhooks
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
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
# STRIPE DATA MODELS
# =============================================================================


class StripeConfig(BaseModel):
    secret_key: str
    publishable_key: str | None = None
    webhook_secret: str | None = None
    api_version: str = "2024-04-10"


class StripeBalance(BaseModel):
    available: list[dict[str, Any]]
    pending: list[dict[str, Any]]


class StripePayout(BaseModel):
    id: str
    amount: int
    currency: str
    arrival_date: int
    status: str
    description: str | None = None


class StripeTransaction(BaseModel):
    id: str
    amount: int
    currency: str
    created: int
    description: str | None = None
    status: str
    type: str


class StripeCustomer(BaseModel):
    id: str
    email: str | None = None
    name: str | None = None
    phone: str | None = None
    metadata: dict[str, str] | None = None


class StripeRefund(BaseModel):
    id: str
    amount: int
    currency: str
    charge: str
    status: str
    reason: str | None = None


class StripeDispute(BaseModel):
    id: str
    amount: int
    currency: str
    charge: str
    status: str
    reason: str | None = None


# =============================================================================
# STRIPE PROVIDER ADAPTER
# =============================================================================


class StripeProvider(ProviderAdapter):
    """Stripe payment gateway provider adapter with free test mode."""

    BASE_URL = "https://api.stripe.com/v1"

    def __init__(self, config: StripeConfig | None = None):
        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._connection_clients: dict[str, httpx.AsyncClient] = {}
        self._connection_api_keys: dict[str, str] = {}
        self._connection_client_keys: dict[str, str] = {}

    def set_connection_api_key(self, connection_id: UUID, api_key: str) -> None:
        self._connection_api_keys[str(connection_id)] = api_key

    @property
    def provider_name(self) -> str:
        return "stripe"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="stripe",
            category="payment_gateway",
            auth_methods=frozenset(["api_key"]),
            supported_countries=frozenset(
                ["US", "CA", "GB", "AU", "EU", "JP", "SG", "HK", "NZ", "MX", "BR", "IN"]
            ),
            supported_currencies=frozenset(
                ["USD", "CAD", "GBP", "EUR", "AUD", "JPY", "SGD", "HKD", "NZD", "MXN", "BRL", "INR"]
            ),
            supported_resources=frozenset(
                [
                    "payment_gateway_account",
                    "transaction",
                    "refund",
                    "dispute",
                    "payout",
                    "customer",
                ]
            ),
            supports_webhooks=True,
            supported_webhook_events=frozenset(
                [
                    "payment_intent.succeeded",
                    "payment_intent.payment_failed",
                    "charge.succeeded",
                    "charge.failed",
                    "charge.refunded",
                    "refund.created",
                    "refund.updated",
                    "dispute.created",
                    "dispute.updated",
                    "payout.created",
                    "payout.paid",
                    "payout.failed",
                ]
            ),
            supports_historical_sync=True,
            max_historical_days=3650,
            rate_limit_rpm=100,
            rate_limit_rpd=100000,
            sandbox_available=True,  # Free test mode
            estimated_cost_per_sync="0.00",  # Free test mode
            cost_currency="USD",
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
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                timeout=30.0,
                headers={
                    "Authorization": f"Bearer {self._config.secret_key}" if self._config else "",
                    "Stripe-Version": self._config.api_version if self._config else "2024-04-10",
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
            message="Stripe uses API keys, not OAuth2",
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
            message="Stripe uses API keys, not OAuth2",
            provider=self.provider_name,
            operation="exchange_authorization_code",
            error_class="ConfigurationError",
            retryable=False,
        )

    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        """Validate Stripe API key by fetching account info."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    "https://api.stripe.com/v1/account",
                    auth=(api_key, ""),
                    timeout=10.0,
                )
                response.raise_for_status()
                data = response.json()
                return ConnectionValidationResult(
                    valid=True,
                    provider_user_id=data.get("id"),
                    provider_org_id=data.get("id"),
                    available_scopes=["payments", "customers", "refunds", "disputes"],
                    granted_scopes=["payments", "customers", "refunds", "disputes"],
                )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def refresh_tokens(
        self,
        connection_id: UUID,
        refresh_token: str,
    ) -> AuthResult:
        """Stripe doesn't use OAuth2 refresh tokens. This is a no-op for API key auth."""
        return AuthResult(
            success=True,
            access_token=None,
            refresh_token=None,
            error="Stripe uses API keys, not OAuth2 refresh tokens",
        )

    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        """Stripe API keys can be revoked via dashboard. This is a no-op for API key auth."""
        return True

    # =========================================================================
    # CONNECTION VALIDATION
    # =========================================================================

    async def _get_client(self, connection_id: UUID | None = None) -> httpx.AsyncClient:
        key = self._connection_api_keys.get(str(connection_id)) if connection_id else None
        if key and connection_id:
            connection_key = str(connection_id)
            client = self._connection_clients.get(connection_key)
            if client is not None and self._connection_client_keys.get(connection_key) != key:
                await client.aclose()
                self._connection_clients.pop(connection_key, None)
                self._connection_client_keys.pop(connection_key, None)
                client = None
            if client is None:
                client = httpx.AsyncClient(
                    base_url=self.BASE_URL,
                    timeout=30.0,
                    auth=(key, ""),
                    headers={
                        "Stripe-Version": self._config.api_version if self._config else "2024-04-10"
                    },
                )
                self._connection_clients[connection_key] = client
                self._connection_client_keys[connection_key] = key
            return client
        if self._client is None:
            if not self._config or not self._config.secret_key:
                raise ProviderConfigurationError(
                    provider=self.provider_name,
                    operation="get_client",
                    details={"error": "Stripe configuration not initialized"},
                )
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                timeout=30.0,
                auth=(self._config.secret_key, ""),
                headers={
                    "Stripe-Version": self._config.api_version,
                },
            )
        return self._client

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        try:
            client = await self._get_client(connection_id)
            response = await client.get("/balance")
            response.raise_for_status()
            response.json()
            return ConnectionValidationResult(
                valid=True,
                provider_user_id=None,
                provider_org_id=connection_id,
                available_scopes=["payments", "customers", "refunds", "disputes", "payouts"],
                granted_scopes=["payments", "customers", "refunds", "disputes", "payouts"],
            )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        return ["payments", "customers", "refunds", "disputes", "payouts"]

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        return True

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        """Get Stripe balance as 'account'."""
        client = await self._get_client(connection_id)
        try:
            response = await client.get("/balance")
            response.raise_for_status()
            data = StripeBalance(**response.json())

            accounts = []
            for bal in data.available:
                accounts.append(
                    DiscoveredAccount(
                        external_id=f"stripe_balance_{bal['currency']}",
                        name=f"Stripe Balance ({bal['currency'].upper()})",
                        account_type="payment_gateway",
                        currency=bal["currency"].upper(),
                        status="active",
                        metadata={"source_type": "available"},
                        available_balances={
                            "current": str(bal["amount"] / 100),
                        },
                    )
                )
            for bal in data.pending:
                accounts.append(
                    DiscoveredAccount(
                        external_id=f"stripe_balance_pending_{bal['currency']}",
                        name=f"Stripe Pending Balance ({bal['currency'].upper()})",
                        account_type="payment_gateway",
                        currency=bal["currency"].upper(),
                        status="pending",
                        metadata={"source_type": "pending"},
                        available_balances={
                            "pending": str(bal["amount"] / 100),
                        },
                    )
                )
            return accounts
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
        params = {"limit": min(limit, 100)}
        if cursor:
            params["starting_after"] = cursor
        if date_from:
            params["created[gte]"] = int(date_from.timestamp())
        if date_to:
            params["created[lte]"] = int(date_to.timestamp())
        if filters:
            params.update(filters)

        endpoint_map = {
            "transaction": "/charges",
            "refund": "/refunds",
            "dispute": "/disputes",
            "payout": "/payouts",
            "customer": "/customers",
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
                resources=data.get("data", []),
                next_cursor=data.get("data", [])[-1]["id"] if data.get("data") else None,
                has_more=data.get("has_more", False),
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_stripe_error(e, "list_resources") from e

    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        endpoint_map = {
            "transaction": f"/charges/{external_id}",
            "refund": f"/refunds/{external_id}",
            "dispute": f"/disputes/{external_id}",
            "payout": f"/payouts/{external_id}",
            "customer": f"/customers/{external_id}",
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
            raise self._handle_stripe_error(e, "get_resource") from e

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
            filters["created[gte]"] = int(date_from.timestamp())
        if date_to:
            filters["created[lte]"] = int(date_to.timestamp())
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
        client = await self._get_client(connection_id)
        try:
            response = await client.get("/balance")
            response.raise_for_status()
            data = response.json()
            return {
                "available": [
                    {"currency": b["currency"], "amount": b["amount"] / 100}
                    for b in data.get("available", [])
                ],
                "pending": [
                    {"currency": b["currency"], "amount": b["amount"] / 100}
                    for b in data.get("pending", [])
                ],
            }
        except Exception:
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
        client = await self._get_client(connection_id)
        try:
            response = await client.post(
                "/webhook_endpoints",
                data={
                    "url": callback_url,
                    "enabled_events[]": events,
                },
            )
            response.raise_for_status()
            data = response.json()
            return WebhookRegistrationResult(
                success=True,
                provider_webhook_id=data["id"],
                provider_webhook_secret=secret,
                callback_url=callback_url,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_stripe_error(e, "register_webhook") from e

    async def unregister_webhook(self, connection_id: UUID, provider_webhook_id: str) -> bool:
        client = await self._get_client(connection_id)
        try:
            response = await client.delete(f"/webhook_endpoints/{provider_webhook_id}")
            return response.status_code == 200
        except Exception:
            return False

    async def update_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
        callback_url: str | None = None,
        events: list[str] | None = None,
    ) -> WebhookRegistrationResult:
        return WebhookRegistrationResult(success=True)

    async def list_webhooks(self, connection_id: UUID) -> list[dict[str, Any]]:
        client = await self._get_client(connection_id)
        response = await client.get("/webhook_endpoints")
        data = response.json()
        return data.get("data", [])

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
        """Verify Stripe webhook signature."""
        stripe_signature = headers.get("stripe-signature") or headers.get("Stripe-Signature")
        if not stripe_signature:
            return WebhookVerificationResult(valid=False, error="Missing Stripe-Signature header")

        # Parse signature header
        sig_parts = {}
        for part in stripe_signature.split(","):
            k, v = part.split("=", 1)
            sig_parts[k] = v

        timestamp = sig_parts.get("t")
        signature = sig_parts.get("v1")

        if not timestamp or not signature:
            return WebhookVerificationResult(valid=False, error="Invalid signature format")

        # Check timestamp tolerance (5 minutes)
        try:
            sig_time = int(timestamp)
            if abs(time.time() - sig_time) > 300:
                return WebhookVerificationResult(valid=False, error="Timestamp outside tolerance")
        except ValueError:
            return WebhookVerificationResult(valid=False, error="Invalid timestamp")

        # Verify signature
        signed_payload = f"{timestamp}.{payload.decode()}".encode()
        expected = hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()

        if not hmac.compare_digest(expected, signature):
            return WebhookVerificationResult(valid=False, error="Invalid signature")

        return WebhookVerificationResult(valid=True)

    def extract_event_id(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("id", "")

    def extract_event_type(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("type", "")

    def extract_idempotency_key(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return f"stripe-{payload.get('type', '')}-{payload.get('id', '')}"

    async def health_check(self) -> ProviderHealth:
        try:
            client = await self._get_client()
            response = await client.get("/account")
            response.raise_for_status()
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=True,
                latency_ms=150,
                error_rate=0.0,
                last_check=datetime.now(UTC).isoformat(),
            )
        except Exception as e:
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=False,
                latency_ms=None,
                error_rate=1.0,
                last_check=datetime.now(UTC).isoformat(),
                degraded_reason=str(e),
            )

    def _handle_stripe_error(self, error: httpx.HTTPStatusError, operation: str) -> ProviderError:
        status = error.response.status_code
        try:
            error_data = error.response.json()
            error_info = error_data.get("error", {})
            error_code = error_info.get("code", "UNKNOWN")
            error_message = error_info.get("message", str(error))
        except Exception:
            error_code = "UNKNOWN"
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
                details={"stripe_error_code": error_code},
            )

    def configure(self, config: StripeConfig) -> None:
        self._config = config
