"""IntegrationHub Domain Models.

P16-002 through P16-003 — Integration Domain Model & Database Schema.

Defines the complete integration domain for connecting InvoiceTruth with
external financial and business applications.

Key design principles:
1. Provider-independent integration contracts.
2. Provider-specific functionality encapsulated in adapters.
3. Credential management with encryption at rest.
4. Tenant-scoped connections with strict isolation.
5. Idempotent synchronization with checkpoints.
6. Webhook signature verification and replay protection.
7. Audit trail for all integration operations.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# IntegrationProvider.category: banking | accounting | payment_gateway | erp | business_app
# IntegrationProvider.auth_method: oauth2 | api_key | basic | certificate | custom
# IntegrationProvider.status: active | deprecated | disabled

# IntegrationDefinition.connection_type: oauth2 | api_key | webhook_only | hybrid
# IntegrationDefinition.sync_direction: pull | push | bidirectional

# IntegrationConnection.status: not_connected | authorization_pending | connected |
#     synchronizing | temporarily_unavailable | auth_expired | permission_revoked |
#     error | disconnected
# IntegrationConnection.sync_strategy: incremental | full | event_driven | hybrid

# IntegrationCredentialReference.credential_type: oauth2_tokens | api_key | basic_auth | certificate
# IntegrationCredentialReference.encryption_status: encrypted | plaintext (for migration)

# OAuthGrant.grant_type: authorization_code | client_credentials | refresh_token | device_code
# OAuthGrant.status: active | expired | revoked | failed

# ExternalResource.resource_type: bank_account | accounting_organization | payment_gateway_account |
#     erp_organization | workspace | supplier | customer | invoice | bill | transaction |
#     settlement | refund | account_balance | chart_of_accounts

# DataMapping.mapping_type: field | entity | status | category | custom
# DataMapping.direction: pull | push | bidirectional

# SyncJob.job_type: initial | incremental | full | catch_up | event_driven | manual
# SyncJob.status: scheduled | running | completed | failed | cancelled | paused

# SyncCheckpoint.checkpoint_type: cursor | timestamp | page_token | custom
# SyncExecution.status: pending | running | completed | failed | partial | cancelled

# WebhookSubscription.status: active | paused | failed | revoked
# WebhookEvent.status: received | validated | processing | completed | failed | duplicate |
# dead_letter
# WebhookEvent.delivery_status: pending | delivered | failed | retrying | expired

# IntegrationError.error_class: authentication | authorization | rate_limit | network |
#     provider_unavailable | invalid_response | schema_change | webhook_verification |
#     data_mapping | conflict | permission | configuration | unknown
# IntegrationError.severity: warning | error | critical

# RetryAttempt.status: scheduled | running | succeeded | failed | exhausted
# RetryAttempt.backoff_strategy: exponential | linear | fixed | custom

# IntegrationAuditEvent.event_type: connection.created | connection.authorized | connection.updated
# |
#     connection.disconnected | account.mapped | account.unmapped | sync.started |
#     sync.completed | sync.failed | webhook.received | webhook.processed | webhook.failed |
#     credential.rotated | credential.revoked | permission.changed | mapping.updated |
#     error.retry | error.resolved | provider.health_changed
# IntegrationAuditEvent.outcome: success | denied | failure


# =============================================================================
# PROVIDER REGISTRY & DISCOVERY
# =============================================================================


class IntegrationProvider(Base):
    """Registry of available integration providers.

    This table defines all known external providers that InvoiceTruth can integrate with.
    It is populated at deployment/migration time and rarely changes at runtime.
    """

    __tablename__ = "integration_providers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal provider identifier",
    )

    # Provider identification
    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        comment="Machine-readable provider name (e.g., 'quickbooks', 'razorpay', 'stripe')",
    )

    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable provider name",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Provider description and capabilities summary",
    )

    category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Provider category: banking | accounting | payment_gateway | erp | business_app",
    )

    # Provider metadata
    website_url: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    documentation_url: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    logo_url: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    # Authentication
    auth_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="oauth2 | api_key | basic | certificate | custom",
    )

    oauth2_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="OAuth2 configuration template: {auth_url, token_url, scopes, pkce_support}",
    )

    api_key_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="API key configuration template: {header_name, prefix_format}",
    )

    # Supported regions and currencies
    supported_countries: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="ISO 3166-1 alpha-2 country codes",
    )

    supported_currencies: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="ISO 4217 currency codes",
    )

    # Capabilities
    supported_resources: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Resource types this provider supports",
    )

    webhook_support: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether provider supports webhooks",
    )

    webhook_events: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of supported webhook event types",
    )

    historical_data_access: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether provider supports historical data retrieval",
    )

    max_historical_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Maximum days of historical data available",
    )

    # Rate limits and constraints
    rate_limit_requests_per_minute: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    rate_limit_requests_per_day: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    sandbox_available: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    # Restrictions and notes
    known_restrictions: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Known limitations, regional restrictions, special requirements",
    )

    compliance_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Regulatory compliance considerations (PCI, GDPR, etc.)",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | deprecated | disabled",
    )

    version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="1",
        comment="Provider adapter version",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        CheckConstraint(
            "category IN ('banking','accounting','payment_gateway','erp','business_app')",
            name="ck_integration_providers_category",
        ),
        CheckConstraint(
            "auth_method IN ('oauth2','api_key','basic','certificate','custom')",
            name="ck_integration_providers_auth_method",
        ),
        CheckConstraint(
            "status IN ('active','deprecated','disabled')",
            name="ck_integration_providers_status",
        ),
        Index("ix_integration_providers_category", "category"),
        Index("ix_integration_providers_status", "status"),
        {"comment": "Registry of available integration providers"},
    )

    def __repr__(self) -> str:
        return (
            f"<IntegrationProvider name={self.name} category={self.category} status={self.status}>"
        )


class IntegrationDefinition(Base):
    """Configuration template for a specific provider integration.

    Defines how InvoiceTruth connects to and synchronizes with a provider.
    Multiple connections can use the same definition with different credentials.
    """

    __tablename__ = "integration_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Definition metadata
    code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable code (e.g., 'quickbooks_online', 'razorpay_gateway')",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Connection configuration
    connection_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="oauth2 | api_key | webhook_only | hybrid",
    )

    sync_direction: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pull",
        comment="pull | push | bidirectional",
    )

    # Default sync configuration
    default_sync_interval_minutes: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=60,
        comment="Default synchronization interval in minutes",
    )

    supported_sync_strategies: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Supported strategies: incremental, full, event_driven, hybrid",
    )

    # Required permissions/scopes
    required_scopes: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="OAuth2 scopes or API permissions required",
    )

    optional_scopes: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Optional scopes for extended functionality",
    )

    # Resource mappings
    resource_mappings: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Default resource type mappings to InvoiceTruth entities",
    )

    # Field mappings
    default_field_mappings: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Default field-level mappings for this provider",
    )

    # Status mapping
    status_mappings: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Provider status -> InvoiceTruth status mappings",
    )

    # Webhook configuration
    webhook_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Webhook registration and verification configuration",
    )

    # Feature flags
    supports_incremental_sync: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    supports_full_sync: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    supports_real_time: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    # Versioning
    version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="1",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["provider_id"],
            ["integration_providers.id"],
            name="fk_integration_definitions_provider",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "connection_type IN ('oauth2','api_key','webhook_only','hybrid')",
            name="ck_integration_definitions_connection_type",
        ),
        CheckConstraint(
            "sync_direction IN ('pull','push','bidirectional')",
            name="ck_integration_definitions_sync_direction",
        ),
        UniqueConstraint(
            "provider_id",
            "code",
            name="uq_integration_definitions_provider_code",
        ),
        Index("ix_integration_definitions_provider", "provider_id"),
        Index("ix_integration_definitions_active", "is_active"),
        {"comment": "Integration configuration templates per provider"},
    )

    def __repr__(self) -> str:
        return f"<IntegrationDefinition code={self.code} provider_id={self.provider_id}>"


# =============================================================================
# CONNECTION MANAGEMENT
# =============================================================================


class IntegrationConnection(Base):
    """Tenant-scoped connection to an external provider.

    Each organization can have multiple connections to the same provider
    (e.g., multiple bank accounts, multiple accounting organizations).
    """

    __tablename__ = "integration_connections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    definition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Connection identity
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="User-defined connection name (e.g., 'Main Bank Account', 'US QuickBooks')",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Connection status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="not_connected",
        comment="not_connected | authorization_pending | connected | synchronizing | "
        "temporarily_unavailable | auth_expired | permission_revoked | error | disconnected",
    )

    status_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Human-readable reason for current status",
    )

    status_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    # Synchronization configuration
    sync_strategy: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="incremental",
        comment="incremental | full | event_driven | hybrid",
    )

    sync_interval_minutes: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=60,
    )

    sync_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    last_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Last successful synchronization timestamp",
    )

    last_sync_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="completed | failed | partial",
    )

    last_sync_record_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    next_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Selected scopes/permissions (subset of definition's required/optional)
    active_scopes: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Provider-specific connection metadata
    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Provider-specific connection data (e.g., realm_id for QuickBooks)",
    )

    # Account selection (which external accounts are active)
    selected_accounts: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of external account IDs selected for synchronization",
    )

    # Error tracking
    consecutive_failures: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_error_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_error_class: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    last_error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Ownership
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    disconnected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_integration_connections_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["definition_id"],
            ["integration_definitions.id"],
            name="fk_integration_connections_definition",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_integration_connections_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_integration_connections_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('not_connected','authorization_pending','connected','synchronizing',"
            "'temporarily_unavailable','auth_expired','permission_revoked','error','disconnected')",
            name="ck_integration_connections_status",
        ),
        CheckConstraint(
            "sync_strategy IN ('incremental','full','event_driven','hybrid')",
            name="ck_integration_connections_sync_strategy",
        ),
        UniqueConstraint(
            "organization_id",
            "definition_id",
            "name",
            name="uq_integration_connections_org_def_name",
        ),
        Index("ix_integration_connections_org", "organization_id"),
        Index("ix_integration_connections_status", "status"),
        Index("ix_integration_connections_next_sync", "next_sync_at"),
        {"comment": "Tenant-scoped connections to external providers"},
    )

    def __repr__(self) -> str:
        return f"<IntegrationConnection id={self.id} name={self.name} status={self.status}>"


class IntegrationCredentialReference(Base):
    """Encrypted credential reference for integration connections.

    Actual credentials are encrypted and stored in a secrets manager or
    encrypted column. This table holds metadata and references only.
    """

    __tablename__ = "integration_credential_references"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        unique=True,
    )

    # Credential identification
    credential_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="oauth2_tokens | api_key | basic_auth | certificate",
    )

    # Encryption metadata
    encryption_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="encrypted",
        comment="encrypted | plaintext (for migration only)",
    )

    encryption_key_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Reference to encryption key in KMS/secrets manager",
    )

    # Encrypted payload (if stored in DB) or reference to secrets manager
    encrypted_credentials: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Encrypted credential payload (alternative to secrets manager reference)",
    )

    secrets_manager_ref: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment=(
            "Reference to secrets manager (e.g., AWS Secrets Manager ARN, HashiCorp Vault path)"
        ),
    )

    # OAuth2 specific fields (when credential_type = oauth2_tokens)
    access_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    refresh_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Rotation tracking
    rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rotation_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    next_rotation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Revocation
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    revocation_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_credentials_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_integration_credentials_revoker",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "credential_type IN ('oauth2_tokens','api_key','basic_auth','certificate')",
            name="ck_integration_credentials_type",
        ),
        CheckConstraint(
            "encryption_status IN ('encrypted','plaintext')",
            name="ck_integration_credentials_encryption",
        ),
        Index("ix_integration_credentials_connection", "connection_id"),
        Index("ix_integration_credentials_next_rotation", "next_rotation_at"),
        {"comment": "Encrypted credential references for integration connections"},
    )

    def __repr__(self) -> str:
        return (
            f"<IntegrationCredentialReference connection_id="
            f"{self.connection_id} type="
            f"{self.credential_type}>"
        )


# =============================================================================
# OAUTH2 AUTHORIZATION
# =============================================================================


class OAuthGrant(Base):
    """OAuth2 authorization grant for a connection.

    Tracks the authorization flow state, tokens, and grant lifecycle.
    """

    __tablename__ = "oauth_grants"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Grant identification
    grant_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="authorization_code | client_credentials | refresh_token | device_code",
    )

    # OAuth2 state
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | expired | revoked | failed",
    )

    # Scopes granted
    scopes: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
    )

    # Tokens (encrypted references)
    access_token_ref: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Reference to encrypted access token in credential store",
    )

    refresh_token_ref: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Reference to encrypted refresh token in credential store",
    )

    id_token_ref: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Reference to encrypted ID token (OpenID Connect)",
    )

    # Token lifecycle
    access_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    refresh_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Authorization metadata
    authorized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    authorized_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Provider metadata
    provider_user_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="User ID in provider's system",
    )

    provider_organization_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Organization/realm ID in provider's system",
    )

    # PKCE
    pkce_code_verifier: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="PKCE verifier or pending one-use OAuth state value",
    )

    # Revocation
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_oauth_grants_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["authorized_by_user_id"],
            ["users.id"],
            name="fk_oauth_grants_authorizer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_oauth_grants_revoker",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "grant_type IN "
                "('authorization_code','client_credentials','"
                "refresh_token','device_code')"
            ),
            name="ck_oauth_grants_grant_type",
        ),
        CheckConstraint(
            "status IN ('active','expired','revoked','failed')",
            name="ck_oauth_grants_status",
        ),
        Index("ix_oauth_grants_connection", "connection_id"),
        Index("ix_oauth_grants_status", "status"),
        Index("ix_oauth_grants_access_expires", "access_token_expires_at"),
        {"comment": "OAuth2 authorization grants for integration connections"},
    )

    def __repr__(self) -> str:
        return (
            f"<OAuthGrant connection_id={self.connection_id}"
            f" type={self.grant_type} status={self.status}>"
        )


# =============================================================================
# EXTERNAL RESOURCES & IDENTIFIERS
# =============================================================================


class IntegrationCapability(Base):
    """Granular capability flag for a connection.

    Enables feature-level permission control (e.g., read transactions, write invoices).
    """

    __tablename__ = "integration_capabilities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Capability identification
    capability_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Machine-readable capability (e.g., 'transactions.read', 'invoices.write')",
    )

    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Grant status
    is_granted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    granted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Scope mapping
    required_scopes: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Constraints
    rate_limit_per_minute: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    rate_limit_per_day: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_capabilities_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["granted_by_user_id"],
            ["users.id"],
            name="fk_integration_capabilities_granter",
            ondelete="SET NULL",
        ),
        UniqueConstraint(
            "connection_id",
            "capability_code",
            name="uq_integration_capabilities_connection_code",
        ),
        Index("ix_integration_capabilities_connection", "connection_id"),
        Index("ix_integration_capabilities_granted", "is_granted"),
        {"comment": "Granular capability flags for integration connections"},
    )

    def __repr__(self) -> str:
        return (
            f"<IntegrationCapability connection_id="
            f"{self.connection_id} code="
            f"{self.capability_code} granted="
            f"{self.is_granted}>"
        )


class ExternalResource(Base):
    """External resource discovered or synchronized from a provider.

    Represents accounts, organizations, suppliers, customers, etc. in external systems.
    """

    __tablename__ = "external_resources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Resource identification
    resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="bank_account | accounting_organization | payment_gateway_account | "
        "erp_organization | workspace | supplier | customer | invoice | bill | "
        "transaction | settlement | refund | account_balance | chart_of_accounts",
    )

    external_id: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        comment="Provider's identifier for this resource",
    )

    external_parent_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Parent resource external ID (e.g., organization for bank account)",
    )

    # Resource metadata
    display_name: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    resource_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Full provider resource representation (for audit/debugging)",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        comment="active | inactive | archived | deleted",
    )

    # Synchronization
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    sync_hash: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Hash of resource data for change detection",
    )

    # InvoiceTruth mapping
    mapped_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="InvoiceTruth entity type this maps to (e.g., 'financial_account', 'entity')",
    )

    mapped_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="InvoiceTruth entity ID",
    )

    mapping_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    mapping_confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Selection
    selected_for_sync: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_external_resources_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["mapping_confirmed_by_user_id"],
            ["users.id"],
            name="fk_external_resources_mapper",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "resource_type IN ('bank_account','accounting_organization','payment_gateway_account',"
            "'erp_organization','workspace','supplier','customer','invoice','bill','transaction',"
            "'settlement','refund','account_balance','chart_of_accounts','credit_note','payment','journal_entry',"
            "'bank_transaction','identity','investment_holding','liability','payout','dispute')",
            name="ck_external_resources_type",
        ),
        UniqueConstraint(
            "connection_id",
            "resource_type",
            "external_id",
            name="uq_external_resources_connection_type_id",
        ),
        Index("ix_external_resources_connection", "connection_id"),
        Index("ix_external_resources_type", "resource_type"),
        Index("ix_external_resources_mapped", "mapped_entity_type", "mapped_entity_id"),
        Index("ix_external_resources_sync", "last_synced_at"),
        {"comment": "External resources discovered from integration providers"},
    )

    def __repr__(self) -> str:
        return f"<ExternalResource type={self.resource_type} external_id={self.external_id}>"


class ExternalIdentifier(Base):
    """External identifier mapping for cross-system entity resolution.

    Tracks all known external identifiers for InvoiceTruth entities.
    """

    __tablename__ = "external_identifiers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # InvoiceTruth entity
    entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="InvoiceTruth entity type (e.g., 'entity', 'financial_account', 'document')",
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # External identifier
    provider_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    external_id: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
    )

    external_id_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Type of external ID (e.g., 'supplier_id', 'customer_id', 'account_id')",
    )

    # Confidence and verification
    match_confidence: Mapped[float | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
        comment="Match confidence 0.0-1.0",
    )

    verification_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="unverified",
        comment="unverified | verified | rejected | conflict",
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Source
    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="sync",
        comment="sync | manual | import | deduction",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_external_identifiers_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["provider_id"],
            ["integration_providers.id"],
            name="fk_external_identifiers_provider",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_external_identifiers_connection",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_external_identifiers_verifier",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "verification_status IN ('unverified','verified','rejected','conflict')",
            name="ck_external_identifiers_verification",
        ),
        UniqueConstraint(
            "provider_id",
            "entity_type",
            "entity_id",
            "external_id",
            name="uq_external_identifiers_provider_entity_external",
        ),
        Index("ix_external_identifiers_org_entity", "organization_id", "entity_type", "entity_id"),
        Index("ix_external_identifiers_external", "provider_id", "external_id"),
        Index("ix_external_identifiers_verification", "verification_status"),
        {"comment": "External identifier mappings for cross-system entity resolution"},
    )

    def __repr__(self) -> str:
        return (
            f"<ExternalIdentifier entity={self.entity_type}:"
            f"{self.entity_id} provider={self.provider_id} "
            f"external={self.external_id}>"
        )


# =============================================================================
# DATA MAPPING
# =============================================================================


class DataMapping(Base):
    """Field and entity mapping configuration for a connection.

    Defines how external provider fields map to InvoiceTruth fields.
    """

    __tablename__ = "data_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Mapping identification
    mapping_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="field | entity | status | category | custom",
    )

    source_resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="External resource type this mapping applies to",
    )

    source_field_path: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="JSONPath or dot-notation path to source field",
    )

    target_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="InvoiceTruth entity type",
    )

    target_field_path: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="InvoiceTruth field path",
    )

    # Transformation
    transform_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="direct | date_format | currency_normalize | status_map | category_map | custom",
    )

    transform_config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Transformation configuration (e.g., date format string, status mapping table)",
    )

    # Direction
    direction: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pull",
        comment="pull | push | bidirectional",
    )

    # Constraints
    is_required: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    default_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Validation
    validation_rules: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Priority (for overlapping mappings)
    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_data_mappings_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_data_mappings_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_data_mappings_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "mapping_type IN ('field','entity','status','category','custom')",
            name="ck_data_mappings_type",
        ),
        CheckConstraint(
            "direction IN ('pull','push','bidirectional')",
            name="ck_data_mappings_direction",
        ),
        Index("ix_data_mappings_connection", "connection_id"),
        Index("ix_data_mappings_source", "source_resource_type", "source_field_path"),
        Index("ix_data_mappings_target", "target_entity_type", "target_field_path"),
        {"comment": "Field and entity mapping configuration for integration connections"},
    )

    def __repr__(self) -> str:
        return (
            f"<DataMapping {self.source_field_path} -> {self.target_field_path} ({self.direction})>"
        )


# =============================================================================
# SYNCHRONIZATION
# =============================================================================


class SyncJob(Base):
    """Synchronization job definition for a connection.

    Defines what, when, and how to synchronize.
    """

    __tablename__ = "sync_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Job identity
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    job_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="initial | incremental | full | catch_up | event_driven | manual",
    )

    # Resource selection
    resource_types: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Resource types to synchronize (empty = all)",
    )

    # Filters
    date_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Override for incremental sync start date",
    )

    filters: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Scheduling
    cron_expression: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Cron expression for scheduled execution (UTC)",
    )

    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
    )

    # Execution control
    max_concurrent_executions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    timeout_minutes: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=60,
    )

    retry_on_failure: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    max_retries: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    retry_backoff_minutes: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=5,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="scheduled",
        comment="scheduled | running | completed | failed | cancelled | paused",
    )

    enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    last_executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    next_execution_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Ownership
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_jobs_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_sync_jobs_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_sync_jobs_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "job_type IN ('initial','incremental','full','catch_up','event_driven','manual')",
            name="ck_sync_jobs_type",
        ),
        CheckConstraint(
            "status IN ('scheduled','running','completed','failed','cancelled','paused')",
            name="ck_sync_jobs_status",
        ),
        Index("ix_sync_jobs_connection", "connection_id"),
        Index("ix_sync_jobs_status", "status"),
        Index("ix_sync_jobs_next_execution", "next_execution_at"),
        Index("ix_sync_jobs_cron", "cron_expression"),
        {"comment": "Synchronization job definitions for integration connections"},
    )

    def __repr__(self) -> str:
        return f"<SyncJob id={self.id} name={self.name} type={self.job_type}>"


class SyncCheckpoint(Base):
    """Synchronization checkpoint for resumable sync operations.

    Stores the position in the provider's data stream to enable
    incremental synchronization and resume after interruption.
    """

    __tablename__ = "sync_checkpoints"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Checkpoint identification
    resource_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    checkpoint_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="cursor | timestamp | page_token | custom",
    )

    # Checkpoint value
    checkpoint_value: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Cursor, timestamp, page token, or custom checkpoint data",
    )

    # Metadata
    records_processed: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_record_external_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
    )

    last_record_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Status
    is_complete: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_checkpoints_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["job_id"],
            ["sync_jobs.id"],
            name="fk_sync_checkpoints_job",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "checkpoint_type IN ('cursor','timestamp','page_token','custom')",
            name="ck_sync_checkpoints_type",
        ),
        UniqueConstraint(
            "connection_id",
            "resource_type",
            "checkpoint_type",
            name="uq_sync_checkpoints_connection_resource_type",
        ),
        Index("ix_sync_checkpoints_connection", "connection_id"),
        Index("ix_sync_checkpoints_job", "job_id"),
        {"comment": "Synchronization checkpoints for resumable sync operations"},
    )

    def __repr__(self) -> str:
        return (
            f"<SyncCheckpoint connection_id="
            f"{self.connection_id} resource="
            f"{self.resource_type} type="
            f"{self.checkpoint_type}>"
        )


class SyncExecution(Base):
    """Execution record for a synchronization job run.

    Tracks progress, results, and errors for each sync execution.
    """

    __tablename__ = "sync_executions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Execution identity
    execution_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="scheduled | manual | retry | event_driven",
    )

    triggered_by: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="user_id | scheduler | webhook | retry_policy",
    )

    resource_types: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        server_default=sa.text("'[]'::jsonb"),
    )

    # Progress
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending | running | completed | failed | partial | cancelled",
    )

    progress_percent: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    current_resource_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Counters
    total_records_fetched: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    records_created: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    records_updated: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)

    records_skipped: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    records_failed: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    duplicates_detected: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    conflicts_detected: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Errors
    error_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_error_class: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    last_error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Timing
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    duration_seconds: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Checkpoint reference
    checkpoint_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Idempotency
    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id"],
            ["sync_jobs.id"],
            name="fk_sync_executions_job",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_executions_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["checkpoint_id"],
            ["sync_checkpoints.id"],
            name="fk_sync_executions_checkpoint",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "execution_type IN ('scheduled','manual','retry','event_driven')",
            name="ck_sync_executions_type",
        ),
        CheckConstraint(
            "status IN ('pending','running','completed','failed','partial','cancelled')",
            name="ck_sync_executions_status",
        ),
        UniqueConstraint(
            "job_id",
            "idempotency_key",
            name="uq_sync_executions_job_idempotency",
        ),
        Index("ix_sync_executions_job", "job_id"),
        Index("ix_sync_executions_connection", "connection_id"),
        Index("ix_sync_executions_status", "status"),
        Index("ix_sync_executions_created", "created_at"),
        {"comment": "Synchronization execution records for audit and debugging"},
    )

    def __repr__(self) -> str:
        return (
            f"<SyncExecution job_id={self.job_id} status="
            f"{self.status} progress={self.progress_percent}"
            f"%>"
        )


# =============================================================================
# WEBHOOKS
# =============================================================================


class WebhookSubscription(Base):
    """Webhook subscription for a connection.

    Manages webhook endpoint registration with external providers.
    """

    __tablename__ = "webhook_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Subscription identity
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Provider webhook registration
    provider_webhook_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Provider's webhook/subscription ID",
    )

    provider_webhook_secret_ref: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Reference to encrypted webhook signing secret",
    )

    # Endpoint
    callback_url: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        comment="InvoiceTruth webhook endpoint URL",
    )

    # Events
    subscribed_events: Mapped[list[str]] = mapped_column(
        JSONBType(),
        nullable=False,
        default=list,
        comment="Event types this subscription handles",
    )

    # Verification
    verification_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending | verified | failed",
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    verification_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | paused | failed | revoked",
    )

    # Delivery tracking
    consecutive_failures: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_delivery_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    # Retry
    retry_policy: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Custom retry policy for this subscription",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_webhook_subscriptions_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_webhook_subscriptions_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "verification_status IN ('pending','verified','failed')",
            name="ck_webhook_subscriptions_verification",
        ),
        CheckConstraint(
            "status IN ('active','paused','failed','revoked')",
            name="ck_webhook_subscriptions_status",
        ),
        Index("ix_webhook_subscriptions_connection", "connection_id"),
        Index("ix_webhook_subscriptions_status", "status"),
        Index("ix_webhook_subscriptions_provider_id", "provider_webhook_id"),
        {"comment": "Webhook subscriptions for integration connections"},
    )

    def __repr__(self) -> str:
        return (
            f"<WebhookSubscription id={self.id} "
            f"connection_id={self.connection_id} status="
            f"{self.status}>"
        )


class WebhookEvent(Base):
    """Incoming webhook event from an external provider.

    Stored for processing, audit, and replay capability.
    """

    __tablename__ = "webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Event identification
    provider_event_id: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        comment="Provider's unique event identifier",
    )

    provider_event_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Provider's event type (e.g., 'transaction.created', 'invoice.updated')",
    )

    # Normalized event
    normalized_event_type: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="InvoiceTruth normalized event type",
    )

    # Payload
    raw_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="Original webhook payload from provider",
    )

    raw_headers: Mapped[dict[str, str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Original webhook headers (for signature verification)",
    )

    # Signature verification
    signature_verified: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    signature_verification_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Processing
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="received",
        comment="received | validated | processing | completed | failed | duplicate | dead_letter",
    )

    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_duration_ms: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Idempotency
    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Hash of provider_event_id + subscription_id for deduplication",
    )

    # Retry
    retry_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Delivery tracking
    delivery_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending | delivered | failed | retrying | expired",
    )

    delivery_attempts: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    last_delivery_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_delivery_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["subscription_id"],
            ["webhook_subscriptions.id"],
            name="fk_webhook_events_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_webhook_events_connection",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "status IN "
                "('received','validated','processing','comple"
                "ted','failed','duplicate','dead_letter')"
            ),
            name="ck_webhook_events_status",
        ),
        CheckConstraint(
            "delivery_status IN ('pending','delivered','failed','retrying','expired')",
            name="ck_webhook_events_delivery_status",
        ),
        UniqueConstraint(
            "subscription_id",
            "idempotency_key",
            name="uq_webhook_events_subscription_idempotency",
        ),
        Index("ix_webhook_events_subscription", "subscription_id"),
        Index("ix_webhook_events_connection", "connection_id"),
        Index("ix_webhook_events_status", "status"),
        Index("ix_webhook_events_delivery", "delivery_status", "next_retry_at"),
        Index("ix_webhook_events_received", "received_at"),
        Index("ix_webhook_events_provider_event", "provider_event_id"),
        {"comment": "Incoming webhook events from external providers"},
    )

    def __repr__(self) -> str:
        return f"<WebhookEvent id={self.id} type={self.provider_event_type} status={self.status}>"


# =============================================================================
# ERROR HANDLING & RETRY
# =============================================================================


class IntegrationError(Base):
    """Integration error tracking for debugging and recovery.

    Captures errors from synchronization, webhook processing, and API calls.
    """

    __tablename__ = "integration_errors"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Error identification
    error_class: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="authentication | authorization | rate_limit | network | "
        "provider_unavailable | invalid_response | schema_change | "
        "webhook_verification | data_mapping | conflict | permission | "
        "configuration | unknown",
    )

    error_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Provider-specific error code",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="error",
        comment="warning | error | critical",
    )

    message: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Context
    resource_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    resource_external_id: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
    )

    operation: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="sync | webhook | api_call | auth_refresh | mapping",
    )

    # Resolution
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="open",
        comment="open | investigating | resolved | ignored | permanent",
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    resolution_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Retry tracking
    retry_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Occurrence
    first_occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    last_occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    occurrence_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_errors_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_integration_errors_resolver",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "error_class IN ('authentication','authorization','rate_limit','network',"
            "'provider_unavailable','invalid_response','schema_change','webhook_verification',"
            "'data_mapping','conflict','permission','configuration','unknown')",
            name="ck_integration_errors_class",
        ),
        CheckConstraint(
            "severity IN ('warning','error','critical')",
            name="ck_integration_errors_severity",
        ),
        CheckConstraint(
            "status IN ('open','investigating','resolved','ignored','permanent')",
            name="ck_integration_errors_status",
        ),
        Index("ix_integration_errors_connection", "connection_id"),
        Index("ix_integration_errors_class", "error_class"),
        Index("ix_integration_errors_status", "status"),
        Index("ix_integration_errors_next_retry", "next_retry_at"),
        Index("ix_integration_errors_occurred", "first_occurred_at"),
        {"comment": "Integration error tracking for debugging and recovery"},
    )

    def __repr__(self) -> str:
        return f"<IntegrationError id={self.id} class={self.error_class} severity={self.severity}>"


class RetryAttempt(Base):
    """Retry attempt record for failed operations.

    Tracks retry execution for sync jobs, webhook deliveries, and API calls.
    """

    __tablename__ = "retry_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    connection_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source reference
    error_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    execution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    webhook_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Retry configuration
    retry_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="sync_execution | webhook_delivery | api_call | auth_refresh",
    )

    backoff_strategy: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="exponential",
        comment="exponential | linear | fixed | custom",
    )

    base_delay_seconds: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=60,
    )

    max_delay_seconds: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3600,
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    # Execution
    attempt_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="scheduled",
        comment="scheduled | running | succeeded | failed | exhausted",
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    duration_seconds: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Result
    result: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_retry_attempts_connection",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["error_id"],
            ["integration_errors.id"],
            name="fk_retry_attempts_error",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["execution_id"],
            ["sync_executions.id"],
            name="fk_retry_attempts_execution",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["webhook_event_id"],
            ["webhook_events.id"],
            name="fk_retry_attempts_webhook",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "retry_type IN ('sync_execution','webhook_delivery','api_call','auth_refresh')",
            name="ck_retry_attempts_type",
        ),
        CheckConstraint(
            "backoff_strategy IN ('exponential','linear','fixed','custom')",
            name="ck_retry_attempts_backoff",
        ),
        CheckConstraint(
            "status IN ('scheduled','running','succeeded','failed','exhausted')",
            name="ck_retry_attempts_status",
        ),
        Index("ix_retry_attempts_connection", "connection_id"),
        Index("ix_retry_attempts_status", "status"),
        Index("ix_retry_attempts_scheduled", "scheduled_at"),
        Index("ix_retry_attempts_error", "error_id"),
        {"comment": "Retry attempt records for failed integration operations"},
    )

    def __repr__(self) -> str:
        return (
            f"<RetryAttempt id={self.id} type="
            f"{self.retry_type} attempt="
            f"{self.attempt_number} status={self.status}>"
        )


# =============================================================================
# AUDIT
# =============================================================================


class IntegrationAuditEvent(Base):
    """Append-only audit trail for all integration operations.

    Immutable record of connection lifecycle, synchronization, webhook processing,
    credential management, and configuration changes.
    """

    __tablename__ = "integration_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Event identification
    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="connection.created | connection.authorized | connection.updated | "
        "connection.disconnected | account.mapped | account.unmapped | "
        "sync.started | sync.completed | sync.failed | webhook.received | "
        "webhook.processed | webhook.failed | credential.rotated | "
        "credential.revoked | permission.changed | mapping.updated | "
        "error.retry | error.resolved | provider.health_changed",
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    # Actor
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    actor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="user",
        comment="user | system | scheduler | webhook | provider",
    )

    # Context
    resource_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Details
    details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Correlation
    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_integration_audit_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_audit_events_connection",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_integration_audit_events_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_integration_audit_outcome",
        ),
        CheckConstraint(
            "actor_type IN ('user','system','scheduler','webhook','provider')",
            name="ck_integration_audit_actor_type",
        ),
        Index("ix_integration_audit_events_org_time", "organization_id", "occurred_at"),
        Index("ix_integration_audit_events_connection_time", "connection_id", "occurred_at"),
        Index("ix_integration_audit_events_correlation", "correlation_id"),
        Index("ix_integration_audit_events_type", "event_type"),
        {"comment": "Append-only audit trail for integration operations"},
    )

    def __repr__(self) -> str:
        return (
            f"<IntegrationAuditEvent type={self.event_type} "
            f"outcome={self.outcome} org="
            f"{self.organization_id}>"
        )
