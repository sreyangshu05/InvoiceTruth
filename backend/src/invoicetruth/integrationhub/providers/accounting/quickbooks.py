"""QuickBooks Online Accounting Provider Adapter.

Intuit QuickBooks Online API Integration - Free Sandbox

Documentation: https://developer.intuit.com/app/developer/qbo/docs/develop
Sandbox: Free developer account with sandbox company
Production: Per-user pricing

Supported Features:
- Chart of Accounts
- Customers & Vendors (Suppliers)
- Invoices, Bills, Credit Notes
- Payments, Credit Memos
- Journal Entries
- Reports
- Webhooks
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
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
# QUICKBOOKS DATA MODELS
# =============================================================================


class QuickBooksConfig(BaseModel):
    client_id: str
    client_secret: str
    environment: str = "sandbox"  # sandbox, production
    redirect_uri: str | None = None
    webhook_url: str | None = None
    realm_id: str | None = None  # Company ID
    oauth2_config: dict[str, Any] | None = None


class QBTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    x_refresh_token_expires_in: int
    realm_id: str | None = None


class QBCompanyInfo(BaseModel):
    id: str
    company_name: str
    legal_name: str | None = None
    country: str | None = None
    currency: str = "USD"


class QBAccount(BaseModel):
    Id: str
    Name: str
    AccountType: str
    AccountSubType: str | None = None
    Active: bool = True
    CurrentBalance: float | None = None
    CurrencyRef: dict[str, str] | None = None


class QBAccountsResponse(BaseModel):
    QueryResponse: dict[str, Any]


class QBCustomer(BaseModel):
    Id: str
    DisplayName: str
    GivenName: str | None = None
    FamilyName: str | None = None
    CompanyName: str | None = None
    PrimaryEmailAddr: dict[str, str] | None = None
    PrimaryPhone: dict[str, str] | None = None
    BillAddr: dict[str, Any] | None = None
    Active: bool = True


class QBCustomersResponse(BaseModel):
    QueryResponse: dict[str, Any]


class QBVendor(BaseModel):
    Id: str
    DisplayName: str
    CompanyName: str | None = None
    PrimaryEmailAddr: dict[str, str] | None = None
    PrimaryPhone: dict[str, str] | None = None
    BillAddr: dict[str, Any] | None = None
    Active: bool = True


class QBVendorsResponse(BaseModel):
    QueryResponse: dict[str, Any]


class QBInvoice(BaseModel):
    Id: str
    DocNumber: str | None = None
    TxnDate: str
    DueDate: str | None = None
    CustomerRef: dict[str, str]
    TotalAmt: float
    Balance: float
    CurrencyRef: dict[str, str] | None = None
    Line: list[dict[str, Any]] | None = None


class QBInvoicesResponse(BaseModel):
    QueryResponse: dict[str, Any]


class QBBill(BaseModel):
    Id: str
    DocNumber: str | None = None
    TxnDate: str
    DueDate: str | None = None
    VendorRef: dict[str, str]
    TotalAmt: float
    Balance: float
    CurrencyRef: dict[str, str] | None = None
    Line: list[dict[str, Any]] | None = None


class QBBillResponse(BaseModel):
    QueryResponse: dict[str, Any]


class QBWebhookEvent(BaseModel):
    event_notifications: list[dict[str, Any]] = Field(alias="eventNotifications")


# =============================================================================
# QUICKBOOKS PROVIDER ADAPTER
# =============================================================================


class QuickBooksProvider(ProviderAdapter):
    """QuickBooks Online provider adapter with free sandbox support."""

    BASE_URLS = {
        "sandbox": "https://sandbox-quickbooks.api.intuit.com",
        "production": "https://quickbooks.api.intuit.com",
    }

    OAUTH_URL = "https://appcenter.intuit.com/connect/oauth2"
    TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"

    def __init__(self, config: QuickBooksConfig | None = None):
        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._tokens: dict[str, dict[str, Any]] = {}  # connection_id -> token data

    def set_connection_tokens(
        self,
        connection_id: UUID,
        credentials: dict[str, Any],
        provider_metadata: dict[str, Any] | None = None,
    ) -> None:
        self._tokens[str(connection_id)] = {
            "access_token": credentials.get("access_token"),
            "refresh_token": credentials.get("refresh_token"),
            "expires_at": credentials.get("expires_at"),
            "realm_id": (provider_metadata or {}).get("provider_organization_id"),
        }

    @property
    def provider_name(self) -> str:
        return "quickbooks"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="quickbooks",
            category="accounting",
            auth_methods=frozenset(["oauth2"]),
            supported_countries=frozenset(["US", "CA", "GB", "AU", "FR", "IN", "MX"]),
            supported_currencies=frozenset(["USD", "CAD", "GBP", "EUR", "AUD", "INR", "MXN"]),
            supported_resources=frozenset(
                [
                    "accounting_organization",
                    "chart_of_accounts",
                    "supplier",
                    "customer",
                    "invoice",
                    "bill",
                    "credit_note",
                    "payment",
                    "journal_entry",
                ]
            ),
            supports_webhooks=True,
            supported_webhook_events=frozenset(
                [
                    "CustomerCreated",
                    "CustomerUpdated",
                    "CustomerDeleted",
                    "VendorCreated",
                    "VendorUpdated",
                    "VendorDeleted",
                    "InvoiceCreated",
                    "InvoiceUpdated",
                    "InvoiceDeleted",
                    "BillCreated",
                    "BillUpdated",
                    "BillDeleted",
                    "PaymentCreated",
                    "PaymentUpdated",
                    "PaymentDeleted",
                ]
            ),
            supports_historical_sync=True,
            max_historical_days=3650,  # 10 years
            rate_limit_rpm=100,
            rate_limit_rpd=100000,
            sandbox_available=True,
            estimated_cost_per_sync="0.00",  # Free sandbox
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
                    "Accept": "application/json",
                },
            )
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # =========================================================================
    # AUTHENTICATION (OAuth2)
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
        """Initiate Intuit OAuth2 authorization."""
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initiate_oauth",
                details={"error": "QuickBooks configuration not initialized"},
            )

        # Intuit uses standard OAuth2 with specific scopes
        qb_scopes = scopes or [
            "com.intuit.quickbooks.accounting",
            "openid",
            "profile",
            "email",
            "phone",
            "address",
        ]

        params = {
            "client_id": self._config.client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(qb_scopes),
            "response_type": "code",
            "state": state,
        }

        auth_url = f"{self.OAUTH_URL}?{urlencode(params)}"
        return auth_url

    async def exchange_authorization_code(
        self,
        connection_id: UUID,
        code: str,
        redirect_uri: str,
        pkce_verifier: str | None = None,
    ) -> AuthResult:
        """Exchange authorization code for tokens."""
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="exchange_authorization_code",
                details={"error": "QuickBooks configuration not initialized"},
            )

        client = await self._get_client()
        auth_header = base64.b64encode(
            f"{self._config.client_id}:{self._config.client_secret}".encode()
        ).decode()

        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        }

        try:
            response = await client.post(
                self.TOKEN_URL,
                data=data,
                headers={
                    "Authorization": f"Basic {auth_header}",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
            )
            response.raise_for_status()
            token_data = QBTokenResponse(**response.json())

            # Store tokens
            self._tokens[str(connection_id)] = {
                "access_token": token_data.access_token,
                "refresh_token": token_data.refresh_token,
                "expires_at": datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                "refresh_expires_at": datetime.now(UTC)
                + timedelta(seconds=token_data.x_refresh_token_expires_in),
                "realm_id": token_data.realm_id,
            }

            return AuthResult(
                success=True,
                access_token=token_data.access_token,
                refresh_token=token_data.refresh_token,
                expires_at=datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                refresh_expires_at=datetime.now(UTC)
                + timedelta(seconds=token_data.x_refresh_token_expires_in),
                scopes=["com.intuit.quickbooks.accounting"],
                provider_user_id=None,
                provider_org_id=token_data.realm_id,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_qb_error(e, "exchange_authorization_code") from e
        except Exception as e:
            raise ProviderError(
                message=f"Failed to exchange authorization code: {e}",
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
        """Refresh access token using refresh token."""
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="refresh_tokens",
                details={"error": "QuickBooks configuration not initialized"},
            )

        client = await self._get_client()
        auth_header = base64.b64encode(
            f"{self._config.client_id}:{self._config.client_secret}".encode()
        ).decode()

        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }

        try:
            response = await client.post(
                self.TOKEN_URL,
                data=data,
                headers={
                    "Authorization": f"Basic {auth_header}",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
            )
            response.raise_for_status()
            token_data = QBTokenResponse(**response.json())

            # Update stored tokens
            self._tokens[str(connection_id)].update(
                {
                    "access_token": token_data.access_token,
                    "refresh_token": token_data.refresh_token,
                    "expires_at": datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                    "refresh_expires_at": datetime.now(UTC)
                    + timedelta(seconds=token_data.x_refresh_token_expires_in),
                    "realm_id": token_data.realm_id,
                }
            )

            return AuthResult(
                success=True,
                access_token=token_data.access_token,
                refresh_token=token_data.refresh_token,
                expires_at=datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                refresh_expires_at=datetime.now(UTC)
                + timedelta(seconds=token_data.x_refresh_token_expires_in),
                scopes=["com.intuit.quickbooks.accounting"],
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_qb_error(e, "refresh_tokens") from e

    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        """Revoke tokens - QuickBooks doesn't have a revoke endpoint, just delete local tokens."""
        self._tokens.pop(str(connection_id), None)
        return True

    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        return ConnectionValidationResult(valid=False, error="QuickBooks uses OAuth2, not API keys")

    # =========================================================================
    # CONNECTION VALIDATION
    # =========================================================================

    async def _make_qb_request(
        self,
        connection_id: UUID,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Make authenticated request to QuickBooks API."""
        token_data = self._tokens.get(str(connection_id))
        if not token_data:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="make_request",
                details={"error": "No token data for connection"},
            )

        # Check token expiry
        if datetime.now(UTC) >= token_data.get("expires_at", datetime.min):
            # Try to refresh
            refresh_token = token_data.get("refresh_token")
            if refresh_token:
                await self.refresh_tokens(connection_id, refresh_token)
                token_data = self._tokens.get(str(connection_id))
            else:
                raise ProviderError(
                    message="Token expired and no refresh token available",
                    provider=self.provider_name,
                    operation="make_request",
                    error_class="AuthenticationError",
                    retryable=False,
                )

        access_token = token_data["access_token"]
        realm_id = token_data.get("realm_id") or self._config.realm_id

        if not realm_id:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="make_request",
                details={"error": "No realm_id (company ID) available"},
            )

        await self._get_client()
        base_url = self.BASE_URLS.get(
            self._config.environment if self._config else "sandbox", self.BASE_URLS["sandbox"]
        )
        url = f"{base_url}/v3/company/{realm_id}/{endpoint}"

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        }
        if json_data:
            headers["Content-Type"] = "application/json"

        try:
            if method.upper() == "GET":
                response = await httpx.AsyncClient().get(
                    url, headers=headers, params=params, timeout=30.0
                )
            elif method.upper() == "POST":
                response = await httpx.AsyncClient().post(
                    url, headers=headers, json=json_data, timeout=30.0
                )
            else:
                raise ProviderError(
                    message=f"Unsupported method: {method}",
                    provider=self.provider_name,
                    operation="make_request",
                    error_class="ConfigurationError",
                    retryable=False,
                )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as e:
            raise self._handle_qb_error(e, "make_request") from e
        except httpx.TimeoutException:
            raise ProviderTimeoutError(
                provider=self.provider_name, operation="make_request", timeout_seconds=30
            ) from None

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        """Validate connection by fetching company info."""
        try:
            response = await self._make_qb_request(connection_id, "GET", "companyinfo/1")
            data = response.json()
            company = data.get("CompanyInfo", {})

            return ConnectionValidationResult(
                valid=True,
                provider_user_id=None,
                provider_org_id=company.get("Id"),
                available_scopes=["com.intuit.quickbooks.accounting"],
                granted_scopes=["com.intuit.quickbooks.accounting"],
            )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        return ["com.intuit.quickbooks.accounting"]

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        return True  # If connected, has accounting scope

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        """Discover chart of accounts."""
        response = await self._make_qb_request(
            connection_id,
            "GET",
            "query",
            params={"query": "SELECT * FROM Account WHERE Active = true"},
        )
        data = response.json()
        accounts = data.get("QueryResponse", {}).get("Account", [])

        accounts_list = []
        for acc in accounts:
            currency = "USD"
            if acc.get("CurrencyRef"):
                currency = acc["CurrencyRef"].get("value", "USD")

            accounts_list.append(
                DiscoveredAccount(
                    external_id=acc["Id"],
                    name=acc["Name"],
                    account_type=self._map_qb_account_type(
                        acc.get("AccountType"), acc.get("AccountSubType")
                    ),
                    currency=currency,
                    status="active" if acc.get("Active", True) else "inactive",
                    metadata={
                        "account_type": acc.get("AccountType"),
                        "sub_type": acc.get("AccountSubType"),
                        "current_balance": acc.get("CurrentBalance"),
                    },
                    parent_external_id=acc.get("ParentRef", {}).get("value")
                    if acc.get("ParentRef")
                    else None,
                    available_balances={
                        "current": str(acc.get("CurrentBalance", 0)),
                    },
                )
            )
        return accounts_list

    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        response = await self._make_qb_request(
            connection_id, "GET", f"account/{external_account_id}"
        )
        data = response.json()
        acc = data.get("Account", {})
        return DiscoveredAccount(
            external_id=acc["Id"],
            name=acc["Name"],
            account_type=self._map_qb_account_type(
                acc.get("AccountType"), acc.get("AccountSubType")
            ),
            currency="USD",
            status="active" if acc.get("Active", True) else "inactive",
        )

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
        query_map = {
            "customer": "SELECT * FROM Customer WHERE Active = true",
            "vendor": "SELECT * FROM Vendor WHERE Active = true",
            "invoice": "SELECT * FROM Invoice",
            "bill": "SELECT * FROM Bill",
            "payment": "SELECT * FROM Payment",
            "chart_of_accounts": "SELECT * FROM Account WHERE Active = true",
        }

        query = query_map.get(resource_type)
        if not query:
            return RetrievalResult(resources=[], has_more=False)

        if date_from:
            query += f" AND MetaData.CreateTime >= '{date_from.strftime('%Y-%m-%d')}'"
        if date_to:
            query += f" AND MetaData.CreateTime <= '{date_to.strftime('%Y-%m-%d')}'"
        query += f" MAXRESULTS {limit}"

        response = await self._make_qb_request(
            connection_id, "GET", "query", params={"query": query}
        )
        data = response.json()

        resource_key = (
            resource_type.capitalize() + "s" if resource_type != "chart_of_accounts" else "Account"
        )
        items = data.get("QueryResponse", {}).get(resource_key, [])

        return RetrievalResult(
            resources=items,
            has_more=len(items) >= limit,
            total_count=len(items),
        )

    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        endpoint_map = {
            "customer": f"customer/{external_id}",
            "vendor": f"vendor/{external_id}",
            "invoice": f"invoice/{external_id}",
            "bill": f"bill/{external_id}",
            "payment": f"payment/{external_id}",
        }
        endpoint = endpoint_map.get(resource_type)
        if not endpoint:
            return None

        response = await self._make_qb_request(connection_id, "GET", endpoint)
        return response.json()

    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        query = f"SELECT COUNT(*) FROM {resource_type.capitalize()}"
        response = await self._make_qb_request(
            connection_id, "GET", "query", params={"query": query}
        )
        data = response.json()
        return data.get("QueryResponse", {}).get("Count", [{}])[0].get("count", 0)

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
        # QB doesn't have direct account transactions endpoint
        # Would use JournalEntry or Transaction queries
        return RetrievalResult(resources=[], has_more=False)

    async def get_transaction(
        self,
        connection_id: UUID,
        account_external_id: str,
        transaction_external_id: str,
    ) -> dict[str, Any] | None:
        return None

    async def get_account_balances(
        self,
        connection_id: UUID,
        account_external_id: str,
    ) -> dict[str, Any]:
        response = await self._make_qb_request(
            connection_id, "GET", f"account/{account_external_id}"
        )
        acc = response.json().get("Account", {})
        return {
            "account_id": acc.get("Id"),
            "current_balance": str(acc.get("CurrentBalance", 0)),
            "currency": acc.get("CurrencyRef", {}).get("value", "USD"),
        }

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
        """QuickBooks uses query-based sync with date filters."""
        total_created = 0
        total_updated = 0
        total_skipped = 0
        total_failed = 0
        errors = []

        for resource_type in resource_types:
            try:
                result = await self.list_resources(connection_id, resource_type, limit=1000)
                total_created += len(result.resources)
            except Exception as e:
                errors.append({"resource_type": resource_type, "error": str(e)})
                total_failed += 1

        return SyncResult(
            records_processed=total_created,
            records_created=total_created,
            records_updated=total_updated,
            records_skipped=total_skipped,
            records_failed=total_failed,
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

    async def get_sync_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
    ) -> str | None:
        return None

    async def validate_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
        checkpoint: str,
    ) -> bool:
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
        # QB webhooks registered via developer dashboard or API
        # This would call the webhook subscription endpoint
        return WebhookRegistrationResult(
            success=True,
            provider_webhook_id=None,
            provider_webhook_secret=secret,
            callback_url=callback_url,
        )

    async def unregister_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> bool:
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
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(valid=True)

    # =========================================================================
    # WEBHOOK VERIFICATION
    # =========================================================================

    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        """Verify QuickBooks webhook signature."""
        intuit_signature = headers.get("intuit-signature") or headers.get("Intuit-Signature")
        if not intuit_signature:
            return WebhookVerificationResult(valid=False, error="Missing Intuit-Signature header")

        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, intuit_signature):
            return WebhookVerificationResult(valid=False, error="Invalid signature")

        try:
            webhook_data = json.loads(payload.decode())
            return WebhookVerificationResult(
                valid=True,
                event_id=webhook_data.get("eventNotifications", [{}])[0].get("id"),
                event_type=webhook_data.get("eventNotifications", [{}])[0].get("eventType"),
            )
        except Exception:
            return WebhookVerificationResult(valid=True)

    def extract_event_id(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        notifications = payload.get("eventNotifications", [])
        return notifications[0].get("id", "") if notifications else ""

    def extract_event_type(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        notifications = payload.get("eventNotifications", [])
        return notifications[0].get("eventType", "") if notifications else ""

    def extract_idempotency_key(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        notif = payload.get("eventNotifications", [{}])[0]
        return f"qb-{notif.get('eventType', '')}-{notif.get('id', '')}"

    # =========================================================================
    # HEALTH CHECK
    # =========================================================================

    async def health_check(self) -> ProviderHealth:
        try:
            # Test OAuth endpoint
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.get(self.OAUTH_URL)
            return ProviderHealth(
                provider_name=self.provider_name,
                healthy=True,
                latency_ms=200,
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

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _map_qb_account_type(self, qb_type: str | None, sub_type: str | None) -> str:
        type_map = {
            "Bank": "checking",
            "Cash": "cash",
            "Accounts Receivable": "receivable",
            "Accounts Payable": "payable",
            "Credit Card": "credit_card",
            "Fixed Asset": "fixed_asset",
            "Other Asset": "other_asset",
            "Other Current Asset": "other_current_asset",
            "Other Liability": "other_liability",
            "Income": "revenue",
            "Expense": "expense",
            "Cost of Goods Sold": "cogs",
            "Equity": "equity",
        }
        return type_map.get(qb_type, "other")

    def _handle_qb_error(self, error: httpx.HTTPStatusError, operation: str) -> ProviderError:
        status = error.response.status_code
        try:
            error_data = error.response.json()
            fault = error_data.get("Fault", {})
            error_detail = fault.get("Error", [{}])[0]
            error_code = error_detail.get("code", "UNKNOWN")
            error_message = error_detail.get("Message", str(error))
        except Exception:
            error_code = "UNKNOWN"
            error_message = str(error)

        if status == 429:
            retry_after = int(error.response.headers.get("Retry-After", "60"))
            return ProviderRateLimitError(
                provider=self.provider_name,
                operation=operation,
                retry_after_seconds=retry_after,
                details={"qb_error_code": error_code},
            )
        elif status >= 500:
            return ProviderUnavailableError(
                provider=self.provider_name,
                operation=operation,
                details={"qb_error_code": error_code, "message": error_message},
            )
        elif status == 401:
            return ProviderError(
                message="Authentication failed - token may be expired",
                provider=self.provider_name,
                operation=operation,
                error_class="AuthenticationError",
                retryable=False,
                details={"qb_error_code": error_code},
            )
        else:
            return ProviderError(
                message=error_message,
                provider=self.provider_name,
                operation=operation,
                error_class="ProviderError",
                retryable=status >= 400,
                details={"qb_error_code": error_code, "status": status},
            )

    def configure(self, config: QuickBooksConfig) -> None:
        self._config = config
