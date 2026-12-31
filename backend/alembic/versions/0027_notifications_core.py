"""P18-003: Notification Core Schema

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-17

"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import BYTEA
from sqlalchemy.orm import Mapped, mapped_column

# revision identifiers, used by Alembic.
revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Notification status enum
    notification_status_enum = postgresql.ENUM(
        "created",
        "pending",
        "queued",
        "processing",
        "sent_to_provider",
        "delivered",
        "read",
        "failed",
        "suppressed",
        "cancelled",
        "expired",
        name="notification_status",
        create_type=False,
    )
    notification_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Notification priority enum
    notification_priority_enum = postgresql.ENUM(
        "info",
        "normal",
        "important",
        "urgent",
        "critical",
        name="notification_priority",
        create_type=False,
    )
    notification_priority_enum.create(op.get_bind(), checkfirst=True)
    
    # Notification channel enum
    notification_channel_enum = postgresql.ENUM(
        "email",
        "in_app",
        "digest",
        "push",
        "sms",
        name="notification_channel",
        create_type=False,
    )
    notification_channel_enum.create(op.get_bind(), checkfirst=True)
    
    # Recipient status enum
    recipient_status_enum = postgresql.ENUM(
        "pending",
        "sent",
        "delivered",
        "read",
        "failed",
        "suppressed",
        name="recipient_status",
        create_type=False,
    )
    recipient_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Delivery attempt status enum
    delivery_status_enum = postgresql.ENUM(
        "accepted",
        "delivered",
        "bounced",
        "rejected",
        "complained",
        "deferred",
        "failed",
        name="delivery_status",
        create_type=False,
    )
    delivery_status_enum.create(op.get_bind(), checkfirst=True)
    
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
    
    # Delivery frequency enum (for preferences)
    delivery_frequency_enum = postgresql.ENUM(
        "immediate",
        "digest_daily",
        "digest_weekly",
        "never",
        name="delivery_frequency",
        create_type=False,
    )
    delivery_frequency_enum.create(op.get_bind(), checkfirst=True)
    
    # Event processed result enum
    event_processed_result_enum = postgresql.ENUM(
        "created",
        "duplicate",
        "suppressed",
        "error",
        name="event_processed_result",
        create_type=False,
    )
    event_processed_result_enum.create(op.get_bind(), checkfirst=True)
    
    # =========================================================================
    # CORE NOTIFICATION TABLES
    # =========================================================================
    
    # Business Events - Source of truth for notification triggers
    op.create_table(
        "business_events",
        sa.Column("event_id", PG_UUID(as_uuid=True), primary_key=True, 
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("event_type", sa.String(128), nullable=False, index=True),
        sa.Column("event_version", sa.String(16), nullable=False, default="1"),
        sa.Column("source_module", sa.String(64), nullable=False, index=True),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("correlation_id", sa.String(64), nullable=False, index=True),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("idempotency_key", sa.String(256), nullable=False, unique=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, 
                  server_default=sa.text("now()"), index=True),
        sa.Column("processed", sa.Boolean(), nullable=False, default=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, 
                  server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name="fk_business_events_org", ondelete="CASCADE"
        ),
        sa.Index("ix_business_events_org_type", "organization_id", "event_type"),
        sa.Index("ix_business_events_correlation", "correlation_id"),
        comment="Business events from all modules that can trigger notifications"
    )
    
    # Notifications - Core notification record
    op.create_table(
        "notifications",
        sa.Column("notification_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("event_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("event_type", sa.String(128), nullable=False, index=True),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("priority", notification_priority_enum, nullable=False, 
                  default="normal", index=True),
        sa.Column("category", sa.String(64), nullable=False, index=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("deep_link", sa.String(512), nullable=True),
        sa.Column("deep_link_target", sa.String(64), nullable=True),
        sa.Column("deep_link_target_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(256), nullable=False, unique=True),
        sa.Column("status", notification_status_enum, nullable=False, 
                  default="created", index=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["event_id"], ["business_events.event_id"],
            name="fk_notifications_event", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"],
            name="fk_notifications_org", ondelete="CASCADE"
        ),
        sa.Index("ix_notifications_org_status", "organization_id", "status"),
        sa.Index("ix_notifications_org_priority", "organization_id", "priority"),
        sa.Index("ix_notifications_created", "created_at"),
        sa.Index("ix_notifications_expires", "expires_at"),
        comment="Core notification records generated from business events"
    )
    
    # Notification Recipients - Per-user delivery targets
    op.create_table(
        "notification_recipients",
        sa.Column("recipient_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("notification_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("user_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("channel", notification_channel_enum, nullable=False),
        sa.Column("status", recipient_status_enum, nullable=False,
                  default="pending", index=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("suppressed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppression_reason", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["notification_id"], ["notifications.notification_id"],
            name="fk_notification_recipients_notification", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            name="fk_notification_recipients_user", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("notification_id", "user_id", "channel",
                            name="uq_notification_recipients_notif_user_channel"),
        sa.Index("ix_notification_recipients_user_status", "user_id", "status"),
        sa.Index("ix_notification_recipients_user_read", "user_id", "read_at"),
        comment="Per-recipient delivery tracking for notifications"
    )
    
    # Notification Channels - Channel configuration
    op.create_table(
        "notification_channels",
        sa.Column("channel_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", notification_channel_enum, nullable=False, unique=True),
        sa.Column("provider_config_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("config", JSONB, nullable=True,
                  comment="Channel-specific configuration (e.g., digest schedule)"),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()"), onupdate=sa.text("now()")),
        comment="Notification channel configurations"
    )
    
    # Delivery Attempts - Per-attempt tracking
    op.create_table(
        "notification_delivery_attempts",
        sa.Column("attempt_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("notification_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("recipient_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("channel", notification_channel_enum, nullable=False),
        sa.Column("provider_config_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("provider_name", sa.String(64), nullable=True),
        sa.Column("attempt_number", sa.Integer(), nullable=False, default=1),
        sa.Column("status", delivery_status_enum, nullable=False, index=True),
        sa.Column("provider_response", JSONB, nullable=True),
        sa.Column("error_class", sa.String(64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(
            ["notification_id"], ["notifications.notification_id"],
            name="fk_delivery_attempts_notification", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["recipient_id"], ["notification_recipients.recipient_id"],
            name="fk_delivery_attempts_recipient", ondelete="CASCADE"
        ),
        sa.Index("ix_delivery_attempts_notif_attempt", "notification_id", "attempt_number"),
        sa.Index("ix_delivery_attempts_status_created", "status", "created_at"),
        comment="Per-attempt delivery tracking with provider responses"
    )
    
    # Event Processed - Idempotency tracking
    op.create_table(
        "notification_events_processed",
        sa.Column("processed_id", PG_UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("event_id", PG_UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("idempotency_key", sa.String(256), nullable=False, unique=True),
        sa.Column("notification_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("result", event_processed_result_enum, nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["event_id"], ["business_events.event_id"],
            name="fk_events_processed_event", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["notification_id"], ["notifications.notification_id"],
            name="fk_events_processed_notification", ondelete="SET NULL"
        ),
        sa.Index("ix_events_processed_event", "event_id"),
        sa.Index("ix_events_processed_idempotency", "idempotency_key"),
        comment="Idempotency tracking for event-to-notification processing"
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("notification_events_processed")
    op.drop_table("notification_delivery_attempts")
    op.drop_table("notification_channels")
    op.drop_table("notification_recipients")
    op.drop_table("notifications")
    op.drop_table("business_events")
    
    # Drop enums
    enum_names = [
        "event_processed_result",
        "provider_health",
        "provider_type",
        "delivery_frequency",
        "suppression_source",
        "suppression_reason",
        "delivery_status",
        "recipient_status",
        "notification_channel",
        "notification_priority",
        "notification_status",
        "digest_frequency",
    ]
    bind = op.get_bind()
    for enum_name in enum_names:
        postgresql.ENUM(name=enum_name).drop(bind, checkfirst=True)

