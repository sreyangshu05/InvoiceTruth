"""P18-003: Notification Delivery Providers, Suppressions & Digests

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import BYTEA

# revision identifiers, used by Alembic.
revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Provider type enum
    provider_type_enum = postgresql.ENUM(
        "ses",
        "resend",
        "postmark",
        "sendgrid",
        "smtp",
        name="provider_type",
        create_type=False,
    )
    provider_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Provider health status enum
    provider_health_enum = postgresql.ENUM(
        "healthy",
        "degraded",
        "unavailable",
        name="provider_health",
        create_type=False,
    )
    provider_health_enum.create(op.get_bind(), checkfirst=True)
    
    # Email suppression reason enum
    suppression_reason_enum = postgresql.ENUM(
        "hard_bounce",
        "soft_bounce",
        "complaint",
        "unsubscribe",
        "invalid_recipient",
        "manual_block",
        name="suppression_reason",
        create_type=False,
    )
    suppression_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Suppression source enum
    suppression_source_enum = postgresql.ENUM(
        "provider_webhook",
        "manual_admin",
        name="suppression_source",
        create_type=False,
    )
    suppression_source_enum.create(op.get_bind(), checkfirst=True)
    
    # Digest frequency enum
    digest_frequency_enum = postgresql.ENUM(
        "daily",
        "weekly",
        name="digest_frequency",
        create_type=False,
    )
    digest_frequency_enum.create(op.get_bind(), checkfirst=True)
    
    # =========================================================================
    # DELIVERY PROVIDER TABLES
    # =========================================================================
    
    # Delivery Provider Configurations
    op.create_table(
        "delivery_provider_configs",
        sa.Column("config_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(128), nullable=False, unique=True,
                  comment="Config name (e.g., ses-primary, resend-transactional)"),
        sa.Column("provider_type", provider_type_enum, nullable=False),
        sa.Column("config_encrypted", BYTEA, nullable=False,
                  comment="AES-256-GCM encrypted provider configuration"),
        sa.Column("config_nonce", BYTEA, nullable=False,
                  comment="GCM nonce for decryption"),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, default=False),
        sa.Column("sender_identity", sa.String(255), nullable=False,
                  comment="Verified sender email or domain"),
        sa.Column("reply_to", sa.String(255), nullable=True),
        sa.Column("rate_limit_per_second", sa.Integer(), nullable=False, default=10),
        sa.Column("rate_limit_per_day", sa.Integer(), nullable=False, default=100000),
        sa.Column("health_status", provider_health_enum, nullable=False, default="healthy"),
        sa.Column("last_health_check", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, default=0),
        sa.Column("circuit_breaker_open", sa.Boolean(), nullable=False, default=False),
        sa.Column("circuit_breaker_opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("updated_by_user_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name="fk_delivery_provider_configs_creator", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"],
            name="fk_delivery_provider_configs_updater", ondelete="SET NULL"
        ),
        sa.CheckConstraint("rate_limit_per_second > 0", name="ck_provider_rate_positive"),
        sa.CheckConstraint("rate_limit_per_day > 0", name="ck_provider_daily_rate_positive"),
        sa.Index("ix_delivery_provider_configs_type", "provider_type"),
        sa.Index("ix_delivery_provider_configs_active", "is_active"),
        sa.Index("ix_delivery_provider_configs_default", "is_default"),
        comment="Email delivery provider configurations with encrypted credentials"
    )
    
    # =========================================================================
    # EMAIL SUPPRESSION TABLES
    # =========================================================================
    
    # Email Suppressions
    op.create_table(
        "email_suppressions",
        sa.Column("suppression_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("email_lower", sa.String(254), nullable=False, unique=True,
                  comment="Lowercase email address"),
        sa.Column("reason", suppression_reason_enum, nullable=False),
        sa.Column("source", suppression_source_enum, nullable=False),
        sa.Column("provider", sa.String(64), nullable=True,
                  comment="Provider that reported the suppression"),
        sa.Column("provider_event_id", sa.String(128), nullable=True,
                  comment="Provider's event ID for traceability"),
        sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True,
                  comment="Optional expiry for temporary suppressions (soft bounces)"),
        sa.Column("created_by_user_id", PG_UUID(as_uuid=True), nullable=True,
                  comment="Admin who manually created this suppression"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name="fk_email_suppressions_creator", ondelete="SET NULL"
        ),
        sa.Index("ix_email_suppressions_reason", "reason"),
        sa.Index("ix_email_suppressions_provider", "provider"),
        sa.Index("ix_email_suppressions_expires", "expires_at"),
        comment="Email suppression list for bounce/complaint management"
    )
    
    # =========================================================================
    # DIGEST TABLES
    # =========================================================================
    
    # Notification Digests
    op.create_table(
        "notification_digests",
        sa.Column("digest_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("frequency", digest_frequency_enum, nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_send_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("notification_count", sa.Integer(), nullable=False, default=0,
                  comment="Count of notifications included in last digest"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_notification_digests_user", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("user_id", "frequency", name="uq_notification_digests_user_frequency"),
        sa.Index("ix_notification_digests_next_send", "next_send_at", "is_active"),
        comment="Digest scheduling and tracking per user"
    )
    
    # Digest Items (notifications included in a digest)
    op.create_table(
        "notification_digest_items",
        sa.Column("item_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("digest_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("notification_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("recipient_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("included_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["digest_id"], ["notification_digests.digest_id"],
            name="fk_digest_items_digest", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["notification_id"], ["notifications.notification_id"],
            name="fk_digest_items_notification", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["recipient_id"], ["notification_recipients.recipient_id"],
            name="fk_digest_items_recipient", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("digest_id", "notification_id", "recipient_id",
                            name="uq_digest_items_digest_notif_recipient"),
        sa.Index("ix_digest_items_digest", "digest_id"),
        comment="Individual notifications included in a digest"
    )


def downgrade() -> None:
    op.drop_table("notification_digest_items")
    op.drop_table("notification_digests")
    op.drop_table("email_suppressions")
    op.drop_table("delivery_provider_configs")
    
    # Drop enums
    bind = op.get_bind()
    for enum_name in [
        "digest_frequency",
        "suppression_source",
        "suppression_reason",
        "provider_health",
        "provider_type",
    ]:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
