"""IntegrationHub tables.

P16-003 — Integration Database Schema & Migration Implementation.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-17
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import JSONB

# revision identifiers, used by Alembic.
revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # PROVIDER REGISTRY & DISCOVERY
    # =========================================================================

    op.create_table(
        "integration_providers",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("website_url", sa.String(512), nullable=True),
        sa.Column("documentation_url", sa.String(512), nullable=True),
        sa.Column("logo_url", sa.String(512), nullable=True),
        sa.Column("auth_method", sa.String(32), nullable=False),
        sa.Column("oauth2_config", JSONB, nullable=True),
        sa.Column("api_key_config", JSONB, nullable=True),
        sa.Column("supported_countries", JSONB, nullable=False, server_default="[]"),
        sa.Column("supported_currencies", JSONB, nullable=False, server_default="[]"),
        sa.Column("supported_resources", JSONB, nullable=False, server_default="[]"),
        sa.Column("webhook_support", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("webhook_events", JSONB, nullable=True),
        sa.Column("historical_data_access", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("max_historical_days", sa.Integer(), nullable=True),
        sa.Column("rate_limit_requests_per_minute", sa.Integer(), nullable=True),
        sa.Column("rate_limit_requests_per_day", sa.Integer(), nullable=True),
        sa.Column("sandbox_available", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("known_restrictions", sa.Text(), nullable=True),
        sa.Column("compliance_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("version", sa.String(16), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint(
            "category IN ('banking','accounting','payment_gateway','erp','business_app')",
            name="ck_integration_providers_category",
        ),
        sa.CheckConstraint(
            "auth_method IN ('oauth2','api_key','basic','certificate','custom')",
            name="ck_integration_providers_auth_method",
        ),
        sa.CheckConstraint(
            "status IN ('active','deprecated','disabled')",
            name="ck_integration_providers_status",
        ),
        sa.Index("ix_integration_providers_category", "category"),
        sa.Index("ix_integration_providers_status", "status"),
        comment="Registry of available integration providers",
    )

    op.create_table(
        "integration_definitions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("provider_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("connection_type", sa.String(32), nullable=False),
        sa.Column("sync_direction", sa.String(20), nullable=False, server_default="pull"),
        sa.Column("default_sync_interval_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("supported_sync_strategies", JSONB, nullable=False, server_default="[]"),
        sa.Column("required_scopes", JSONB, nullable=True),
        sa.Column("optional_scopes", JSONB, nullable=True),
        sa.Column("resource_mappings", JSONB, nullable=True),
        sa.Column("default_field_mappings", JSONB, nullable=True),
        sa.Column("status_mappings", JSONB, nullable=True),
        sa.Column("webhook_config", JSONB, nullable=True),
        sa.Column("supports_incremental_sync", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("supports_full_sync", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("supports_real_time", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("version", sa.String(16), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["integration_providers.id"],
            name="fk_integration_definitions_provider",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "connection_type IN ('oauth2','api_key','webhook_only','hybrid')",
            name="ck_integration_definitions_connection_type",
        ),
        sa.CheckConstraint(
            "sync_direction IN ('pull','push','bidirectional')",
            name="ck_integration_definitions_sync_direction",
        ),
        sa.UniqueConstraint("provider_id", "code", name="uq_integration_definitions_provider_code"),
        sa.Index("ix_integration_definitions_provider", "provider_id"),
        sa.Index("ix_integration_definitions_active", "is_active"),
        comment="Integration configuration templates per provider",
    )

    # =========================================================================
    # CONNECTION MANAGEMENT
    # =========================================================================

    op.create_table(
        "integration_connections",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("definition_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="not_connected"),
        sa.Column("status_reason", sa.Text(), nullable=True),
        sa.Column("status_updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("sync_strategy", sa.String(20), nullable=False, server_default="incremental"),
        sa.Column("sync_interval_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("sync_enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(20), nullable=True),
        sa.Column("last_sync_record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("active_scopes", JSONB, nullable=True),
        sa.Column("provider_metadata", JSONB, nullable=True),
        sa.Column("selected_accounts", JSONB, nullable=True),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_class", sa.String(32), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("disconnected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false", index=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_integration_connections_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["definition_id"],
            ["integration_definitions.id"],
            name="fk_integration_connections_definition",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_integration_connections_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_integration_connections_updater",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('not_connected','authorization_pending','connected','synchronizing',"
            "'temporarily_unavailable','auth_expired','permission_revoked','error','disconnected')",
            name="ck_integration_connections_status",
        ),
        sa.CheckConstraint(
            "sync_strategy IN ('incremental','full','event_driven','hybrid')",
            name="ck_integration_connections_sync_strategy",
        ),
        sa.UniqueConstraint("organization_id", "definition_id", "name", name="uq_integration_connections_org_def_name"),
        sa.Index("ix_integration_connections_org", "organization_id"),
        sa.Index("ix_integration_connections_status", "status"),
        sa.Index("ix_integration_connections_next_sync", "next_sync_at"),
        comment="Tenant-scoped connections to external providers",
    )

    op.create_table(
        "integration_credential_references",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("credential_type", sa.String(32), nullable=False),
        sa.Column("encryption_status", sa.String(20), nullable=False, server_default="encrypted"),
        sa.Column("encryption_key_id", sa.String(128), nullable=True),
        sa.Column("encrypted_credentials", sa.Text(), nullable=True),
        sa.Column("secrets_manager_ref", sa.String(512), nullable=True),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refresh_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rotation_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_rotation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_credentials_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_integration_credentials_revoker",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "credential_type IN ('oauth2_tokens','api_key','basic_auth','certificate')",
            name="ck_integration_credentials_type",
        ),
        sa.CheckConstraint(
            "encryption_status IN ('encrypted','plaintext')",
            name="ck_integration_credentials_encryption",
        ),
        sa.Index("ix_integration_credentials_connection", "connection_id"),
        sa.Index("ix_integration_credentials_next_rotation", "next_rotation_at"),
        comment="Encrypted credential references for integration connections",
    )

    # =========================================================================
    # OAUTH2 AUTHORIZATION
    # =========================================================================

    op.create_table(
        "oauth_grants",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("grant_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("scopes", JSONB, nullable=False, server_default="[]"),
        sa.Column("access_token_ref", sa.String(512), nullable=True),
        sa.Column("refresh_token_ref", sa.String(512), nullable=True),
        sa.Column("id_token_ref", sa.String(512), nullable=True),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("refresh_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("authorized_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("provider_user_id", sa.String(256), nullable=True),
        sa.Column("provider_organization_id", sa.String(256), nullable=True),
        sa.Column("pkce_code_verifier", sa.String(128), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_oauth_grants_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["authorized_by_user_id"],
            ["users.id"],
            name="fk_oauth_grants_authorizer",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_user_id"],
            ["users.id"],
            name="fk_oauth_grants_revoker",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "grant_type IN ('authorization_code','client_credentials','refresh_token','device_code')",
            name="ck_oauth_grants_grant_type",
        ),
        sa.CheckConstraint(
            "status IN ('active','expired','revoked','failed')",
            name="ck_oauth_grants_status",
        ),
        sa.Index("ix_oauth_grants_connection", "connection_id"),
        sa.Index("ix_oauth_grants_status", "status"),
        sa.Index("ix_oauth_grants_access_expires", "access_token_expires_at"),
        comment="OAuth2 authorization grants for integration connections",
    )

    # =========================================================================
    # EXTERNAL RESOURCES & IDENTIFIERS
    # =========================================================================

    op.create_table(
        "integration_capabilities",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("capability_code", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_granted", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("granted_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("required_scopes", JSONB, nullable=True),
        sa.Column("rate_limit_per_minute", sa.Integer(), nullable=True),
        sa.Column("rate_limit_per_day", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_capabilities_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["granted_by_user_id"],
            ["users.id"],
            name="fk_integration_capabilities_granter",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("connection_id", "capability_code", name="uq_integration_capabilities_connection_code"),
        sa.Index("ix_integration_capabilities_connection", "connection_id"),
        sa.Index("ix_integration_capabilities_granted", "is_granted"),
        comment="Granular capability flags for integration connections",
    )

    op.create_table(
        "external_resources",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("external_id", sa.String(256), nullable=False),
        sa.Column("external_parent_id", sa.String(256), nullable=True),
        sa.Column("display_name", sa.String(512), nullable=True),
        sa.Column("resource_metadata", JSONB, nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_hash", sa.String(64), nullable=True),
        sa.Column("mapped_entity_type", sa.String(64), nullable=True),
        sa.Column("mapped_entity_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("mapping_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mapping_confirmed_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("selected_for_sync", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_external_resources_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["mapping_confirmed_by_user_id"],
            ["users.id"],
            name="fk_external_resources_mapper",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "resource_type IN ('bank_account','accounting_organization','payment_gateway_account',"
            "'erp_organization','workspace','supplier','customer','invoice','bill','transaction',"
            "'settlement','refund','account_balance','chart_of_accounts')",
            name="ck_external_resources_type",
        ),
        sa.UniqueConstraint("connection_id", "resource_type", "external_id", name="uq_external_resources_connection_type_id"),
        sa.Index("ix_external_resources_connection", "connection_id"),
        sa.Index("ix_external_resources_type", "resource_type"),
        sa.Index("ix_external_resources_mapped", "mapped_entity_type", "mapped_entity_id"),
        sa.Index("ix_external_resources_sync", "last_synced_at"),
        comment="External resources discovered from integration providers",
    )

    op.create_table(
        "external_identifiers",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("provider_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("external_id", sa.String(256), nullable=False),
        sa.Column("external_id_type", sa.String(64), nullable=True),
        sa.Column("match_confidence", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("verification_status", sa.String(20), nullable=False, server_default="unverified"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default="sync"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_external_identifiers_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["integration_providers.id"],
            name="fk_external_identifiers_provider",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_external_identifiers_connection",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_external_identifiers_verifier",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "verification_status IN ('unverified','verified','rejected','conflict')",
            name="ck_external_identifiers_verification",
        ),
        sa.UniqueConstraint("provider_id", "entity_type", "entity_id", "external_id", name="uq_external_identifiers_provider_entity_external"),
        sa.Index("ix_external_identifiers_org_entity", "organization_id", "entity_type", "entity_id"),
        sa.Index("ix_external_identifiers_external", "provider_id", "external_id"),
        sa.Index("ix_external_identifiers_verification", "verification_status"),
        comment="External identifier mappings for cross-system entity resolution",
    )

    # =========================================================================
    # DATA MAPPING
    # =========================================================================

    op.create_table(
        "data_mappings",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("mapping_type", sa.String(20), nullable=False),
        sa.Column("source_resource_type", sa.String(64), nullable=False),
        sa.Column("source_field_path", sa.String(512), nullable=False),
        sa.Column("target_entity_type", sa.String(64), nullable=False),
        sa.Column("target_field_path", sa.String(512), nullable=False),
        sa.Column("transform_type", sa.String(32), nullable=True),
        sa.Column("transform_config", JSONB, nullable=True),
        sa.Column("direction", sa.String(20), nullable=False, server_default="pull"),
        sa.Column("is_required", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("default_value", sa.Text(), nullable=True),
        sa.Column("validation_rules", JSONB, nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_data_mappings_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_data_mappings_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_data_mappings_updater",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "mapping_type IN ('field','entity','status','category','custom')",
            name="ck_data_mappings_type",
        ),
        sa.CheckConstraint(
            "direction IN ('pull','push','bidirectional')",
            name="ck_data_mappings_direction",
        ),
        sa.Index("ix_data_mappings_connection", "connection_id"),
        sa.Index("ix_data_mappings_source", "source_resource_type", "source_field_path"),
        sa.Index("ix_data_mappings_target", "target_entity_type", "target_field_path"),
        comment="Field and entity mapping configuration for integration connections",
    )

    # =========================================================================
    # SYNCHRONIZATION
    # =========================================================================

    op.create_table(
        "sync_jobs",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("job_type", sa.String(20), nullable=False),
        sa.Column("resource_types", JSONB, nullable=False, server_default="[]"),
        sa.Column("cron_expression", sa.String(128), nullable=True),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("filters", JSONB, nullable=True),
        sa.Column("max_concurrent_executions", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("timeout_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("retry_on_failure", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("retry_backoff_minutes", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("status", sa.String(20), nullable=False, server_default="scheduled"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("last_executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_execution_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_jobs_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_sync_jobs_creator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_sync_jobs_updater",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "job_type IN ('initial','incremental','full','catch_up','event_driven','manual')",
            name="ck_sync_jobs_type",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled','running','completed','failed','cancelled','paused')",
            name="ck_sync_jobs_status",
        ),
        sa.Index("ix_sync_jobs_connection", "connection_id"),
        sa.Index("ix_sync_jobs_status", "status"),
        sa.Index("ix_sync_jobs_next_execution", "next_execution_at"),
        sa.Index("ix_sync_jobs_cron", "cron_expression"),
        comment="Synchronization job definitions for integration connections",
    )

    op.create_table(
        "sync_checkpoints",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("job_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("checkpoint_type", sa.String(32), nullable=False),
        sa.Column("checkpoint_value", sa.Text(), nullable=False),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_record_external_id", sa.String(256), nullable=True),
        sa.Column("last_record_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_complete", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_checkpoints_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["sync_jobs.id"],
            name="fk_sync_checkpoints_job",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "checkpoint_type IN ('cursor','timestamp','page_token','custom')",
            name="ck_sync_checkpoints_type",
        ),
        sa.UniqueConstraint("connection_id", "resource_type", "checkpoint_type", name="uq_sync_checkpoints_connection_resource_type"),
        sa.Index("ix_sync_checkpoints_connection", "connection_id"),
        sa.Index("ix_sync_checkpoints_job", "job_id"),
        comment="Synchronization checkpoints for resumable sync operations",
    )

    op.create_table(
        "sync_executions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("job_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("execution_type", sa.String(20), nullable=False),
        sa.Column("triggered_by", sa.String(128), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("progress_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_resource_type", sa.String(64), nullable=True),
        sa.Column("total_records_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_created", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicates_detected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conflicts_detected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error_class", sa.String(32), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("checkpoint_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["sync_jobs.id"],
            name="fk_sync_executions_job",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_sync_executions_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["checkpoint_id"],
            ["sync_checkpoints.id"],
            name="fk_sync_executions_checkpoint",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "execution_type IN ('scheduled','manual','retry','event_driven')",
            name="ck_sync_executions_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending','running','completed','failed','partial','cancelled')",
            name="ck_sync_executions_status",
        ),
        sa.UniqueConstraint("job_id", "idempotency_key", name="uq_sync_executions_job_idempotency"),
        sa.Index("ix_sync_executions_job", "job_id"),
        sa.Index("ix_sync_executions_connection", "connection_id"),
        sa.Index("ix_sync_executions_status", "status"),
        sa.Index("ix_sync_executions_created", "created_at"),
        comment="Synchronization execution records for audit and debugging",
    )

    # =========================================================================
    # WEBHOOKS
    # =========================================================================

    op.create_table(
        "webhook_subscriptions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("provider_webhook_id", sa.String(256), nullable=True),
        sa.Column("provider_webhook_secret_ref", sa.String(512), nullable=True),
        sa.Column("callback_url", sa.String(512), nullable=False),
        sa.Column("subscribed_events", JSONB, nullable=False, server_default="[]"),
        sa.Column("verification_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification_error", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_delivery_status", sa.String(20), nullable=True),
        sa.Column("retry_policy", JSONB, nullable=True),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_webhook_subscriptions_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_webhook_subscriptions_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "verification_status IN ('pending','verified','failed')",
            name="ck_webhook_subscriptions_verification",
        ),
        sa.CheckConstraint(
            "status IN ('active','paused','failed','revoked')",
            name="ck_webhook_subscriptions_status",
        ),
        sa.Index("ix_webhook_subscriptions_connection", "connection_id"),
        sa.Index("ix_webhook_subscriptions_status", "status"),
        sa.Index("ix_webhook_subscriptions_provider_id", "provider_webhook_id"),
        comment="Webhook subscriptions for integration connections",
    )

    op.create_table(
        "webhook_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("provider_event_id", sa.String(256), nullable=False),
        sa.Column("provider_event_type", sa.String(128), nullable=False),
        sa.Column("normalized_event_type", sa.String(128), nullable=True),
        sa.Column("raw_payload", JSONB, nullable=False),
        sa.Column("raw_headers", JSONB, nullable=True),
        sa.Column("signature_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("signature_verification_error", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="received"),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("processing_duration_ms", sa.Integer(), nullable=True),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("delivery_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_delivery_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_delivery_error", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["subscription_id"],
            ["webhook_subscriptions.id"],
            name="fk_webhook_events_subscription",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_webhook_events_connection",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "status IN ('received','validated','processing','completed','failed','duplicate','dead_letter')",
            name="ck_webhook_events_status",
        ),
        sa.CheckConstraint(
            "delivery_status IN ('pending','delivered','failed','retrying','expired')",
            name="ck_webhook_events_delivery_status",
        ),
        sa.UniqueConstraint("subscription_id", "idempotency_key", name="uq_webhook_events_subscription_idempotency"),
        sa.Index("ix_webhook_events_subscription", "subscription_id"),
        sa.Index("ix_webhook_events_connection", "connection_id"),
        sa.Index("ix_webhook_events_status", "status"),
        sa.Index("ix_webhook_events_delivery", "delivery_status", "next_retry_at"),
        sa.Index("ix_webhook_events_received", "received_at"),
        sa.Index("ix_webhook_events_provider_event", "provider_event_id"),
        comment="Incoming webhook events from external providers",
    )

    # =========================================================================
    # ERROR HANDLING & RETRY
    # =========================================================================

    op.create_table(
        "integration_errors",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("error_class", sa.String(32), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.Column("severity", sa.String(16), nullable=False, server_default="error"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_external_id", sa.String(256), nullable=True),
        sa.Column("operation", sa.String(64), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("last_occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("occurrence_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_errors_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_integration_errors_resolver",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "error_class IN ('authentication','authorization','rate_limit','network',"
            "'provider_unavailable','invalid_response','schema_change','webhook_verification',"
            "'data_mapping','conflict','permission','configuration','unknown')",
            name="ck_integration_errors_class",
        ),
        sa.CheckConstraint(
            "severity IN ('warning','error','critical')",
            name="ck_integration_errors_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open','investigating','resolved','ignored','permanent')",
            name="ck_integration_errors_status",
        ),
        sa.Index("ix_integration_errors_connection", "connection_id"),
        sa.Index("ix_integration_errors_class", "error_class"),
        sa.Index("ix_integration_errors_status", "status"),
        sa.Index("ix_integration_errors_next_retry", "next_retry_at"),
        sa.Index("ix_integration_errors_occurred", "first_occurred_at"),
        comment="Integration error tracking for debugging and recovery",
    )

    op.create_table(
        "retry_attempts",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("error_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("execution_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("webhook_event_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("retry_type", sa.String(20), nullable=False),
        sa.Column("backoff_strategy", sa.String(20), nullable=False, server_default="exponential"),
        sa.Column("base_delay_seconds", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("max_delay_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(20), nullable=False, server_default="scheduled"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("result", JSONB, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_retry_attempts_connection",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["error_id"],
            ["integration_errors.id"],
            name="fk_retry_attempts_error",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["execution_id"],
            ["sync_executions.id"],
            name="fk_retry_attempts_execution",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["webhook_event_id"],
            ["webhook_events.id"],
            name="fk_retry_attempts_webhook",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "retry_type IN ('sync_execution','webhook_delivery','api_call','auth_refresh')",
            name="ck_retry_attempts_type",
        ),
        sa.CheckConstraint(
            "backoff_strategy IN ('exponential','linear','fixed','custom')",
            name="ck_retry_attempts_backoff",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled','running','succeeded','failed','exhausted')",
            name="ck_retry_attempts_status",
        ),
        sa.Index("ix_retry_attempts_connection", "connection_id"),
        sa.Index("ix_retry_attempts_status", "status"),
        sa.Index("ix_retry_attempts_scheduled", "scheduled_at"),
        sa.Index("ix_retry_attempts_error", "error_id"),
        comment="Retry attempt records for failed integration operations",
    )

    # =========================================================================
    # AUDIT
    # =========================================================================

    op.create_table(
        "integration_audit_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("connection_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("actor_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("actor_type", sa.String(20), nullable=False, server_default="user"),
        sa.Column("resource_type", sa.String(64), nullable=True),
        sa.Column("resource_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("correlation_id", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_integration_audit_events_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["integration_connections.id"],
            name="fk_integration_audit_events_connection",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_integration_audit_events_actor",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_integration_audit_outcome",
        ),
        sa.CheckConstraint(
            "actor_type IN ('user','system','scheduler','webhook','provider')",
            name="ck_integration_audit_actor_type",
        ),
        sa.Index("ix_integration_audit_events_org_time", "organization_id", "occurred_at"),
        sa.Index("ix_integration_audit_events_connection_time", "connection_id", "occurred_at"),
        sa.Index("ix_integration_audit_events_correlation", "correlation_id"),
        sa.Index("ix_integration_audit_events_type", "event_type"),
        comment="Append-only audit trail for integration operations",
    )


def downgrade() -> None:
    op.drop_table("integration_audit_events")
    op.drop_table("retry_attempts")
    op.drop_table("integration_errors")
    op.drop_table("webhook_events")
    op.drop_table("webhook_subscriptions")
    op.drop_table("sync_executions")
    op.drop_table("sync_checkpoints")
    op.drop_table("sync_jobs")
    op.drop_table("data_mappings")
    op.drop_table("external_identifiers")
    op.drop_table("external_resources")
    op.drop_table("integration_capabilities")
    op.drop_table("oauth_grants")
    op.drop_table("integration_credential_references")
    op.drop_table("integration_connections")
    op.drop_table("integration_definitions")
    op.drop_table("integration_providers")