"""IntegrationHub Provider Adapter SDK.

P16-004 — Provider Adapter Architecture & Integration SDK.

Defines standardized interfaces for integration providers:
- Authentication
- Connection validation
- Account discovery
- Resource retrieval
- Transaction retrieval
- Data synchronization
- Webhook registration
- Webhook verification
- Error normalization
- Rate-limit handling
- Provider health checks
"""

from invoicetruth.integrationhub.sdk.base import (
    AccountDiscoveryProvider,
    AuthenticationProvider,
    ConnectionValidator,
    ProviderAdapter,
    ProviderCapability,
    ProviderConfigurationError,
    ProviderError,
    ProviderHealth,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ResourceRetrievalProvider,
    SynchronizationProvider,
    TransactionRetrievalProvider,
    WebhookRegistrationProvider,
    WebhookVerificationProvider,
)
from invoicetruth.integrationhub.sdk.registry import (
    ProviderRegistry,
    get_provider,
    list_providers,
    provider_registry,
    register_provider,
    select_provider,
)

__all__ = [
    # Base types
    "ProviderCapability",
    "ProviderHealth",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderTimeoutError",
    "ProviderConfigurationError",
    "ProviderUnavailableError",
    # Provider interfaces
    "AuthenticationProvider",
    "ConnectionValidator",
    "AccountDiscoveryProvider",
    "ResourceRetrievalProvider",
    "TransactionRetrievalProvider",
    "SynchronizationProvider",
    "WebhookRegistrationProvider",
    "WebhookVerificationProvider",
    "ProviderAdapter",
    # Registry
    "ProviderRegistry",
    "provider_registry",
    "register_provider",
    "get_provider",
    "list_providers",
    "select_provider",
]
