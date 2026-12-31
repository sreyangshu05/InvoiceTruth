"""P19-004: Billing Core Schema - Products, Plans, Prices, Billing Accounts

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

# revision identifiers, used by Alembic.
revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Product type enum
    product_type_enum = postgresql.ENUM(
        "saas",
        "usage",
        "feature",
        "addon",
        name="product_type",
        create_type=False,
    )
    product_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Plan status enum
    plan_status_enum = postgresql.ENUM(
        "draft",
        "active",
        "inactive",
        "archived",
        name="plan_status",
        create_type=False,
    )
    plan_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Plan interval enum
    plan_interval_enum = postgresql.ENUM(
        "day",
        "week",
        "month",
        "year",
        "custom",
        name="plan_interval",
        create_type=False,
    )
    plan_interval_enum.create(op.get_bind(), checkfirst=True)
    
    # Price type enum
    price_type_enum = postgresql.ENUM(
        "recurring",
        "usage",
        "one_time",
        "custom",
        name="price_type",
        create_type=False,
    )
    price_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Price billing interval enum
    price_billing_interval_enum = postgresql.ENUM(
        "day",
        "week",
        "month",
        "year",
        name="price_billing_interval",
        create_type=False,
    )
    price_billing_interval_enum.create(op.get_bind(), checkfirst=True)
    
    # Price billing scheme enum
    price_billing_scheme_enum = postgresql.ENUM(
        "per_unit",
        "per_seat",
        "tiered",
        "volume",
        "graduated",
        "flat",
        "custom",
        name="price_billing_scheme",
        create_type=False,
    )
    price_billing_scheme_enum.create(op.get_bind(), checkfirst=True)
    
    # Price type (recurring/usage) enum
    price_usage_type_enum = postgresql.ENUM(
        "licensed",
        "metered",
        name="price_usage_type",
        create_type=False,
    )
    price_usage_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Price tax behavior enum
    price_tax_behavior_enum = postgresql.ENUM(
        "exclusive",
        "inclusive",
        "unspecified",
        name="price_tax_behavior",
        create_type=False,
    )
    price_tax_behavior_enum.create(op.get_bind(), checkfirst=True)
    
    # Price status enum
    price_status_enum = postgresql.ENUM(
        "draft",
        "active",
        "inactive",
        "archived",
        name="price_status",
        create_type=False,
    )
    price_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Subscription status enum
    subscription_status_enum = postgresql.ENUM(
        "incomplete",
        "trialing",
        "active",
        "past_due",
        "paused",
        "pending_cancellation",
        "cancelled",
        "expired",
        "suspended",
        name="subscription_status",
        create_type=False,
    )
    subscription_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Subscription item status enum
    subscription_item_status_enum = postgresql.ENUM(
        "active",
        "cancelled",
        "pending",
        name="subscription_item_status",
        create_type=False,
    )
    subscription_item_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Billing account status enum
    billing_account_status_enum = postgresql.ENUM(
        "active",
        "suspended",
        "closed",
        name="billing_account_status",
        create_type=False,
    )
    billing_account_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment method type enum
    payment_method_type_enum = postgresql.ENUM(
        "card",
        "upi",
        "bank_transfer",
        "wallet",
        "netbanking",
        name="payment_method_type",
        create_type=False,
    )
    payment_method_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment method status enum
    payment_method_status_enum = postgresql.ENUM(
        "active",
        "expired",
        "cancelled",
        "failed",
        name="payment_method_status",
        create_type=False,
    )
    payment_method_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment attempt status enum
    payment_attempt_status_enum = postgresql.ENUM(
        "initiated",
        "pending",
        "authorized",
        "captured",
        "processing",
        "settled",
        "failed",
        "refunded",
        "cancelled",
        "disputed",
        name="payment_attempt_status",
        create_type=False,
    )
    payment_attempt_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment failure reason enum
    payment_failure_reason_enum = postgresql.ENUM(
        "insufficient_funds",
        "card_expired",
        "card_declined",
        "processing_error",
        "fraud_suspected",
        "cancelled_by_customer",
        "insufficient_permissions",
        "invalid_payment_method",
        name="payment_failure_reason",
        create_type=False,
    )
    payment_failure_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Refund status enum
    refund_status_enum = postgresql.ENUM(
        "pending",
        "processing",
        "succeeded",
        "failed",
        "cancelled",
        name="refund_status",
        create_type=False,
    )
    refund_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Refund reason enum
    refund_reason_enum = postgresql.ENUM(
        "customer_request",
        "duplicate_charge",
        "fraudulent",
        "service_not_delivered",
        "billing_error",
        "goodwill",
        name="refund_reason",
        create_type=False,
    )
    refund_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Invoice status enum
    invoice_status_enum = postgresql.ENUM(
        "draft",
        "open",
        "paid",
        "partially_paid",
        "void",
        "uncollectible",
        "credit_note",
        name="invoice_status",
        create_type=False,
    )
    invoice_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Credit note status enum
    credit_note_status_enum = postgresql.ENUM(
        "draft",
        "issued",
        "applied",
        "voided",
        name="credit_note_status",
        create_type=False,
    )
    credit_note_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Credit note reason enum
    credit_note_reason_enum = postgresql.ENUM(
        "refund",
        "cancellation",
        "proration",
        "dispute",
        "goodwill",
        "billing_error",
        "price_adjustment",
        name="credit_note_reason",
        create_type=False,
    )
    credit_note_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Dunning policy status enum
    dunning_policy_status_enum = postgresql.ENUM(
        "active",
        "inactive",
        name="dunning_policy_status",
        create_type=False,
    )
    dunning_policy_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Dunning event status enum
    dunning_event_status_enum = postgresql.ENUM(
        "scheduled",
        "sent",
        "payment_received",
        "failed",
        "escalated",
        "resolved",
        "exhausted",
        name="dunning_event_status",
        create_type=False,
    )
    dunning_event_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Dunning escalation action enum
    dunning_escalation_action_enum = postgresql.ENUM(
        "suspend",
        "cancel",
        "notify_admin",
        name="dunning_escalation_action",
        create_type=False,
    )
    dunning_escalation_action_enum.create(op.get_bind(), checkfirst=True)
    
    # Revenue snapshot type enum
    revenue_snapshot_type_enum = postgresql.ENUM(
        "mrr",
        "arr",
        "new_business",
        "expansion",
        "contraction",
        "churn",
        "reactivation",
        name="revenue_snapshot_type",
        create_type=False,
    )
    revenue_snapshot_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Tax behavior enum
    tax_behavior_enum = postgresql.ENUM(
        "exclusive",
        "inclusive",
        "unspecified",
        name="tax_behavior",
        create_type=False,
    )
    tax_behavior_enum.create(op.get_bind(), checkfirst=True)
    
    # Tax type enum
    tax_type_enum = postgresql.ENUM(
        "cgst",
        "sgst",
        "igst",
        "vat",
        "gst",
        name="tax_type",
        create_type=False,
    )
    tax_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Billing ledger entry type enum
    ledger_entry_type_enum = postgresql.ENUM(
        "invoice_issued",
        "payment_received",
        "payment_failed",
        "refund_issued",
        "credit_note_issued",
        "adjustment",
        "proration_charge",
        "proration_credit",
        "write_off",
        name="ledger_entry_type",
        create_type=False,
    )
    ledger_entry_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Ledger entry direction enum
    ledger_direction_enum = postgresql.ENUM(
        "debit",
        "credit",
        name="ledger_direction",
        create_type=False,
    )
    ledger_direction_enum.create(op.get_bind(), checkfirst=True)
    
    # Credit note reason enum
    credit_note_reason_enum = postgresql.ENUM(
        "refund",
        "cancellation",
        "proration",
        "dispute",
        "goodwill",
        "billing_error",
        "price_adjustment",
        name="credit_note_reason",
        create_type=False,
    )
    credit_note_reason_enum.create(op.get_bind(), checkfirst=True)
    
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
    
    # Price usage type enum
    price_usage_type_enum = postgresql.ENUM(
        "licensed",
        "metered",
        name="price_usage_type",
        create_type=False,
    )
    price_usage_type_enum.create(op.get_bind(), checkfirst=True)
    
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
    
    # =========================================================================
    # PRODUCT & PLAN TABLES
    # =========================================================================
    
    # Products
    op.create_table(
        "products",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("type", product_type_enum, nullable=False),
        sa.Column("status", sa.Enum("active", "archived", "deprecated", name="product_status"), nullable=False, default="active"),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Index("ix_products_status", "status"),
        comment="Sellable products (SaaS, usage-based, feature add-ons)",
    )
    
    # Plans
    op.create_table(
        "plans",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("product_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("interval", plan_interval_enum, nullable=False),
        sa.Column("interval_count", sa.Integer(), nullable=False, default=1),
        sa.Column("trial_days", sa.Integer(), nullable=False, default=0),
        sa.Column("features", JSONB, nullable=False, default={}),
        sa.Column("limits", JSONB, nullable=False, default={}),
        sa.Column("version", sa.Integer(), nullable=False, default=1),
        sa.Column("parent_plan_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, default=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, default=0),
        sa.Column("status", plan_status_enum, nullable=False, default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], name="fk_plans_product", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["parent_plan_id"], ["plans.id"], name="fk_plans_parent", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_plans_creator", ondelete="RESTRICT"),
        sa.Index("ix_plans_product", "product_id"),
        sa.Index("ix_plans_status", "status"),
        sa.Index("ix_plans_public_sort", "is_public", "sort_order"),
        comment="Subscription plans with features and limits",
    )
    
    # Plan Features (detailed feature definitions)
    op.create_table(
        "plan_features",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("feature_key", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("included", sa.Boolean(), nullable=False, default=True),
        sa.Column("limit_value", sa.Integer(), nullable=True),
        sa.Column("limit_unit", sa.String(50), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_plan_features_plan", ondelete="CASCADE"),
        sa.UniqueConstraint("plan_id", "feature_key", name="uq_plan_feature"),
        sa.Index("ix_plan_features_plan", "plan_id"),
        comment="Detailed feature definitions for plans",
    )
    
    # Plan Limits
    op.create_table(
        "plan_limits",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("limit_key", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("limit_value", sa.Integer(), nullable=True),  # None = unlimited
        sa.Column("limit_unit", sa.String(50), nullable=True),
        sa.Column("soft_limit", sa.Integer(), nullable=True),  # Warning threshold
        sa.Column("hard_limit", sa.Integer(), nullable=True),  # Hard block threshold
        sa.Column("overage_enabled", sa.Boolean(), nullable=False, default=True),
        sa.Column("overage_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("overage_unit", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_plan_limits_plan", ondelete="CASCADE"),
        sa.UniqueConstraint("plan_id", "limit_key", name="uq_plan_limit"),
        sa.Index("ix_plan_limits_plan", "plan_id"),
        comment="Detailed limit definitions for plans",
    )
    
    # Prices
    op.create_table(
        "prices",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("billing_interval", price_billing_interval_enum, nullable=False),
        sa.Column("interval_count", sa.Integer(), nullable=False, default=1),
        sa.Column("type", price_type_enum, nullable=False, default="recurring"),
        sa.Column("billing_scheme", price_billing_scheme_enum, nullable=False, default="per_unit"),
        sa.Column("tiers", JSONB, nullable=True),
        sa.Column("usage_type", price_usage_type_enum, nullable=True),
        sa.Column("usage_unit", sa.String(50), nullable=True),
        sa.Column("included_units", sa.Integer(), nullable=True),
        sa.Column("overage_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("tax_behavior", price_tax_behavior_enum, nullable=False, default="exclusive"),
        sa.Column("tax_code", sa.String(50), nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, default=1),
        sa.Column("status", price_status_enum, nullable=False, default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_prices_plan", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_prices_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_prices_currency"),
        sa.CheckConstraint("amount >= 0", name="ck_prices_amount_positive"),
        sa.CheckConstraint("interval_count > 0", name="ck_prices_interval_positive"),
        sa.Index("ix_prices_plan", "plan_id"),
        sa.Index("ix_prices_status", "status"),
        sa.Index("ix_prices_effective", "effective_from", "effective_to"),
        comment="Price definitions for plans with versioning",
    )
    
    # Price Tiers (for tiered/volume/graduated pricing)
    op.create_table(
        "price_tiers",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("up_to", sa.Integer(), nullable=True),  # None = unlimited
        sa.Column("unit_price", sa.Numeric(19, 4), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_price_tiers_price", ondelete="CASCADE"),
        sa.Index("ix_price_tiers_price", "price_id"),
        comment="Tier definitions for tiered/volume/graduated pricing",
    )
    
    # Price Versions (immutable history)
    op.create_table(
        "price_versions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("billing_interval", sa.String(20), nullable=False),
        sa.Column("interval_count", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("billing_scheme", sa.String(30), nullable=False),
        sa.Column("tiers", JSONB, nullable=True),
        sa.Column("usage_type", sa.String(20), nullable=True),
        sa.Column("usage_unit", sa.String(50), nullable=True),
        sa.Column("included_units", sa.Integer(), nullable=True),
        sa.Column("overage_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("tax_behavior", sa.String(20), nullable=False),
        sa.Column("tax_code", sa.String(50), nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_price_versions_price", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_price_versions_creator", ondelete="RESTRICT"),
        sa.UniqueConstraint("price_id", "version", name="uq_price_version"),
        sa.Index("ix_price_versions_price", "price_id"),
        comment="Immutable price version history",
    )
    
    # =========================================================================
    # BILLING ACCOUNTS & SUBSCRIPTIONS
    # =========================================================================
    
    # Billing Accounts
    op.create_table(
        "billing_accounts",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("legal_name", sa.String(255), nullable=False),
        sa.Column("billing_address", JSONB, nullable=False),
        sa.Column("tax_id", sa.String(100), nullable=True),
        sa.Column("tax_config", JSONB, nullable=False, default={}),
        sa.Column("default_currency", sa.String(3), nullable=False, default="INR"),
        sa.Column("payment_provider", sa.String(50), nullable=True),
        sa.Column("provider_customer_id", sa.String(255), nullable=True),
        sa.Column("payment_method_token", sa.String(255), nullable=True),
        sa.Column("status", billing_account_status_enum, nullable=False, default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_billing_accounts_org", ondelete="CASCADE"),
        sa.CheckConstraint("default_currency ~ '^[A-Z]{3}$'", name="ck_billing_accounts_currency"),
        sa.Index("ix_billing_accounts_org", "organization_id"),
        sa.Index("ix_billing_accounts_status", "status"),
        comment="Customer billing identity - one per organization",
    )
    
    # Subscriptions
    op.create_table(
        "subscriptions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_version", sa.Integer(), nullable=False),
        sa.Column("status", subscription_status_enum, nullable=False, default="incomplete"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trial_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_used", sa.Boolean(), nullable=False, default=False),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, default=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False, default=1),
        sa.Column("cancel_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_subscriptions_billing_account", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_subscriptions_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_subscriptions_plan", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_subscriptions_price", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_subscriptions_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("quantity > 0", name="ck_subscriptions_quantity_positive"),
        sa.Index("ix_subscriptions_billing_account", "billing_account_id"),
        sa.Index("ix_subscriptions_org", "organization_id"),
        sa.Index("ix_subscriptions_status", "status"),
        sa.Index("ix_subscriptions_period", "current_period_end"),
        comment="Active subscriptions linking billing accounts to plans/prices",
    )
    
    # Subscription Items
    op.create_table(
        "subscription_items",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_version", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, default=1),
        sa.Column("status", subscription_item_status_enum, nullable=False, default="active"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_subscription_items_subscription", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_subscription_items_plan", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_subscription_items_price", ondelete="RESTRICT"),
        sa.CheckConstraint("quantity > 0", name="ck_subscription_items_quantity_positive"),
        sa.Index("ix_subscription_items_subscription", "subscription_id"),
        comment="Line items within a subscription (for multi-plan subscriptions)",
    )
    
    # Subscription History (Immutable Audit)
    op.create_table(
        "subscription_history",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("from_status", sa.String(50), nullable=True),
        sa.Column("to_status", sa.String(50), nullable=True),
        sa.Column("from_plan_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("to_plan_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("from_price_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("to_price_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("from_quantity", sa.Integer(), nullable=True),
        sa.Column("to_quantity", sa.Integer(), nullable=True),
        sa.Column("proration_amount", sa.Numeric(19, 4), nullable=True),
        sa.Column("proration_credit", sa.Numeric(19, 4), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_subscription_history_subscription", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_subscription_history_creator", ondelete="SET NULL"),
        sa.Index("ix_subscription_history_subscription", "subscription_id"),
        sa.Index("ix_subscription_history_created", "created_at"),
        comment="Immutable audit trail of subscription state changes",
    )
    
    # =========================================================================
    # BILLING ACCOUNT PAYMENT METHODS
    # =========================================================================
    
    op.create_table(
        "payment_methods",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_payment_method_id", sa.String(255), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("brand", sa.String(50), nullable=True),
        sa.Column("last4", sa.String(4), nullable=True),
        sa.Column("expiry_month", sa.Integer(), nullable=True),
        sa.Column("expiry_year", sa.Integer(), nullable=True),
        sa.Column("bank_name", sa.String(100), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, default=False),
        sa.Column("status", payment_method_status_enum, nullable=False, default="active"),
        sa.Column("provider_metadata", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_payment_methods_account", ondelete="CASCADE"),
        sa.Index("ix_payment_methods_account", "billing_account_id"),
        sa.Index("ix_payment_methods_default", "billing_account_id", "is_default"),
        comment="Tokenized payment methods",
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("payment_methods")
    op.drop_table("subscription_history")
    op.drop_table("subscription_items")
    op.drop_table("subscriptions")
    op.drop_table("billing_accounts")
    op.drop_table("price_versions")
    op.drop_table("price_tiers")
    op.drop_table("prices")
    op.drop_table("plan_limits")
    op.drop_table("plan_features")
    op.drop_table("plans")
    op.drop_table("products")
    
    # Drop enums
    enum_names = [
        "subscription_history_action",
        "payment_failure_reason",
        "payment_attempt_status",
        "payment_method_type",
        "payment_method_status",
        "billing_account_status",
        "subscription_item_status",
        "subscription_status",
        "price_status",
        "price_tax_behavior",
        "price_usage_type",
        "price_billing_scheme",
        "price_billing_interval",
        "price_type",
        "plan_interval",
        "plan_status",
        "product_type",
        "billing_account_status",
    ]
    
    bind = op.get_bind()
    for enum_name in enum_names:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
