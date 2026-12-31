"""Notification Domain Models.

P18-002 to P18-003 — Notification Domain Model & Database Schema.

Defines the complete notification and communication domain.
"""

from __future__ import annotations

import uuid
from datetime import datetime, time
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# Notification.status: created | pending | queued | processing | sent_to_provider | delivered | read
# | failed | suppressed | cancelled | expired
# Notification.priority: info | normal | important | urgent | critical
# Notification.channel: email | in_app | digest | push | sms
# NotificationRecipient.status: pending | sent | delivered | read | failed | suppressed
# NotificationDeliveryAttempt.status: accepted | delivered | bounced | rejected | complained |
# deferred | failed
# NotificationTemplate.channel: email | in_app | digest
# NotificationTemplate.status: draft | active | archived
# UserNotificationPreference.channel: email | in_app | digest
# UserNotificationPreference.frequency: immediate | digest_daily | digest_weekly | never
# OrganizationNotificationPolicy.channel: email | in_app | digest
# OrganizationNotificationPolicy.frequency: immediate | digest_daily | digest_weekly | never
# NotificationSubscription.channel: email | in_app | digest
# DeliveryProviderConfig.provider_type: ses | resend | postmark | sendgrid | smtp
# DeliveryProviderConfig.health_status: healthy | degraded | unavailable
# EmailSuppression.reason: hard_bounce | soft_bounce | complaint | unsubscribe | invalid_recipient |
# manual_block
# EmailSuppression.source: provider_webhook | manual_admin
# NotificationDigest.frequency: daily | weekly
# NotificationEventProcessed.result: created | duplicate | suppressed | error


# =============================================================================
# BUSINESS EVENTS
# =============================================================================


class BusinessEvent(Base):
    """Business events from all modules that can trigger notifications.

    This is the source of truth for notification triggers. Modules publish
    events here, and the notification routing engine processes them.
    """

    __tablename__ = "business_events"

    event_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable event identifier",
    )

    event_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="Event type (e.g., document.uploaded, payment.reconciled)",
    )

    event_version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="1",
        comment="Event schema version",
    )

    source_module: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Source module (documenthub, truthocr, paymatch, etc.)",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Correlation ID for request tracing",
    )

    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Event payload with relevant data",
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        unique=True,
        comment="Idempotency key for duplicate prevention",
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        index=True,
    )

    processed: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_business_events_org",
            ondelete="CASCADE",
        ),
        Index("ix_business_events_org_type", "organization_id", "event_type"),
        Index("ix_business_events_correlation", "correlation_id"),
        {"comment": "Business events from all modules that can trigger notifications"},
    )

    def __repr__(self) -> str:
        return (
            f"<BusinessEvent type={self.event_type} org="
            f"{self.organization_id} processed="
            f"{self.processed}>"
        )


# =============================================================================
# CORE NOTIFICATION TABLES
# =============================================================================


class Notification(Base):
    """Core notification record generated from business events."""

    __tablename__ = "notifications"

    notification_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="Denormalized event type for querying",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    priority: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="normal",
        index=True,
        comment="info | normal | important | urgent | critical",
    )

    category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Notification category (security, approval, document, payment, etc.)",
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    body: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Safe preview text for notification",
    )

    deep_link: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    deep_link_target: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment=(
            "Target type: document, investigation, "
            "approval, discrepancy, delivery, payment, "
            "evidence, integration"
        ),
    )

    deep_link_target_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        unique=True,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="created",
        index=True,
        comment=(
            "created | pending | queued | processing | "
            "sent_to_provider | delivered | read | failed "
            "| suppressed | cancelled | expired"
        ),
    )

    expires_at: Mapped[datetime | None] = mapped_column(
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
            ["event_id"],
            ["business_events.event_id"],
            name="fk_notifications_event",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_notifications_org",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "priority IN ('info','normal','important','urgent','critical')",
            name="ck_notifications_priority",
        ),
        CheckConstraint(
            (
                "status IN "
                "('created','pending','queued','processing','"
                "sent_to_provider','delivered','read','failed"
                "','suppressed','cancelled','expired')"
            ),
            name="ck_notifications_status",
        ),
        Index("ix_notifications_org_status", "organization_id", "status"),
        Index("ix_notifications_org_priority", "organization_id", "priority"),
        Index("ix_notifications_created", "created_at"),
        Index("ix_notifications_expires", "expires_at"),
        {"comment": "Core notification records generated from business events"},
    )

    def __repr__(self) -> str:
        return (
            f"<Notification id={self.notification_id} type="
            f"{self.event_type} status={self.status} "
            f"priority={self.priority}>"
        )


class NotificationRecipient(Base):
    """Per-recipient delivery tracking for notifications."""

    __tablename__ = "notification_recipients"

    recipient_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="email | in_app | digest | push | sms",
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="pending",
        index=True,
        comment="pending | sent | delivered | read | failed | suppressed",
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    suppressed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    suppression_reason: Mapped[str | None] = mapped_column(
        String(64),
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
            ["notification_id"],
            ["notifications.notification_id"],
            name="fk_notification_recipients_notification",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_notification_recipients_user",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest','push','sms')",
            name="ck_notification_recipients_channel",
        ),
        CheckConstraint(
            "status IN ('pending','sent','delivered','read','failed','suppressed')",
            name="ck_notification_recipients_status",
        ),
        UniqueConstraint(
            "notification_id",
            "user_id",
            "channel",
            name="uq_notification_recipients_notif_user_channel",
        ),
        Index("ix_notification_recipients_user_status", "user_id", "status"),
        Index("ix_notification_recipients_user_read", "user_id", "read_at"),
        {"comment": "Per-recipient delivery tracking for notifications"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationRecipient notif="
            f"{self.notification_id} user={self.user_id} "
            f"channel={self.channel} status={self.status}>"
        )


class NotificationChannel(Base):
    """Notification channel configurations."""

    __tablename__ = "notification_channels"

    channel_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    name: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        unique=True,
        comment="email | in_app | digest | push | sms",
    )

    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Channel-specific configuration (e.g., digest schedule)",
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
        CheckConstraint(
            "name IN ('email','in_app','digest','push','sms')",
            name="ck_notification_channels_name",
        ),
        {"comment": "Notification channel configurations"},
    )

    def __repr__(self) -> str:
        return f"<NotificationChannel name={self.name} active={self.is_active}>"


class NotificationDeliveryAttempt(Base):
    """Per-attempt delivery tracking with provider responses."""

    __tablename__ = "notification_delivery_attempts"

    attempt_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    recipient_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    provider_config_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    provider_name: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        index=True,
        comment="accepted | delivered | bounced | rejected | complained | deferred | failed",
    )

    provider_response: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.notification_id"],
            name="fk_delivery_attempts_notification",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["recipient_id"],
            ["notification_recipients.recipient_id"],
            name="fk_delivery_attempts_recipient",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest','push','sms')",
            name="ck_delivery_attempts_channel",
        ),
        CheckConstraint(
            (
                "status IN "
                "('accepted','delivered','bounced','rejected'"
                ",'complained','deferred','failed')"
            ),
            name="ck_delivery_attempts_status",
        ),
        Index("ix_delivery_attempts_notif_attempt", "notification_id", "attempt_number"),
        Index("ix_delivery_attempts_status_created", "status", "created_at"),
        {"comment": "Per-attempt delivery tracking with provider responses"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationDeliveryAttempt notif="
            f"{self.notification_id} attempt="
            f"{self.attempt_number} status={self.status}>"
        )


class NotificationEventProcessed(Base):
    """Idempotency tracking for event-to-notification processing."""

    __tablename__ = "notification_events_processed"

    processed_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        unique=True,
    )

    notification_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    result: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="created | duplicate | suppressed | error",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["event_id"],
            ["business_events.event_id"],
            name="fk_events_processed_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.notification_id"],
            name="fk_events_processed_notification",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "result IN ('created','duplicate','suppressed','error')",
            name="ck_events_processed_result",
        ),
        Index("ix_events_processed_event", "event_id"),
        Index("ix_events_processed_idempotency", "idempotency_key"),
        {"comment": "Idempotency tracking for event-to-notification processing"},
    )

    def __repr__(self) -> str:
        return f"<NotificationEventProcessed event={self.event_id} result={self.result}>"


# =============================================================================
# TEMPLATE TABLES
# =============================================================================


class NotificationTemplate(Base):
    """Notification templates for email, in-app, and digest channels."""

    __tablename__ = "notification_templates"

    template_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        comment="Template key (e.g., approval.requested, document.uploaded)",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="email | in_app | digest",
    )

    subject_template: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Email subject template (Jinja2)",
    )

    html_body_template: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="HTML body template (Jinja2)",
    )

    text_body_template: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Plain text body template (Jinja2)",
    )

    required_variables: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="List of required template variable names",
    )

    optional_variables: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="List of optional template variable names",
    )

    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="draft",
        comment="draft | active | archived",
    )

    current_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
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

    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_notification_templates_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_notification_templates_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest')",
            name="ck_notification_templates_channel",
        ),
        CheckConstraint(
            "status IN ('draft','active','archived')",
            name="ck_notification_templates_status",
        ),
        Index("ix_notification_templates_channel", "channel"),
        Index("ix_notification_templates_status", "status"),
        Index("ix_notification_templates_key", "key"),
        {"comment": "Notification templates for email, in-app, and digest channels"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationTemplate key={self.key} channel="
            f"{self.channel} status={self.status} v="
            f"{self.current_version}>"
        )


class NotificationTemplateVersion(Base):
    """Version history for notification templates."""

    __tablename__ = "notification_template_versions"

    version_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    template_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    subject_template: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    html_body_template: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    text_body_template: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    required_variables: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    optional_variables: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["template_id"],
            ["notification_templates.template_id"],
            name="fk_template_versions_template",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_template_versions_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "template_id",
            "version",
            name="uq_template_versions_template_version",
        ),
        Index("ix_template_versions_template_active", "template_id", "is_active"),
        {"comment": "Version history for notification templates"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationTemplateVersion template="
            f"{self.template_id} v={self.version} active="
            f"{self.is_active}>"
        )


# =============================================================================
# PREFERENCES & POLICIES TABLES
# =============================================================================


class UserNotificationPreference(Base):
    """Per-user, per-channel, per-category notification preferences."""

    __tablename__ = "user_notification_preferences"

    preference_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="email | in_app | digest",
    )

    category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    frequency: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="immediate",
        comment="immediate | digest_daily | digest_weekly | never",
    )

    quiet_hours_start: Mapped[time | None] = mapped_column(
        sa.Time(timezone=False),
        nullable=True,
    )

    quiet_hours_end: Mapped[time | None] = mapped_column(
        sa.Time(timezone=False),
        nullable=True,
    )

    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
        comment="IANA timezone identifier",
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
            ["user_id"],
            ["users.id"],
            name="fk_user_notification_prefs_user",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest')",
            name="ck_user_notification_prefs_channel",
        ),
        CheckConstraint(
            "frequency IN ('immediate','digest_daily','digest_weekly','never')",
            name="ck_user_notification_prefs_frequency",
        ),
        UniqueConstraint(
            "user_id",
            "channel",
            "category",
            name="uq_user_notification_prefs_user_channel_category",
        ),
        Index("ix_user_notification_prefs_user", "user_id"),
        {"comment": "Per-user, per-channel, per-category notification preferences"},
    )

    def __repr__(self) -> str:
        return (
            f"<UserNotificationPreference user="
            f"{self.user_id} channel={self.channel} "
            f"category={self.category} enabled="
            f"{self.enabled}>"
        )


class OrganizationNotificationPolicy(Base):
    """Organization-wide notification governance policies."""

    __tablename__ = "organization_notification_policies"

    policy_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="email | in_app | digest",
    )

    required: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="If true, users cannot disable this channel for this category",
    )

    default_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    default_frequency: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="immediate",
        comment="immediate | digest_daily | digest_weekly | never",
    )

    quiet_hours_start: Mapped[time | None] = mapped_column(
        sa.Time(timezone=False),
        nullable=True,
    )

    quiet_hours_end: Mapped[time | None] = mapped_column(
        sa.Time(timezone=False),
        nullable=True,
    )

    escalation_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    escalation_delay_minutes: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Minutes before escalating to next channel",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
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
            ["organization_id"],
            ["organizations.id"],
            name="fk_org_notification_policies_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_org_notification_policies_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_org_notification_policies_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest')",
            name="ck_org_notification_policies_channel",
        ),
        CheckConstraint(
            "default_frequency IN ('immediate','digest_daily','digest_weekly','never')",
            name="ck_org_notification_policies_frequency",
        ),
        UniqueConstraint(
            "organization_id",
            "channel",
            "category",
            name="uq_org_notification_policies_org_channel_category",
        ),
        Index("ix_org_notification_policies_org", "organization_id"),
        {"comment": "Organization-wide notification governance policies"},
    )

    def __repr__(self) -> str:
        return (
            f"<OrganizationNotificationPolicy org="
            f"{self.organization_id} channel={self.channel} "
            f"category={self.category} required="
            f"{self.required}>"
        )


class NotificationSubscription(Base):
    """User subscriptions to specific event categories (opt-in)."""

    __tablename__ = "notification_subscriptions"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    event_category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    channel: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="email | in_app | digest",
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
            ["user_id"],
            ["users.id"],
            name="fk_notification_subscriptions_user",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "channel IN ('email','in_app','digest')",
            name="ck_notification_subscriptions_channel",
        ),
        UniqueConstraint(
            "user_id",
            "event_category",
            "channel",
            name="uq_notification_subscriptions_user_category_channel",
        ),
        Index("ix_notification_subscriptions_user", "user_id"),
        {"comment": "User subscriptions to specific event categories (opt-in)"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationSubscription user={self.user_id} "
            f"category={self.event_category} channel="
            f"{self.channel} active={self.is_active}>"
        )


# =============================================================================
# DELIVERY PROVIDER TABLES
# =============================================================================


class DeliveryProviderConfig(Base):
    """Email delivery provider configurations with encrypted credentials."""

    __tablename__ = "delivery_provider_configs"

    config_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        comment="Config name (e.g., ses-primary, resend-transactional)",
    )

    provider_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="ses | resend | postmark | sendgrid | smtp",
    )

    config_encrypted: Mapped[bytes] = mapped_column(
        BYTEA,
        nullable=False,
        comment="AES-256-GCM encrypted provider configuration",
    )

    config_nonce: Mapped[bytes] = mapped_column(
        BYTEA,
        nullable=False,
        comment="GCM nonce for decryption",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    sender_identity: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Verified sender email or domain",
    )

    reply_to: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    rate_limit_per_second: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=10,
    )

    rate_limit_per_day: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=100000,
    )

    health_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="healthy",
        comment="healthy | degraded | unavailable",
    )

    last_health_check: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    consecutive_failures: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    circuit_breaker_open: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    circuit_breaker_opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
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
            ["created_by_user_id"],
            ["users.id"],
            name="fk_delivery_provider_configs_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name="fk_delivery_provider_configs_updater",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "provider_type IN ('ses','resend','postmark','sendgrid','smtp')",
            name="ck_delivery_provider_configs_type",
        ),
        CheckConstraint(
            "health_status IN ('healthy','degraded','unavailable')",
            name="ck_delivery_provider_configs_health",
        ),
        CheckConstraint("rate_limit_per_second > 0", name="ck_provider_rate_positive"),
        CheckConstraint("rate_limit_per_day > 0", name="ck_provider_daily_rate_positive"),
        Index("ix_delivery_provider_configs_type", "provider_type"),
        Index("ix_delivery_provider_configs_active", "is_active"),
        Index("ix_delivery_provider_configs_default", "is_default"),
        {"comment": "Email delivery provider configurations with encrypted credentials"},
    )

    def __repr__(self) -> str:
        return (
            f"<DeliveryProviderConfig name={self.name} type="
            f"{self.provider_type} active={self.is_active} "
            f"health={self.health_status}>"
        )


# =============================================================================
# EMAIL SUPPRESSION TABLES
# =============================================================================


class EmailSuppression(Base):
    """Email suppression list for bounce/complaint management."""

    __tablename__ = "email_suppressions"

    suppression_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    email_lower: Mapped[str] = mapped_column(
        String(254),
        nullable=False,
        unique=True,
        comment="Lowercase email address",
    )

    reason: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "hard_bounce | soft_bounce | complaint | unsubscribe | invalid_recipient | manual_block"
        ),
    )

    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="provider_webhook | manual_admin",
    )

    provider: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Provider that reported the suppression",
    )

    provider_event_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Provider's event ID for traceability",
    )

    suppressed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Optional expiry for temporary suppressions (soft bounces)",
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
        comment="Admin who manually created this suppression",
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_email_suppressions_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "reason IN "
                "('hard_bounce','soft_bounce','complaint','un"
                "subscribe','invalid_recipient','manual_block"
                "')"
            ),
            name="ck_email_suppressions_reason",
        ),
        CheckConstraint(
            "source IN ('provider_webhook','manual_admin')",
            name="ck_email_suppressions_source",
        ),
        Index("ix_email_suppressions_reason", "reason"),
        Index("ix_email_suppressions_provider", "provider"),
        Index("ix_email_suppressions_expires", "expires_at"),
        {"comment": "Email suppression list for bounce/complaint management"},
    )

    def __repr__(self) -> str:
        return (
            f"<EmailSuppression email={self.email_lower} reason={self.reason} source={self.source}>"
        )


# =============================================================================
# DIGEST TABLES
# =============================================================================


class NotificationDigest(Base):
    """Digest scheduling and tracking per user."""

    __tablename__ = "notification_digests"

    digest_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    frequency: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="daily | weekly",
    )

    last_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    next_send_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    notification_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        comment="Count of notifications included in last digest",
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
            ["user_id"],
            ["users.id"],
            name="fk_notification_digests_user",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "frequency IN ('daily','weekly')",
            name="ck_notification_digests_frequency",
        ),
        UniqueConstraint(
            "user_id",
            "frequency",
            name="uq_notification_digests_user_frequency",
        ),
        Index("ix_notification_digests_next_send", "next_send_at", "is_active"),
        {"comment": "Digest scheduling and tracking per user"},
    )

    def __repr__(self) -> str:
        return (
            f"<NotificationDigest user={self.user_id} freq="
            f"{self.frequency} next={self.next_send_at} "
            f"active={self.is_active}>"
        )


class NotificationDigestItem(Base):
    """Individual notifications included in a digest."""

    __tablename__ = "notification_digest_items"

    item_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    digest_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    recipient_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    included_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["digest_id"],
            ["notification_digests.digest_id"],
            name="fk_digest_items_digest",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["notification_id"],
            ["notifications.notification_id"],
            name="fk_digest_items_notification",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["recipient_id"],
            ["notification_recipients.recipient_id"],
            name="fk_digest_items_recipient",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "digest_id",
            "notification_id",
            "recipient_id",
            name="uq_digest_items_digest_notif_recipient",
        ),
        Index("ix_digest_items_digest", "digest_id"),
        {"comment": "Individual notifications included in a digest"},
    )

    def __repr__(self) -> str:
        return f"<NotificationDigestItem digest={self.digest_id} notif={self.notification_id}>"
