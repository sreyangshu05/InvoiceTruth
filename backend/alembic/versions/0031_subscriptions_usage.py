"""P19-004: Subscriptions, Usage Metering, Entitlements

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

# revision identifiers, used by Alembic.
revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Usage event billable enum
    usage_billable_enum = postgresql.ENUM(
        "true",
        "false",
        name="usage_billable",
        create_type=False,
    )
    usage_billable_enum.create(op.get_bind(), checkfirst=True)
    
    # Entitlement status enum
    entitlement_status_enum = postgresql.ENUM(
        "allowed",
        "denied",
        "soft_limit_exceeded",
        "hard_limit_exceeded",
        name="entitlement_status",
        create_type=False,
    )
    entitlement_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Subscription history action enum
    subscription_history_action_enum = postgresql.ENUM(
        "created",
        "activated",
        "trial_started",
        "trial_ended",
        "upgraded",
        "downgraded",
        "renewed",
        "payment_failed",
        "past_due",
        "paused",
        "resumed",
        "cancelled",
        "reactivated",
        "suspended",
        "expired",
        "seat_changed",
        "price_changed",
        name="subscription_history_action",
        create_type=False,
    )
    subscription_history_action_enum.create(op.get_bind(), checkfirst=True)
    
    # Entitlement check result enum
    entitlement_check_result_enum = postgresql.ENUM(
        "allowed",
        "denied",
        "soft_limit",
        name="entitlement_check_result",
        create_type=False,
    )
    entitlement_check_result_enum.create(op.get_bind(), checkfirst=True)
    
    # Usage aggregate period enum
    usage_aggregate_period_enum = postgresql.ENUM(
        "hour",
        "day",
        "month",
        "billing_period",
        name="usage_aggregate_period",
        create_type=False,
    )
    usage_aggregate_period_enum.create(op.get_bind(), checkfirst=True)
    
    # Usage metric name enum (for common metrics)
    usage_metric_name_enum = postgresql.ENUM(
        "documents",
        "ocr_pages",
        "api_calls",
        "storage_gb",
        "seats",
        "integrations",
        "reconciliations",
        "workflows",
        "exports",
        "webhooks",
        name="usage_metric_name",
        create_type=False,
    )
    usage_metric_name_enum.create(op.get_bind(), checkfirst=True)
    
    # =========================================================================
    # USAGE METERING TABLES
    # =========================================================================
    
    # Usage Events (raw events from source modules)
    op.create_table(
        "usage_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("quantity", sa.Numeric(19, 4), nullable=False, default=1),
        sa.Column("unit", sa.String(50), nullable=False),
        sa.Column("idempotency_key", sa.String(256), nullable=False),
        sa.Column("source_module", sa.String(100), nullable=False),
        sa.Column("correlation_id", sa.String(128), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("billable", sa.Boolean(), nullable=False, default=True),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_usage_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_usage_events_subscription", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_usage_events_price", ondelete="SET NULL"),
        sa.UniqueConstraint("idempotency_key", name="uq_usage_events_idempotency"),
        sa.Index("ix_usage_events_org_timestamp", "organization_id", "timestamp"),
        sa.Index("ix_usage_events_subscription", "subscription_id"),
        sa.Index("ix_usage_events_metric", "metric_name"),
        sa.Index("ix_usage_events_billable", "billable"),
        comment="Raw usage events from source modules",
    )
    
    # Usage Aggregates (pre-computed aggregates for billing periods)
    op.create_table(
        "usage_aggregates",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("aggregation_period", sa.String(20), nullable=False, default="billing_period"),
        sa.Column("total_quantity", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("billable_quantity", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("included_units_used", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("overage_units", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("unit_price", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("overage_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("included_units", sa.Integer(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("base_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("overage_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("total_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("aggregation_version", sa.Integer(), nullable=False, default=1),
        sa.Column("last_event_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_finalized", sa.Boolean(), nullable=False, default=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_usage_aggregates_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_usage_aggregates_subscription", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_usage_aggregates_price", ondelete="SET NULL"),
        sa.UniqueConstraint("organization_id", "subscription_id", "metric_name", "period_start", "period_end", name="uq_usage_aggregate"),
        sa.Index("ix_usage_aggregates_org_period", "organization_id", "period_start", "period_end"),
        sa.Index("ix_usage_aggregates_subscription", "subscription_id"),
        sa.Index("ix_usage_aggregates_finalized", "is_finalized"),
        comment="Pre-computed usage aggregates for billing periods",
    )
    
    # =========================================================================
    # ENTITLEMENT TABLES
    # =========================================================================
    
    # Entitlements (real-time feature/limit enforcement)
    op.create_table(
        "entitlements",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("feature_key", sa.String(100), nullable=False),
        sa.Column("limit_value", sa.Integer(), nullable=True),  # None = unlimited
        sa.Column("current_usage", sa.Integer(), nullable=False, default=0),
        sa.Column("status", entitlement_status_enum, nullable=False, default="allowed"),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_entitlements_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_entitlements_subscription", ondelete="SET NULL"),
        sa.UniqueConstraint("organization_id", "feature_key", name="uq_entitlement_org_feature"),
        sa.Index("ix_entitlements_org_status", "organization_id", "status"),
        sa.Index("ix_entitlements_subscription", "subscription_id"),
        comment="Real-time feature/limit entitlements for organizations",
    )
    
    # Entitlement Checks (Audit)
    op.create_table(
        "entitlement_checks",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("feature_key", sa.String(100), nullable=False),
        sa.Column("requested_quantity", sa.Integer(), nullable=False, default=1),
        sa.Column("current_usage", sa.Integer(), nullable=False, default=0),
        sa.Column("limit_value", sa.Integer(), nullable=True),
        sa.Column("result", entitlement_check_result_enum, nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_entitlement_checks_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_entitlement_checks_subscription", ondelete="SET NULL"),
        sa.Index("ix_entitlement_checks_org", "organization_id"),
        sa.Index("ix_entitlement_checks_feature", "feature_key"),
        sa.Index("ix_entitlement_checks_checked", "checked_at"),
        comment="Audit log of entitlement evaluations",
    )
    
def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("entitlement_checks")
    op.drop_table("entitlements")
    op.drop_table("usage_aggregates")
    op.drop_table("usage_events")
    
    # Drop enums
    enum_names = [
        "entitlement_check_result",
        "subscription_history_action",
        "entitlement_status",
        "usage_billable",
        "usage_aggregate_period",
        "usage_metric_name",
    ]
    
    bind = op.get_bind()
    for enum_name in enum_names:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)