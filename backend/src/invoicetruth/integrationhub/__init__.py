"""IntegrationHub - External Banking, Accounting, Payment & Business Integrations.

P16-001 to P16-044 — IntegrationHub Module.

The IntegrationHub provides a secure, scalable, provider-independent integration platform
that connects InvoiceTruth with external financial and business applications.

Key Features:
- Provider-independent integration contracts
- Secure credential management with encryption at rest
- OAuth 2.0 and API key authorization
- Bank account and transaction synchronization
- Accounting software integration (suppliers, customers, invoices)
- Payment gateway integration
- Webhook infrastructure with signature verification
- Data mapping and transformation engine
- Conflict detection and resolution
- Synchronization scheduling and orchestration
- Comprehensive audit logging
"""

__version__ = "1.0.0"

# Re-export key components for convenience
from invoicetruth.integrationhub.domain.models import (
    DataMapping,
    ExternalIdentifier,
    ExternalResource,
    IntegrationAuditEvent,
    IntegrationConnection,
    IntegrationCredentialReference,
    IntegrationDefinition,
    IntegrationError,
    IntegrationProvider,
    OAuthGrant,
    RetryAttempt,
    SyncCheckpoint,
    SyncExecution,
    SyncJob,
    WebhookEvent,
    WebhookSubscription,
)
from invoicetruth.integrationhub.sdk.base import (
    ProviderAdapter,
    ProviderCapability,
    ProviderError,
    ProviderHealth,
)
from invoicetruth.integrationhub.sdk.registry import (
    get_provider,
    provider_registry,
    register_provider,
)

__all__ = [
    # Domain models
    "IntegrationProvider",
    "IntegrationDefinition",
    "IntegrationConnection",
    "IntegrationCredentialReference",
    "OAuthGrant",
    "ExternalResource",
    "ExternalIdentifier",
    "DataMapping",
    "SyncJob",
    "SyncCheckpoint",
    "SyncExecution",
    "WebhookSubscription",
    "WebhookEvent",
    "IntegrationError",
    "RetryAttempt",
    "IntegrationAuditEvent",
    # SDK
    "ProviderAdapter",
    "ProviderCapability",
    "ProviderHealth",
    "ProviderError",
    "provider_registry",
    "register_provider",
    "get_provider",
]
