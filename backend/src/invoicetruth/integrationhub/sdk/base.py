"""IntegrationHub Provider Adapter Base Interfaces.

P16-004 — Provider Adapter Architecture & Integration SDK.

Defines abstract interfaces for integration providers following the same
pattern as TruthOCR providers but adapted for financial/business integrations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

# =============================================================================
# PROVIDER METADATA
# =============================================================================


@dataclass(frozen=True)
class ProviderCapability:
    """Describes a provider's capabilities."""

    provider_name: str
    category: str  # banking | accounting | payment_gateway | erp | business_app
    auth_methods: frozenset[str]  # oauth2 | api_key | basic | certificate | custom
    supported_countries: frozenset[str]  # ISO 3166-1 alpha-2
    supported_currencies: frozenset[str]  # ISO 4217
    supported_resources: frozenset[str]  # Resource types
    supports_webhooks: bool
    supported_webhook_events: frozenset[str] | None
    supports_historical_sync: bool
    max_historical_days: int | None
    rate_limit_rpm: int | None  # Requests per minute
    rate_limit_rpd: int | None  # Requests per day
    sandbox_available: bool
    estimated_cost_per_sync: str | None
    cost_currency: str | None


@dataclass(frozen=True)
class ProviderHealth:
    """Provider health status."""

    provider_name: str
    healthy: bool
    latency_ms: int | None
    error_rate: float | None
    last_check: str  # ISO timestamp
    details: dict[str, Any] | None = None
    degraded_reason: str | None = None


# =============================================================================
# ERROR HIERARCHY
# =============================================================================


class ProviderError(Exception):
    """Base exception for provider errors."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        operation: str,
        error_class: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.operation = operation
        self.error_class = error_class
        self.retryable = retryable
        self.details = details or {}

    def __str__(self) -> str:
        return f"[{self.provider}] {self.operation}: {self.error_class} - {super().__str__()}"


class ProviderRateLimitError(ProviderError):
    """Raised when provider rate limit is exceeded."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider rate limit exceeded",
            provider=provider,
            operation=operation,
            error_class="RateLimitExceeded",
            retryable=True,
            details=details or {"retry_after_seconds": retry_after_seconds},
        )
        self.retry_after_seconds = retry_after_seconds


class ProviderTimeoutError(ProviderError):
    """Raised when provider request times out."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        timeout_seconds: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            f"Provider {operation} timed out after {timeout_seconds}s",
            provider=provider,
            operation=operation,
            error_class="Timeout",
            retryable=True,
            details=details or {"timeout_seconds": timeout_seconds},
        )
        self.timeout_seconds = timeout_seconds


class ProviderConfigurationError(ProviderError):
    """Raised when provider configuration is invalid."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider configuration error",
            provider=provider,
            operation=operation,
            error_class="ConfigurationError",
            retryable=False,
            details=details,
        )


class ProviderUnavailableError(ProviderError):
    """Raised when provider is temporarily unavailable."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider temporarily unavailable",
            provider=provider,
            operation=operation,
            error_class="Unavailable",
            retryable=True,
            details=details,
        )


# =============================================================================
# RESULT TYPES
# =============================================================================


@dataclass(frozen=True)
class AuthResult:
    """Result of authentication operation."""

    success: bool
    access_token: str | None = None
    refresh_token: str | None = None
    id_token: str | None = None
    expires_at: datetime | None = None
    refresh_expires_at: datetime | None = None
    scopes: list[str] = field(default_factory=list)
    provider_user_id: str | None = None
    provider_org_id: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class ConnectionValidationResult:
    """Result of connection validation."""

    valid: bool
    provider_user_id: str | None = None
    provider_org_id: str | None = None
    available_scopes: list[str] = field(default_factory=list)
    granted_scopes: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass(frozen=True)
class DiscoveredAccount:
    """Discovered external account."""

    external_id: str
    name: str
    account_type: str  # checking | savings | credit | accounting_org | gateway | workspace
    currency: str | None = None
    status: str = "active"
    metadata: dict[str, Any] = field(default_factory=dict)
    parent_external_id: str | None = None
    available_balances: dict[str, Any] = field(
        default_factory=dict
    )  # current, available, statement


@dataclass(frozen=True)
class DiscoveredResource:
    """Discovered external resource (supplier, customer, invoice, etc.)."""

    resource_type: str  # supplier | customer | invoice | bill | chart_of_accounts | etc.
    external_id: str
    name: str
    status: str = "active"
    currency: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    parent_external_id: str | None = None


@dataclass(frozen=True)
class RetrievalResult:
    """Result of resource retrieval."""

    resources: list[dict[str, Any]]
    next_cursor: str | None = None
    has_more: bool = False
    total_count: int | None = None


@dataclass(frozen=True)
class SyncResult:
    """Result of synchronization operation."""

    records_processed: int
    records_created: int
    records_updated: int
    records_skipped: int
    records_failed: int
    duplicates_detected: int
    conflicts_detected: int
    checkpoint: str | None = None
    checkpoint_type: str | None = None
    errors: list[dict[str, Any]] = field(default_factory=list)
    duration_seconds: float | None = None


@dataclass(frozen=True)
class WebhookRegistrationResult:
    """Result of webhook registration."""

    success: bool
    provider_webhook_id: str | None = None
    provider_webhook_secret: str | None = None
    callback_url: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class WebhookVerificationResult:
    """Result of webhook signature verification."""

    valid: bool
    event_id: str | None = None
    event_type: str | None = None
    error: str | None = None


# =============================================================================
# PROVIDER INTERFACES
# =============================================================================


class AuthenticationProvider(ABC):
    """Interface for provider authentication."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities."""
        ...

    @abstractmethod
    async def initiate_oauth(
        self,
        connection_id: UUID,
        redirect_uri: str,
        scopes: list[str],
        state: str,
        pkce_challenge: str | None = None,
        pkce_challenge_method: str | None = None,
    ) -> str:
        """Initiate OAuth2 authorization flow.

        Returns the authorization URL to redirect the user to.
        """
        ...

    @abstractmethod
    async def exchange_authorization_code(
        self,
        connection_id: UUID,
        code: str,
        redirect_uri: str,
        pkce_verifier: str | None = None,
    ) -> AuthResult:
        """Exchange authorization code for tokens."""
        ...

    @abstractmethod
    async def refresh_tokens(
        self,
        connection_id: UUID,
        refresh_token: str,
    ) -> AuthResult:
        """Refresh access token using refresh token."""
        ...

    @abstractmethod
    async def revoke_tokens(
        self,
        connection_id: UUID,
        access_token: str | None = None,
        refresh_token: str | None = None,
    ) -> bool:
        """Revoke tokens at provider."""
        ...

    @abstractmethod
    async def validate_api_key(
        self,
        connection_id: UUID,
        api_key: str,
    ) -> ConnectionValidationResult:
        """Validate API key credentials."""
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider authentication service health."""
        ...


class ConnectionValidator(ABC):
    """Interface for validating connection status and permissions."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def validate_connection(
        self,
        connection_id: UUID,
    ) -> ConnectionValidationResult:
        """Validate that connection is active and has expected permissions."""
        ...

    @abstractmethod
    async def get_granted_scopes(
        self,
        connection_id: UUID,
    ) -> list[str]:
        """Get currently granted scopes from provider."""
        ...

    @abstractmethod
    async def check_permission(
        self,
        connection_id: UUID,
        capability: str,
    ) -> bool:
        """Check if connection has specific capability."""
        ...


class AccountDiscoveryProvider(ABC):
    """Interface for discovering external accounts."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def discover_accounts(
        self,
        connection_id: UUID,
    ) -> list[DiscoveredAccount]:
        """Discover available accounts (bank accounts, organizations, etc.)."""
        ...

    @abstractmethod
    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        """Get detailed information for a specific account."""
        ...


class ResourceRetrievalProvider(ABC):
    """Interface for retrieving resources from provider."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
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
        """List resources of a specific type with pagination."""
        ...

    @abstractmethod
    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        """Get a single resource by external ID."""
        ...

    @abstractmethod
    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        """Get total count of resources matching filters."""
        ...


class TransactionRetrievalProvider(ABC):
    """Interface for retrieving financial transactions."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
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
        """List transactions for an account."""
        ...

    @abstractmethod
    async def get_transaction(
        self,
        connection_id: UUID,
        account_external_id: str,
        transaction_external_id: str,
    ) -> dict[str, Any] | None:
        """Get a single transaction by external ID."""
        ...

    @abstractmethod
    async def get_account_balances(
        self,
        connection_id: UUID,
        account_external_id: str,
    ) -> dict[str, Any]:
        """Get account balances (current, available, statement)."""
        ...


class SynchronizationProvider(ABC):
    """Interface for data synchronization operations."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def sync_incremental(
        self,
        connection_id: UUID,
        resource_types: list[str],
        checkpoint: str | None = None,
        date_from: datetime | None = None,
    ) -> SyncResult:
        """Perform incremental synchronization from checkpoint."""
        ...

    @abstractmethod
    async def sync_full(
        self,
        connection_id: UUID,
        resource_types: list[str],
        date_from: datetime | None = None,
    ) -> SyncResult:
        """Perform full synchronization."""
        ...

    @abstractmethod
    async def get_sync_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
    ) -> str | None:
        """Get current sync checkpoint for resource type."""
        ...

    @abstractmethod
    async def validate_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
        checkpoint: str,
    ) -> bool:
        """Validate that checkpoint is still valid."""
        ...


class WebhookRegistrationProvider(ABC):
    """Interface for webhook registration and management."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def register_webhook(
        self,
        connection_id: UUID,
        callback_url: str,
        events: list[str],
        secret: str | None = None,
    ) -> WebhookRegistrationResult:
        """Register webhook endpoint with provider."""
        ...

    @abstractmethod
    async def unregister_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> bool:
        """Unregister webhook from provider."""
        ...

    @abstractmethod
    async def update_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
        callback_url: str | None = None,
        events: list[str] | None = None,
    ) -> WebhookRegistrationResult:
        """Update existing webhook registration."""
        ...

    @abstractmethod
    async def list_webhooks(
        self,
        connection_id: UUID,
    ) -> list[dict[str, Any]]:
        """List registered webhooks."""
        ...

    @abstractmethod
    async def verify_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> WebhookVerificationResult:
        """Verify webhook is active and receiving events."""
        ...


class WebhookVerificationProvider(ABC):
    """Interface for webhook signature verification."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        """Verify webhook signature."""
        ...

    @abstractmethod
    def extract_event_id(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        """Extract provider's event ID from webhook."""
        ...

    @abstractmethod
    def extract_event_type(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        """Extract provider's event type from webhook."""
        ...

    @abstractmethod
    def extract_idempotency_key(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        """Generate idempotency key for deduplication."""
        ...


# =============================================================================
# COMPOSITE ADAPTER
# =============================================================================


class ProviderAdapter(
    AuthenticationProvider,
    ConnectionValidator,
    AccountDiscoveryProvider,
    ResourceRetrievalProvider,
    TransactionRetrievalProvider,
    SynchronizationProvider,
    WebhookRegistrationProvider,
    WebhookVerificationProvider,
    ABC,
):
    """Composite interface for a complete provider adapter.

    Provider implementations should inherit from this class and implement
    only the capabilities they actually support. Unsupported methods should
    raise NotImplementedError with a clear message.
    """

    @property
    @abstractmethod
    def supported_capabilities(self) -> list[str]:
        """List of capability codes this adapter supports."""
        ...

    async def health_check(self) -> ProviderHealth:
        """Default health check - delegates to auth provider."""
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=None,
            error_rate=None,
            last_check=datetime.now().isoformat(),
        )

    # Default implementations for optional capabilities
    async def discover_accounts(self, connection_id: UUID) -> list[DiscoveredAccount]:
        raise NotImplementedError(f"{self.provider_name} does not support account discovery")

    async def get_account_details(
        self,
        connection_id: UUID,
        external_account_id: str,
    ) -> DiscoveredAccount | None:
        raise NotImplementedError(f"{self.provider_name} does not support account details")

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
        raise NotImplementedError(f"{self.provider_name} does not support resource listing")

    async def get_resource(
        self,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
    ) -> dict[str, Any] | None:
        raise NotImplementedError(f"{self.provider_name} does not support resource retrieval")

    async def get_resource_count(
        self,
        connection_id: UUID,
        resource_type: str,
        filters: dict[str, Any] | None = None,
    ) -> int:
        raise NotImplementedError(f"{self.provider_name} does not support resource counting")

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
        raise NotImplementedError(f"{self.provider_name} does not support transaction listing")

    async def get_transaction(
        self,
        connection_id: UUID,
        account_external_id: str,
        transaction_external_id: str,
    ) -> dict[str, Any] | None:
        raise NotImplementedError(f"{self.provider_name} does not support transaction retrieval")

    async def get_account_balances(
        self,
        connection_id: UUID,
        account_external_id: str,
    ) -> dict[str, Any]:
        raise NotImplementedError(f"{self.provider_name} does not support balance retrieval")

    async def sync_incremental(
        self,
        connection_id: UUID,
        resource_types: list[str],
        checkpoint: str | None = None,
        date_from: datetime | None = None,
    ) -> SyncResult:
        raise NotImplementedError(f"{self.provider_name} does not support incremental sync")

    async def sync_full(
        self,
        connection_id: UUID,
        resource_types: list[str],
        date_from: datetime | None = None,
    ) -> SyncResult:
        raise NotImplementedError(f"{self.provider_name} does not support full sync")

    async def get_sync_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
    ) -> str | None:
        raise NotImplementedError(f"{self.provider_name} does not support sync checkpoints")

    async def validate_checkpoint(
        self,
        connection_id: UUID,
        resource_type: str,
        checkpoint: str,
    ) -> bool:
        raise NotImplementedError(f"{self.provider_name} does not support checkpoint validation")

    async def register_webhook(
        self,
        connection_id: UUID,
        callback_url: str,
        events: list[str],
        secret: str | None = None,
    ) -> WebhookRegistrationResult:
        raise NotImplementedError(f"{self.provider_name} does not support webhook registration")

    async def unregister_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> bool:
        raise NotImplementedError(f"{self.provider_name} does not support webhook unregistration")

    async def update_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
        callback_url: str | None = None,
        events: list[str] | None = None,
    ) -> WebhookRegistrationResult:
        raise NotImplementedError(f"{self.provider_name} does not support webhook updates")

    async def list_webhooks(
        self,
        connection_id: UUID,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError(f"{self.provider_name} does not support webhook listing")

    async def verify_webhook(
        self,
        connection_id: UUID,
        provider_webhook_id: str,
    ) -> WebhookVerificationResult:
        raise NotImplementedError(f"{self.provider_name} does not support webhook verification")

    async def verify_signature(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> WebhookVerificationResult:
        raise NotImplementedError(f"{self.provider_name} does not support signature verification")

    def extract_event_id(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        raise NotImplementedError(f"{self.provider_name} does not support event ID extraction")

    def extract_event_type(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        raise NotImplementedError(f"{self.provider_name} does not support event type extraction")

    def extract_idempotency_key(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> str:
        raise NotImplementedError(
            f"{self.provider_name} does not support idempotency key extraction"
        )
