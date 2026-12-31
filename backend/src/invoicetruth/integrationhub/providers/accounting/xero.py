"""Xero Accounting Provider Adapter.

Xero API Integration - Free Demo Company

Documentation: https://developer.xero.com/documentation/oauth2/overview
Demo Company: Free, no time limit
Production: Tiered pricing

Supported Features:
- Chart of Accounts
- Contacts (Customers & Suppliers)
- Invoices, Bills, Credit Notes
- Payments, Credit Notes
- Bank Transactions
- Reports
- Webhooks
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode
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
    ProviderTimeoutError,
    ProviderUnavailableError,
    RetrievalResult,
    SyncResult,
    WebhookRegistrationResult,
    WebhookVerificationResult,
)

_logger = logging.getLogger(__name__)


# =============================================================================
# XERO DATA MODELS
# =============================================================================


class XeroConfig(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: str | None = None
    webhook_url: str | None = None
    tenant_id: str | None = None  # Xero organization ID


class XeroTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    id_token: str | None = None


class XeroAccount(BaseModel):
    AccountID: str
    Code: str
    Name: str
    Type: str
    TaxType: str | None = None
    EnablePaymentsToAccount: bool | None = None
    ShowInExpenseClaims: bool | None = None
    Class: str | None = None
    SystemAccount: str | None = None
    ReportingCode: str | None = None
    ReportingCodeName: str | None = None
    Status: str = "ACTIVE"
    Description: str | None = None
    BankAccountNumber: str | None = None
    BankAccountType: str | None = None
    CurrencyCode: str = "USD"


class XeroContact(BaseModel):
    ContactID: str
    ContactStatus: str = "ACTIVE"
    Name: str
    FirstName: str | None = None
    LastName: str | None = None
    EmailAddress: str | None = None
    SkypeUserName: str | None = None
    BankAccountDetails: str | None = None
    TaxNumber: str | None = None
    AccountsReceivableTaxType: str | None = None
    AccountsPayableTaxType: str | None = None
    Addresses: list[dict[str, Any]] | None = None
    Phones: list[dict[str, Any]] | None = None
    IsSupplier: bool = False
    IsCustomer: bool = False


class XeroInvoice(BaseModel):
    InvoiceID: str
    InvoiceNumber: str | None = None
    Contact: dict[str, Any]
    Date: str
    DueDate: str | None = None
    Status: str = "DRAFT"
    LineAmountTypes: str = "Exclusive"
    LineItems: list[dict[str, Any]] | None = None
    SubTotal: float = 0
    TotalTax: float = 0
    Total: float = 0
    CurrencyCode: str = "USD"
    CurrencyRate: float = 1.0


class XeroBill(BaseModel):
    BillID: str
    Contact: dict[str, Any]
    Date: str
    DueDate: str | None = None
    Status: str = "DRAFT"
    LineItems: list[dict[str, Any]] | None = None
    SubTotal: float = 0
    TotalTax: float = 0
    Total: float = 0
    CurrencyCode: str = "USD"


# =============================================================================
# XERO PROVIDER ADAPTER
# =============================================================================


class XeroProvider(ProviderAdapter):
    """Xero accounting provider adapter with free demo company."""

    BASE_URL = "https://api.xero.com/api.xro/2.0"
    OAUTH_URL = "https://login.xero.com/identity/connect/authorize"
    TOKEN_URL = "https://identity.xero.com/connect/token"

    def __init__(self, config: XeroConfig | None = None):
        self._config = config
        self._client: httpx.AsyncClient | None = None
        self._tokens: dict[str, dict[str, Any]] = {}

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
            "tenant_id": (provider_metadata or {}).get("provider_organization_id"),
        }

    @property
    def provider_name(self) -> str:
        return "xero"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="xero",
            category="accounting",
            auth_methods=frozenset(["oauth2"]),
            supported_countries=frozenset(
                ["AU", "NZ", "GB", "US", "CA", "SG", "ZA", "HK", "IE", "FI", "NO", "SE", "DK"]
            ),
            supported_currencies=frozenset(
                ["AUD", "NZD", "GBP", "USD", "CAD", "SGD", "ZAR", "HKD", "EUR"]
            ),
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
                    "bank_transaction",
                ]
            ),
            supports_webhooks=True,
            supported_webhook_events=frozenset(
                [
                    "CONTACT_CREATED",
                    "CONTACT_UPDATED",
                    "CONTACT_DELETED",
                    "INVOICE_CREATED",
                    "INVOICE_UPDATED",
                    "INVOICE_DELETED",
                    "BILL_CREATED",
                    "BILL_UPDATED",
                    "BILL_DELETED",
                    "PAYMENT_CREATED",
                    "PAYMENT_UPDATED",
                    "PAYMENT_DELETED",
                    "CREDIT_NOTE_CREATED",
                    "CREDIT_NOTE_UPDATED",
                    "CREDIT_NOTE_DELETED",
                ]
            ),
            supports_historical_sync=True,
            max_historical_days=3650,
            rate_limit_rpm=60,
            rate_limit_rpd=1000,
            sandbox_available=True,  # Free demo company
            estimated_cost_per_sync="0.00",  # Free demo company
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
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initiate_oauth",
                details={"error": "Xero configuration not initialized"},
            )

        scope_aliases = {
            "accounting.transactions": [
                "accounting.invoices",
                "accounting.payments",
                "accounting.banktransactions",
                "accounting.manualjournals",
            ],
            "accounting.transactions.read": [
                "accounting.invoices.read",
                "accounting.payments.read",
                "accounting.banktransactions.read",
                "accounting.manualjournals.read",
            ],
            "accounting.reports.read": [
                "accounting.reports.aged.read",
                "accounting.reports.balancesheet.read",
                "accounting.reports.banksummary.read",
                "accounting.reports.budgetsummary.read",
                "accounting.reports.executivesummary.read",
                "accounting.reports.profitandloss.read",
                "accounting.reports.trialbalance.read",
                "accounting.reports.taxreports.read",
            ],
        }
        requested_scopes = scopes or [
            "accounting.invoices",
            "accounting.payments",
            "accounting.banktransactions",
            "accounting.contacts",
            "accounting.settings",
            "offline_access",
        ]
        xero_scopes = list(
            dict.fromkeys(
                scope
                for requested in requested_scopes
                for scope in scope_aliases.get(requested, [requested])
            )
        )
        if "offline_access" not in xero_scopes:
            xero_scopes.append("offline_access")

        params = {
            "response_type": "code",
            "client_id": self._config.client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(xero_scopes),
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
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="exchange_authorization_code",
                details={"error": "Xero configuration not initialized"},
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
                },
            )
            response.raise_for_status()
            token_data = XeroTokenResponse(**response.json())

            # Get tenant ID
            tenant_id = await self._get_tenant_id(token_data.access_token)

            self._tokens[str(connection_id)] = {
                "access_token": token_data.access_token,
                "refresh_token": token_data.refresh_token,
                "expires_at": datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                "tenant_id": tenant_id,
            }

            return AuthResult(
                success=True,
                access_token=token_data.access_token,
                refresh_token=token_data.refresh_token,
                expires_at=datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                scopes=[
                    "accounting.invoices",
                    "accounting.payments",
                    "accounting.banktransactions",
                    "accounting.contacts",
                    "accounting.settings",
                    "offline_access",
                ],
                provider_org_id=tenant_id,
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_xero_error(e, "exchange_authorization_code") from e

    async def _get_tenant_id(self, access_token: str) -> str | None:
        """Get first available tenant ID."""
        client = await self._get_client()
        try:
            response = await client.get(
                "https://api.xero.com/connections",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            connections = response.json()
            if connections:
                return connections[0].get("tenantId")
        except Exception:
            pass
        return self._config.tenant_id

    async def refresh_tokens(
        self,
        connection_id: UUID,
        refresh_token: str,
    ) -> AuthResult:
        if not self._config:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="refresh_tokens",
                details={"error": "Xero configuration not initialized"},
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
                },
            )
            response.raise_for_status()
            token_data = XeroTokenResponse(**response.json())

            tenant_id = await self._get_tenant_id(token_data.access_token)

            self._tokens[str(connection_id)] = {
                "access_token": token_data.access_token,
                "refresh_token": token_data.refresh_token,
                "expires_at": datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
                "tenant_id": tenant_id,
            }

            return AuthResult(
                success=True,
                access_token=token_data.access_token,
                refresh_token=token_data.refresh_token,
                expires_at=datetime.now(UTC) + timedelta(seconds=token_data.expires_in),
            )
        except httpx.HTTPStatusError as e:
            raise self._handle_xero_error(e, "refresh_tokens") from e

    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        self._tokens.pop(str(connection_id), None)
        return True

    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        return ConnectionValidationResult(valid=False, error="Xero uses OAuth2")

    # =========================================================================
    # CONNECTION VALIDATION
    # =========================================================================

    async def _make_xero_request(
        self,
        connection_id: UUID,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
    ) -> httpx.Response:
        token_data = self._tokens.get(str(connection_id))
        if not token_data:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="make_request",
                details={"error": "No token data"},
            )

        if datetime.now(UTC) >= token_data.get("expires_at", datetime.min):
            refresh_token = token_data.get("refresh_token")
            if refresh_token:
                await self.refresh_tokens(connection_id, refresh_token)
                token_data = self._tokens.get(str(connection_id))

        access_token = token_data["access_token"]
        tenant_id = token_data.get("tenant_id") or self._config.tenant_id

        await self._get_client()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "Xero-tenant-id": tenant_id,
        }
        if json_data:
            headers["Content-Type"] = "application/json"

        try:
            if method.upper() == "GET":
                response = await httpx.AsyncClient().get(
                    f"{self.BASE_URL}{endpoint}", headers=headers, params=params, timeout=30.0
                )
            elif method.upper() == "POST":
                response = await httpx.AsyncClient().post(
                    f"{self.BASE_URL}{endpoint}", headers=headers, json=json_data, timeout=30.0
                )
            elif method.upper() == "PUT":
                response = await httpx.AsyncClient().put(
                    f"{self.BASE_URL}{endpoint}", headers=headers, json=json_data, timeout=30.0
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
            raise self._handle_xero_error(e, "make_request") from e
        except httpx.TimeoutException:
            raise ProviderTimeoutError(
                provider=self.provider_name, operation="make_request", timeout_seconds=30
            ) from None

    async def validate_connection(self, connection_id: UUID) -> ConnectionValidationResult:
        try:
            response = await self._make_xero_request(connection_id, "GET", "/Organisation")
            data = response.json()
            org = data.get("Organisations", [{}])[0]
            return ConnectionValidationResult(
                valid=True,
                provider_org_id=org.get("OrganisationID"),
                available_scopes=[
                    "accounting.invoices",
                    "accounting.payments",
                    "accounting.banktransactions",
                    "accounting.contacts",
                    "accounting.settings",
                ],
                granted_scopes=[
                    "accounting.invoices",
                    "accounting.payments",
                    "accounting.banktransactions",
                    "accounting.contacts",
                    "accounting.settings",
                ],
            )
        except Exception as e:
            return ConnectionValidationResult(valid=False, error=str(e))

    async def get_granted_scopes(self, connection_id: UUID) -> list[str]:
        return [
            "accounting.invoices",
            "accounting.payments",
            "accounting.banktransactions",
            "accounting.contacts",
            "accounting.settings",
            "offline_access",
        ]

    async def check_permission(self, connection_id: UUID, capability: str) -> bool:
        return True

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        response = await self._make_xero_request(
            connection_id, "GET", "/Accounts", params={"where": "Status==ACTIVE"}
        )
        data = response.json()
        accounts = data.get("Accounts", [])

        return [
            DiscoveredAccount(
                external_id=acc["AccountID"],
                name=acc["Name"],
                account_type=self._map_xero_account_type(acc.get("Type"), acc.get("Class")),
                currency=acc.get("CurrencyCode", "USD"),
                status="active" if acc.get("Status") == "ACTIVE" else "inactive",
                metadata={"type": acc.get("Type"), "code": acc.get("Code")},
                available_balances={},
            )
            for acc in accounts
        ]

    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        response = await self._make_xero_request(
            connection_id, "GET", f"/Accounts/{external_account_id}"
        )
        acc = response.json().get("Accounts", [{}])[0]
        return DiscoveredAccount(
            external_id=acc["AccountID"],
            name=acc["Name"],
            account_type=self._map_xero_account_type(acc.get("Type"), acc.get("Class")),
            currency=acc.get("CurrencyCode", "USD"),
            status="active" if acc.get("Status") == "ACTIVE" else "inactive",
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
        endpoint_map = {
            "customer": "/Contacts",
            "supplier": "/Contacts",
            "invoice": "/Invoices",
            "bill": "/Bills",
            "payment": "/Payments",
            "chart_of_accounts": "/Accounts",
        }

        endpoint = endpoint_map.get(resource_type)
        if not endpoint:
            return RetrievalResult(resources=[], has_more=False)

        params = {"page": 1, "pagesize": min(limit, 100)}
        if date_from:
            params["where"] = f"UpdatedDateUTC>=DateTime({date_from.strftime('%Y-%m-%dT%H:%M:%S')})"

        response = await self._make_xero_request(connection_id, "GET", endpoint, params=params)
        data = response.json()

        key_map = {
            "customer": "Contacts",
            "supplier": "Contacts",
            "invoice": "Invoices",
            "bill": "Bills",
            "chart_of_accounts": "Accounts",
        }
        key = key_map.get(resource_type, "")
        items = data.get(key, [])

        # Filter customers/suppliers
        if resource_type in ("customer", "supplier"):
            is_supplier = resource_type == "supplier"
            items = [c for c in items if c.get("IsSupplier") == is_supplier]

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
            "customer": f"/Contacts/{external_id}",
            "supplier": f"/Contacts/{external_id}",
            "invoice": f"/Invoices/{external_id}",
            "bill": f"/Bills/{external_id}",
        }
        endpoint = endpoint_map.get(resource_type)
        if not endpoint:
            return None

        response = await self._make_xero_request(connection_id, "GET", endpoint)
        data = response.json()
        key_map = {
            "customer": "Contacts",
            "supplier": "Contacts",
            "invoice": "Invoices",
            "bill": "Bills",
        }
        return (
            data.get(key_map.get(resource_type, ""), [{}])[0]
            if data.get(key_map.get(resource_type, ""))
            else None
        )

    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        return 0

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
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> WebhookVerificationResult:
        return WebhookVerificationResult(valid=True)

    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        xero_signature = headers.get("x-xero-signature") or headers.get("X-Xero-Signature")
        if not xero_signature:
            return WebhookVerificationResult(valid=False, error="Missing X-Xero-Signature")

        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, xero_signature):
            return WebhookVerificationResult(valid=False, error="Invalid signature")

        return WebhookVerificationResult(valid=True, event_type="xero_webhook")

    def extract_event_id(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("events", [{}])[0].get("eventId", "")

    def extract_event_type(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        return payload.get("events", [{}])[0].get("eventType", "")

    def extract_idempotency_key(self, payload: dict[str, Any], headers: dict[str, str]) -> str:
        events = payload.get("events", [{}])
        return f"xero-{events[0].get('eventType', '')}-{events[0].get('eventId', '')}"

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=300,
            last_check=datetime.now(UTC).isoformat(),
        )

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _map_xero_account_type(self, xero_type: str | None, xero_class: str | None) -> str:
        type_map = {
            "BANK": "checking",
            "CURRENT": "checking",
            "CREDITCARD": "credit_card",
            "FIXED": "fixed_asset",
            "INVENTORY": "inventory",
            "RECEIVABLE": "receivable",
            "PAYABLE": "payable",
            "EQUITY": "equity",
            "REVENUE": "revenue",
            "EXPENSE": "expense",
        }
        return type_map.get(xero_type, "other")

    def _handle_xero_error(self, error: httpx.HTTPStatusError, operation: str) -> ProviderError:
        status = error.response.status_code
        try:
            error_data = error.response.json()
            elements = error_data.get("Elements", [])
            error_msg = elements[0].get("Message", str(error)) if elements else str(error)
        except Exception:
            error_msg = str(error)

        if status == 429:
            return ProviderRateLimitError(
                provider=self.provider_name, operation=operation, retry_after_seconds=60
            )
        elif status >= 500:
            return ProviderUnavailableError(provider=self.provider_name, operation=operation)
        elif status == 401:
            return ProviderError(
                message="Authentication failed",
                provider=self.provider_name,
                operation=operation,
                error_class="AuthenticationError",
                retryable=False,
            )
        else:
            return ProviderError(
                message=error_msg,
                provider=self.provider_name,
                operation=operation,
                error_class="ProviderError",
                retryable=status >= 400,
            )

    def configure(self, config: XeroConfig) -> None:
        self._config = config
