"""Plaid Banking Provider Adapter.

Plaid API Integration - Free Sandbox + Production

Documentation: https://plaid.com/docs/
Sandbox: Free, no approval needed
Production: Free tier for up to 100 active items, then per-item pricing

Supported Products:
- transactions (account transactions)
- auth (account balances)
- identity (account holder info)
- assets (asset verification)
- liabilities (loan/credit card details)
- investments (investment holdings)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import httpx
from pydantic import BaseModel, Field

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
    ProviderTimeoutError,
    ProviderUnavailableError,
    RetrievalResult,
    SyncResult,
    WebhookRegistrationResult,
    WebhookVerificationResult,
)

_logger = logging.getLogger(__name__)


# =============================================================================
# PLAID DATA MODELS
# =============================================================================


class PlaidConfig(BaseModel):
    client_id: str
    secret: str
    environment: str = "sandbox"  # sandbox, development, production
    webhook_url: str | None = None
    products: list[str] = Field(default_factory=lambda: ["transactions"])
    country_codes: list[str] = Field(default_factory=lambda: ["US"])
    redirect_uri: str | None = None
    webhook_secret: str | None = None


class PlaidLinkTokenRequest(BaseModel):
    client_id: str
    secret: str
    client_name: str
    user: dict[str, str]
    products: list[str]
    country_codes: list[str]
    language: str = "en"
    webhook: str | None = None
    redirect_uri: str | None = None
    account_filters: dict[str, Any] | None = None


class PlaidLinkTokenResponse(BaseModel):
    link_token: str
    expiration: str
    request_id: str


class PlaidPublicTokenExchangeRequest(BaseModel):
    client_id: str
    secret: str
    public_token: str


class PlaidPublicTokenExchangeResponse(BaseModel):
    access_token: str
    item_id: str
    request_id: str


class PlaidAccount(BaseModel):
    account_id: str
    name: str
    official_name: str | None = None
    type: str
    subtype: str | None = None
    mask: str | None = None
    balances: dict[str, Any]


class PlaidTransaction(BaseModel):
    transaction_id: str
    account_id: str
    amount: float
    iso_currency_code: str | None = None
    unofficial_currency_code: str | None = None
    date: str
    authorized_date: str | None = None
    name: str
    merchant_name: str | None = None
    category: list[str] | None = None
    category_id: str | None = None
    pending: bool
    location: dict[str, Any] | None = None
    payment_meta: dict[str, Any] | None = None


class PlaidAccountsResponse(BaseModel):
    accounts: list[PlaidAccount]
    item: dict[str, Any]
    request_id: str


class PlaidTransactionsResponse(BaseModel):
    accounts: list[PlaidAccount]
    transactions: list[PlaidTransaction]
    total_transactions: int
    next_cursor: str | None = None
    request_id: str


class PlaidItem(BaseModel):
    item_id: str
    institution_id: str | None = None
    webhook: str | None = None
    error: dict[str, Any] | None = None
    available_products: list[str] = Field(default_factory=list)
    billed_products: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    consented_products: list[str] | None = None
    update_type: str | None = None
    consent_expiration_time: str | None = None


class PlaidItemResponse(BaseModel):
    item: PlaidItem
    request_id: str


class PlaidInstitution(BaseModel):
    institution_id: str
    name: str
    products: list[str]
    country_codes: list[str]
    oauth: bool
    routing_numbers: list[str] | None = None


class PlaidInstitutionsResponse(BaseModel):
    institutions: list[PlaidInstitution]
    request_id: str


class PlaidWebhookVerificationRequest(BaseModel):
    webhook: dict[str, Any]


# =============================================================================
# PLAID PROVIDER ADAPTER
# =============================================================================


class PlaidProvider(ProviderAdapter):
    """Plaid banking provider adapter with free sandbox support."""

    BASE_URLS = {
        "sandbox": "https://sandbox.plaid.com",
        "development": "https://development.plaid.com",
        "production": "https://production.plaid.com",
    }

    def __init__(self, config: PlaidConfig | None = None):
        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._access_tokens: dict[str, str] = {}  # connection_id -> access_token

    @property
    def provider_name(self) -> str:
        return "plaid"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="plaid",
            category="banking",
            auth_methods=frozenset(["oauth2"]),
            supported_countries=frozenset(["US", "CA", "GB", "FR", "ES", "IE", "NL"]),
            supported_currencies=frozenset(["USD", "CAD", "GBP", "EUR"]),
            supported_resources=frozenset(
                [
                    "bank_account",
                    "transaction",
                    "account_balance",
                    "identity",
                    "investment_holding",
                    "liability",
                ]
            ),
            supports_webhooks=True,
            supported_webhook_events=frozenset(
                [
                    "TRANSACTIONS_REMOVED",
                    "TRANSACTIONS_UPDATE",
                    "ITEM_LOGIN_REQUIRED",
                    "ITEM_PRODUCT_READY",
                    "DEFAULT_UPDATE",
                    "HISTORICAL_UPDATE",
                    "INITIAL_UPDATE",
                ]
            ),
            supports_historical_sync=True,
            max_historical_days=730,  # 2 years default, up to 730 with assets product
            rate_limit_rpm=100,
            rate_limit_rpd=10000,
            sandbox_available=True,
            estimated_cost_per_sync="0.00",  # Free in sandbox, ~$0.30/item/month in production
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
            base_url = self.BASE_URLS.get(
                self._config.environment if self._config else "sandbox", self.BASE_URLS["sandbox"]
            )
            self._client = httpx.AsyncClient(
                base_url=base_url,
                timeout=30.0,
                headers={
                    "Content-Type": "application/json",
                    "Plaid-Version": "2020-09-14",
                },
            )
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # =========================================================================
    # AUTHENTICATION (OAuth2 / Link Flow)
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
        """Initiate Plaid Link flow - returns link_token for frontend."""
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initiate_oauth",
                details={"error": "Plaid configuration not initialized"},
            )

        client = await self._get_client()

        # Map scopes to Plaid products
        product_map = {
            "transactions": "transactions",
            "balances": "auth",
            "identity": "identity",
            "investments": "investments",
            "liabilities": "liabilities",
            "assets": "assets",
        }
        products = [product_map.get(s, s) for s in scopes if s in product_map]
        if not products:
            products = ["transactions"]

        request_data = PlaidLinkTokenRequest(
            client_id=self._config.client_id,
            secret=self._config.secret,
            client_name="InvoiceTruth",
            user={"client_user_id": str(connection_id)},
            products=products,
            country_codes=self._config.country_codes,
            webhook=self._config.webhook_url,
            redirect_uri=redirect_uri or self._config.redirect_uri,
        )

        try:
            response = await client.post(
                "/link/token/create", json=request_data.model_dump(exclude_none=True)
            )
            response.raise_for_status()
            data = PlaidLinkTokenResponse(**response.json())
            return data.link_token
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "initiate_oauth") from e
        except httpx.TimeoutException as e:
            raise ProviderTimeoutError(
                provider=self.provider_name,
                operation="initiate_oauth",
                timeout_seconds=30,
                details={"error": str(e)},
            ) from e
        except Exception as e:
            raise ProviderError(
                message=f"Failed to create link token: {e}",
                provider=self.provider_name,
                operation="initiate_oauth",
                error_class="ConfigurationError",
                retryable=False,
            ) from e

    async def exchange_authorization_code(
        self,
        connection_id: UUID,
        code: str,
        redirect_uri: str,
        pkce_verifier: str | None = None,
    ) -> AuthResult:
        """Exchange public_token for access_token."""
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="exchange_authorization_code",
                details={"error": "Plaid configuration not initialized"},
            )

        client = await self._get_client()

        request_data = PlaidPublicTokenExchangeRequest(
            client_id=self._config.client_id,
            secret=self._config.secret,
            public_token=code,
        )

        try:
            response = await client.post(
                "/item/public_token/exchange", json=request_data.model_dump()
            )
            response.raise_for_status()
            data = PlaidPublicTokenExchangeResponse(**response.json())

            # Store access token for this connection
            self._access_tokens[str(connection_id)] = data.access_token

            return AuthResult(
                success=True,
                access_token=data.access_token,
                refresh_token=None,  # Plaid doesn't use refresh tokens in the traditional sense
                id_token=None,
                expires_at=None,  # Plaid access tokens don't expire unless revoked
                scopes=[],
                provider_user_id=data.item_id,
                provider_org_id=None,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "exchange_authorization_code") from e
        except Exception as e:
            raise ProviderError(
                message=f"Failed to exchange public token: {e}",
                provider=self.provider_name,
                operation="exchange_authorization_code",
                error_class="ConfigurationError",
                retryable=False,
            ) from e

    async def refresh_tokens(
        self,
        connection_id: UUID,
        refresh_token: str,
    ) -> AuthResult:
        """Plaid doesn't use traditional refresh tokens.
        Access tokens are long-lived and only rotated via /item/access_token/rotate."""
        return AuthResult(
            success=False,
            error="Plaid uses long-lived access tokens. Use rotate_access_token instead.",
        )

    async def rotate_access_token(
        self,
        connection_id: UUID,
    ) -> AuthResult:
        """Rotate access token for security (recommended periodically)."""
        access_token = self._get_access_token(connection_id)
        if not access_token:
            return AuthResult(success=False, error="No access token found for connection")

        client = await self._get_client()
        try:
            response = await client.post(
                "/item/access_token/rotate",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": access_token,
                },
            )
            response.raise_for_status()
            data = response.json()
            new_access_token = data["new_access_token"]
            self._access_tokens[str(connection_id)] = new_access_token
            return AuthResult(
                success=True,
                access_token=new_access_token,
                expires_at=None,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "rotate_access_token") from e
        except Exception as e:
            raise ProviderError(
                message=f"Failed to rotate access token: {e}",
                provider=self.provider_name,
                operation="rotate_access_token",
                error_class="ConfigurationError",
                retryable=False,
            ) from e

    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        """Remove item (revoke access)."""
        token = access_token or self._get_access_token(connection_id)
        if not token:
            return True  # Already revoked

        client = await self._get_client()
        try:
            await client.post(
                "/item/remove",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": token,
                },
            )
            self._access_tokens.pop(str(connection_id), None)
            return True
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                # Item might already be removed
                self._access_tokens.pop(str(connection_id), None)
                return True
            raise self._handle_plaid_error(e, "revoke_tokens") from e
        except Exception:
            return False

    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        """Validate Plaid credentials by creating a link token."""
        if not self._config:
            return ConnectionValidationResult(
                valid=False,
                error="Plaid configuration not initialized",
            )

        try:
            await self.initiate_oauth(
                connection_id=UUID("00000000-0000-0000-0000-000000000000"),
                redirect_uri="https://example.com/callback",
                scopes=["transactions"],
                state="test",
            )
            return ConnectionValidationResult(
                valid=True,
                available_scopes=[
                    "transactions",
                    "auth",
                    "identity",
                    "investments",
                    "liabilities",
                    "assets",
                ],
                granted_scopes=[],
            )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    # =========================================================================
    # CONNECTION VALIDATION
    # =========================================================================

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        """Validate connection by fetching item status."""
        access_token = self._get_access_token(connection_id)
        if not access_token:
            return ConnectionValidationResult(valid=False, error="No access token")

        client = await self._get_client()
        try:
            response = await client.post(
                "/item/get",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": access_token,
                },
            )
            response.raise_for_status()
            data = PlaidItemResponse(**response.json())
            item = data.item

            return ConnectionValidationResult(
                valid=item.error is None,
                provider_user_id=item.item_id,
                provider_org_id=item.institution_id,
                available_scopes=item.available_products,
                granted_scopes=item.billed_products,
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                return ConnectionValidationResult(valid=False, error="Invalid access token")
            raise self._handle_plaid_error(e, "validate_connection") from e
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    # =========================================================================
    # PKCE HELPERS
    # =========================================================================

    def _generate_state(self, connection_id: UUID, user_id: UUID) -> str:
        """Generate OAuth2 state parameter with embedded connection/user info."""
        state_data = {
            "conn": str(connection_id),
            "user": str(user_id),
            "ts": int(datetime.now(UTC).timestamp()),
            "nonce": secrets.token_urlsafe(16),
        }
        return base64.urlsafe_b64encode(json.dumps(state_data).encode()).decode().rstrip("=")

    def _validate_state(self, state: str, connection_id: UUID, user_id: UUID) -> bool:
        """Validate OAuth2 state parameter."""
        try:
            state_data = json.loads(base64.urlsafe_b64decode(state + "==").decode())
            return (
                state_data.get("conn") == str(connection_id)
                and state_data.get("user") == str(user_id)
                and (datetime.now(UTC).timestamp() - state_data.get("ts", 0)) < 600  # 10 min expiry
            )
        except Exception:
            return False

    def _generate_code_verifier(self) -> str:
        """Generate PKCE code verifier (43-128 characters)."""
        return secrets.token_urlsafe(32)[:128]

    def _generate_code_challenge(self, code_verifier: str) -> str:
        """Generate PKCE code challenge (S256)."""
        import base64
        import hashlib

        digest = hashlib.sha256(code_verifier.encode()).digest()
        return base64.urlsafe_b64encode(digest).decode().rstrip("=")

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        result = await self.validate_connection(connection_id)
        if not result.valid:
            return False
        capability_map = {
            "accounts.read": "auth",
            "transactions.read": "transactions",
            "identity.read": "identity",
            "investments.read": "investments",
            "liabilities.read": "liabilities",
        }
        required = capability_map.get(capability)
        return required in result.granted_scopes if required else True

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        result = await self.validate_connection(connection_id)
        return result.granted_scopes

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        """Discover all accounts for the connected item."""
        access_token = self._get_access_token(connection_id)
        if not access_token:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="discover_accounts",
                details={"error": "No access token for connection"},
            )

        client = await self._get_client()
        try:
            response = await client.post(
                "/accounts/get",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": access_token,
                },
            )
            response.raise_for_status()
            data = PlaidAccountsResponse(**response.json())

            accounts = []
            for acc in data.accounts:
                balances = acc.balances or {}
                accounts.append(
                    DiscoveredAccount(
                        external_id=acc.account_id,
                        name=acc.name,
                        account_type=self._map_plaid_type(acc.type, acc.subtype),
                        currency=balances.get("iso_currency_code", "USD"),
                        status="active" if balances.get("available") is not None else "inactive",
                        metadata={
                            "official_name": acc.official_name,
                            "type": acc.type,
                            "subtype": acc.subtype,
                            "mask": acc.mask,
                        },
                        parent_external_id=None,
                        available_balances={
                            "current": str(balances.get("current", 0)),
                            "available": str(balances.get("available", 0)),
                            "limit": str(balances.get("limit", 0))
                            if balances.get("limit")
                            else None,
                        },
                    )
                )
            return accounts
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "discover_accounts") from e

    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        accounts = await self.discover_accounts(connection_id)
        for acc in accounts:
            if acc.external_id == external_account_id:
                return acc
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
        if resource_type == "transaction":
            return await self._list_transactions(
                connection_id, cursor, limit, filters, date_from, date_to
            )
        elif resource_type == "account_balance":
            return await self._list_balances(connection_id)
        elif resource_type == "investment_holding":
            return await self._list_investments(connection_id)
        elif resource_type == "liability":
            return await self._list_liabilities(connection_id)
        else:
            return RetrievalResult(resources=[], has_more=False)

    async def _list_transactions(
        self,
        connection_id: UUID,
        cursor: str | None,
        limit: int,
        filters: dict[str, Any] | None,
        date_from: datetime | None,
        date_to: datetime | None,
    ) -> RetrievalResult:
        access_token = self._get_access_token(connection_id)
        if not access_token:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="list_transactions",
                details={"error": "No access token"},
            )

        client = await self._get_client()
        request_data = {
            "client_id": self._config.client_id,
            "secret": self._config.secret,
            "access_token": access_token,
            "count": min(limit, 500),
        }
        if cursor:
            request_data["cursor"] = cursor
        if date_from:
            request_data["start_date"] = date_from.strftime("%Y-%m-%d")
        if date_to:
            request_data["end_date"] = date_to.strftime("%Y-%m-%d")

        client = await self._get_client()
        try:
            response = await client.post("/transactions/sync", json=request_data)
            response.raise_for_status()
            data = PlaidTransactionsResponse(**response.json())

            resources = []
            for txn in data.transactions:
                resources.append(
                    {
                        "transaction_id": txn.transaction_id,
                        "account_id": txn.account_id,
                        "amount": txn.amount,
                        "currency": txn.iso_currency_code or "USD",
                        "date": txn.date,
                        "authorized_date": txn.authorized_date,
                        "name": txn.name,
                        "merchant_name": txn.merchant_name,
                        "category": txn.category,
                        "category_id": txn.category_id,
                        "pending": txn.pending,
                        "location": txn.location,
                        "payment_meta": txn.payment_meta,
                    }
                )

            return RetrievalResult(
                resources=resources,
                next_cursor=data.next_cursor,
                has_more=data.next_cursor is not None,
                total_count=data.total_transactions,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "list_transactions") from e

    async def _list_balances(self, connection_id: UUID) -> RetrievalResult:
        accounts = await self.discover_accounts(connection_id)
        return RetrievalResult(
            resources=[
                {
                    "account_id": acc.external_id,
                    "name": acc.name,
                    "current_balance": acc.available_balances.get("current", "0"),
                    "available_balance": acc.available_balances.get("available", "0"),
                    "currency": acc.currency,
                }
                for acc in accounts
            ],
            has_more=False,
        )

    async def _list_investments(self, connection_id: UUID) -> RetrievalResult:
        # Would call /investments/holdings/get
        return RetrievalResult(resources=[], has_more=False)

    async def _list_liabilities(self, connection_id: UUID) -> RetrievalResult:
        # Would call /liabilities/get
        return RetrievalResult(resources=[], has_more=False)

    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        # For transactions, would need to search - not efficient
        # Better to use cursor-based sync
        return None

    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        return 0  # Not directly supported by Plaid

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
        return await self._list_transactions(connection_id, cursor, limit, None, date_from, date_to)

    async def get_transaction(
        self,
        connection_id: UUID,
        account_external_id: str,
        transaction_external_id: str,
    ) -> dict[str, Any] | None:
        return None  # Would need full sync to find specific transaction

    async def get_account_balances(
        self,
        connection_id: UUID,
        account_external_id: str,
    ) -> dict[str, Any]:
        accounts = await self.discover_accounts(connection_id)
        for acc in accounts:
            if acc.external_id == account_external_id:
                return {
                    "account_id": acc.external_id,
                    "current_balance": acc.available_balances.get("current", "0"),
                    "available_balance": acc.available_balances.get("available", "0"),
                    "currency": acc.currency,
                }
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
        """Sync using Plaid's cursor-based /transactions/sync endpoint."""
        total_created = 0
        total_updated = 0
        total_skipped = 0
        total_failed = 0
        errors = []

        for resource_type in resource_types:
            try:
                if resource_type == "transaction":
                    result = await self._sync_transactions(connection_id, checkpoint)
                    total_created += result.records_created
                    total_updated += result.records_updated
                    total_skipped += result.records_skipped
                    total_failed += result.records_failed
                    if result.checkpoint:
                        checkpoint = result.checkpoint
            except Exception as e:
                errors.append({"resource_type": resource_type, "error": str(e)})
                total_failed += 1

        return SyncResult(
            records_processed=total_created + total_updated,
            records_created=total_created,
            records_updated=total_updated,
            records_skipped=total_skipped,
            records_failed=total_failed,
            duplicates_detected=0,
            conflicts_detected=0,
            checkpoint=checkpoint,
            checkpoint_type="cursor" if checkpoint else None,
            errors=errors,
            duration_seconds=0.0,
        )

    async def _sync_transactions(
        self,
        connection_id: UUID,
        cursor: str | None,
    ) -> SyncResult:
        access_token = self._get_access_token(connection_id)
        if not access_token:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="sync_transactions",
                details={"error": "No access token"},
            )

        client = await self._get_client()
        request_data = {
            "client_id": self._config.client_id,
            "secret": self._config.secret,
            "access_token": access_token,
            "count": 500,
        }
        if cursor:
            request_data["cursor"] = cursor

        try:
            response = await client.post("/transactions/sync", json=request_data)
            response.raise_for_status()
            data = PlaidTransactionsResponse(**response.json())

            # In production, would process added/modified/removed transactions
            # Here we just return counts
            added = getattr(data, "added", [])
            modified = getattr(data, "modified", [])
            getattr(data, "removed", [])

            return SyncResult(
                records_processed=len(data.transactions),
                records_created=len(added),
                records_updated=len(modified),
                records_skipped=0,
                records_failed=0,
                duplicates_detected=0,
                conflicts_detected=0,
                checkpoint=data.next_cursor,
                checkpoint_type="cursor",
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "sync_transactions") from e

    async def sync_full(
        self,
        connection_id: UUID,
        resource_types: list[str],
        date_from: datetime | None = None,
    ) -> SyncResult:
        """Full sync - start from beginning (no cursor)."""
        return await self.sync_incremental(
            connection_id, resource_types, checkpoint=None, date_from=date_from
        )

    async def get_sync_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
    ) -> str | None:
        # Would be stored in database
        return None

    async def validate_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
        checkpoint: str,
    ) -> bool:
        # Plaid cursors are valid for ~30 days
        return True

    # =========================================================================
    # WEBHOOK REGISTRATION
    # =========================================================================

    async def register_webhook(
        self,
        connection_id: UUID,
        callback_url: str,
        events: list[str],
        secret: str | None = None,
    ) -> WebhookRegistrationResult:
        access_token = self._get_access_token(connection_id)
        if not access_token:
            return WebhookRegistrationResult(success=False, error="No access token")

        client = await self._get_client()
        try:
            response = await client.post(
                "/webhook/update",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": access_token,
                    "webhook": callback_url,
                },
            )
            response.raise_for_status()
            return WebhookRegistrationResult(
                success=True,
                provider_webhook_id=None,
                provider_webhook_secret=secret,
                callback_url=callback_url,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_plaid_error(e, "register_webhook") from e

    async def unregister_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> bool:
        access_token = self._get_access_token(connection_id)
        if not access_token:
            return False

        client = await self._get_client()
        try:
            await client.post(
                "/webhook/update",
                json={
                    "client_id": self._config.client_id,
                    "secret": self._config.secret,
                    "access_token": access_token,
                    "webhook": "",  # Empty to remove
                },
            )
            return True
        except Exception:
            return False

    async def update_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
        callback_url: str | None = None,
        events: list[str] | None = None,
    ) -> WebhookRegistrationResult:
        return await self.register_webhook(connection_id, callback_url or "", events or [])

    async def list_webhooks(self, connection_id: UUID) -> list[dict[str, Any]]:
        return []  # Plaid doesn't list webhooks via API

    async def verify_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(valid=True, event_id=provider_webhook_id)

    # =========================================================================
    # WEBHOOK VERIFICATION
    # =========================================================================

    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        """Verify Plaid webhook signature."""
        plaid_signature = headers.get("plaid-signature") or headers.get("Plaid-Signature")
        if not plaid_signature:
            return WebhookVerificationResult(valid=False, error="Missing Plaid-Signature header")

        # Plaid uses HMAC-SHA256 with the webhook secret
        expected = hmac.new(
            secret.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()

        # Plaid signature format: sha256=<signature>
        provided = plaid_signature.replace("sha256=", "")

        if not hmac.compare_digest(expected, provided):
            return WebhookVerificationResult(valid=False, error="Invalid signature")

        # Extract event info
        try:
            webhook_data = json.loads(payload.decode())
            return WebhookVerificationResult(
                valid=True,
                event_id=webhook_data.get("webhook_id"),
                event_type=webhook_data.get("webhook_type"),
            )
        except Exception:
            return WebhookVerificationResult(valid=True)

    def extract_event_id(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        return payload.get("webhook_id", "")

    def extract_event_type(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        return payload.get("webhook_type", "unknown")

    def extract_idempotency_key(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        webhook_id = payload.get("webhook_id", "")
        webhook_type = payload.get("webhook_type", "")
        return f"plaid-{webhook_type}-{webhook_id}"

    async def process_webhook(
        self,
        connection_id: UUID,
        payload: bytes,
        headers: dict[str, str],
    ) -> dict[str, Any]:
        """Process incoming webhook event from Plaid."""
        secret = self._get_webhook_secret(connection_id)
        if not secret:
            raise ProviderError(
                message="No webhook secret configured",
                provider=self.provider_name,
                operation="process_webhook",
                error_class="ConfigurationError",
            )

        verification = await self.verify_signature(payload, headers, secret)
        if not verification.valid:
            raise ProviderError(
                message=f"Webhook signature verification failed: {verification.error}",
                provider=self.provider_name,
                operation="process_webhook",
                error_class="WebhookVerificationError",
            )

        try:
            json.loads(payload.decode())
        except json.JSONDecodeError:
            raise ProviderError(
                message="Invalid JSON payload",
                provider=self.provider_name,
                operation="process_webhook",
                error_class="InvalidPayloadError",
            ) from None

        event_id = self.extract_event_id(json.loads(payload.decode()), headers)
        event_type = self.extract_event_type(json.loads(payload.decode()), headers)
        idempotency_key = self.extract_idempotency_key(json.loads(payload.decode()), headers)

        return {
            "event_id": event_id,
            "event_type": event_type,
            "idempotency_key": idempotency_key,
            "payload": json.loads(payload.decode()),
        }

    def _get_webhook_secret(self, connection_id: UUID) -> str:
        return getattr(self._config, "webhook_secret", None) or ""

    # =========================================================================
    # HEALTH CHECK
    # =========================================================================

    async def health_check(self) -> ProviderHealth:
        try:
            await self._get_client()
            # Plaid doesn't have a dedicated health endpoint
            # We can test by creating a link token
            if self._config:
                await self.initiate_oauth(
                    connection_id=UUID("00000000-0000-0000-0000-000000000000"),
                    redirect_uri="https://example.com/callback",
                    scopes=["transactions"],
                    state="health",
                )
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=True,
                latency_ms=100,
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
                details={"error": str(e)},
                degraded_reason=str(e),
            )

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _get_access_token(self, connection_id: UUID) -> str | None:
        return self._access_tokens.get(str(connection_id))

    def set_access_token(self, connection_id: UUID, access_token: str) -> None:
        self._access_tokens[str(connection_id)] = access_token

    def _map_plaid_type(self, plaid_type: str, subtype: str | None) -> str:
        type_map = {
            "depository": "checking" if subtype == "checking" else "savings",
            "credit": "credit_card",
            "loan": "loan",
            "investment": "investment",
            "other": "other",
        }
        return type_map.get(plaid_type, "other")

    def _handle_plaid_error(self, error: httpx.HTTPStatusError, operation: str) -> ProviderError:
        status = error.response.status_code
        try:
            error_data = error.response.json()
            error_code = error_data.get("error_code", "UNKNOWN")
            error_message = error_data.get("error_message", str(error))
        except Exception:
            error_code = "UNKNOWN"
            error_message = str(error)

        if status == 429:
            retry_after = int(error.response.headers.get("Retry-After", "60"))
            return ProviderRateLimitError(
                provider=self.provider_name,
                operation=operation,
                retry_after_seconds=retry_after,
                details={"plaid_error_code": error_code},
            )
        elif status >= 500:
            return ProviderUnavailableError(
                provider=self.provider_name,
                operation=operation,
                details={"plaid_error_code": error_code, "message": error_message},
            )
        elif status == 401:
            return ProviderError(
                message=error_message,
                provider=self.provider_name,
                operation=operation,
                error_class="AuthenticationError",
                retryable=False,
                details={"plaid_error_code": error_code},
            )
        else:
            return ProviderError(
                message=error_message,
                provider=self.provider_name,
                operation=operation,
                error_class="ProviderError",
                retryable=status >= 400,
                details={"plaid_error_code": error_code, "status": status},
            )

    def configure(self, config: PlaidConfig) -> None:
        self._config = config
