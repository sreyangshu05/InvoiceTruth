"""P19-004: Dunning, Analytics, Tax, and Revenue Metrics

Revision ID: 0033
Revises: 0032
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

# revision identifiers, used by Alembic.
revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # MRR movement type enum
    mrr_movement_type_enum = postgresql.ENUM(
        "new_business",
        "expansion",
        "contraction",
        "churn",
        "reactivation",
        "proration",
        name="mrr_movement_type",
        create_type=False,
    )
    mrr_movement_type_enum.create(op.get_bind(), checkfirst=True)
    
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
    
    # Tax jurisdiction enum
    tax_jurisdiction_enum = postgresql.ENUM(
        "india",
        "us",
        "eu",
        "uk",
        "singapore",
        "australia",
        name="tax_jurisdiction",
        create_type=False,
    )
    tax_jurisdiction_enum.create(op.get_bind(), checkfirst=True)
    
    # Tax type enum
    tax_type_enum = postgresql.ENUM(
        "cgst",
        "sgst",
        "igst",
        "vat",
        "gst",
        "sales_tax",
        name="tax_type",
        create_type=False,
    )
    tax_type_enum.create(op.get_bind(), checkfirst=True)
    
    # GST supply type enum
    gst_supply_type_enum = postgresql.ENUM(
        "goods",
        "services",
        "exports",
        "sez",
        "exempt",
        name="gst_supply_type",
        create_type=False,
    )
    gst_supply_type_enum.create(op.get_bind(), checkfirst=True)
    
    # =========================================================================
    # REVENUE ANALYTICS TABLES
    # =========================================================================
    
    # Revenue Snapshots (Daily MRR/ARR snapshots)
    op.create_table(
        "revenue_snapshots",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=True),  # None = platform-wide
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("snapshot_type", sa.Enum("daily", "weekly", "monthly", name="snapshot_frequency"), nullable=False, default="daily"),
        
        # MRR Components
        sa.Column("mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("arr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("new_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("expansion_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("contraction_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("churned_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("reactivation_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("proration_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        
        # Subscription Counts
        sa.Column("active_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("trialing_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("past_due_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("paused_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("pending_cancellation_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("cancelled_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("expired_subscriptions", sa.Integer(), nullable=False, default=0),
        
        # Counts
        sa.Column("new_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("churned_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("reactivated_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("upgraded_subscriptions", sa.Integer(), nullable=False, default=0),
        sa.Column("downgraded_subscriptions", sa.Integer(), nullable=False, default=0),
        
        # Revenue
        sa.Column("gross_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("net_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("refunded_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("recognized_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("deferred_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        
        # Usage Revenue
        sa.Column("usage_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("overage_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("subscription_revenue", sa.Numeric(19, 4), nullable=False, default=0),
        
        # Averages
        sa.Column("arpu", sa.Numeric(19, 4), nullable=True),  # Average Revenue Per User
        sa.Column("arpa", sa.Numeric(19, 4), nullable=True),  # Average Revenue Per Account
        sa.Column("ltv_estimate", sa.Numeric(19, 4), nullable=True),  # Estimated LTV
        
        # Churn Metrics
        sa.Column("logo_churn_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("revenue_churn_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("net_revenue_retention", sa.Numeric(5, 4), nullable=True),
        sa.Column("gross_revenue_retention", sa.Numeric(5, 4), nullable=True),
        
        # Payment Recovery
        sa.Column("payment_recovery_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("recovered_mrr", sa.Numeric(19, 4), nullable=False, default=0),
        
        # Outstanding
        sa.Column("outstanding_receivables", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("overdue_receivables", sa.Numeric(19, 4), nullable=False, default=0),
        
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_revenue_snapshots_org", ondelete="CASCADE"),
        sa.UniqueConstraint("organization_id", "date", name="uq_revenue_snapshot_org_date"),
        sa.Index("ix_revenue_snapshots_date", "date"),
        sa.Index("ix_revenue_snapshots_org_date", "organization_id", "date"),
        comment="Daily revenue snapshots for analytics and reporting",
    )
    
    # MRR Movements (Individual change events for audit trail)
    op.create_table(
        "mrr_movements",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("movement_type", mrr_movement_type_enum, nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("mrr_before", sa.Numeric(19, 4), nullable=False),
        sa.Column("mrr_after", sa.Numeric(19, 4), nullable=False),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_mrr_movements_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_mrr_movements_subscription", ondelete="RESTRICT"),
        sa.Index("ix_mrr_movements_org_date", "organization_id", "date"),
        sa.Index("ix_mrr_movements_subscription", "subscription_id"),
        sa.Index("ix_mrr_movements_type", "movement_type"),
        comment="Individual MRR change events for audit trail",
    )
    
    # Churn Events
    op.create_table(
        "churn_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("churn_date", sa.Date(), nullable=False),
        sa.Column("churn_type", sa.Enum("voluntary", "involuntary", "downgrade", "non_renewal", name="churn_type"), nullable=False),
        sa.Column("mrr_lost", sa.Numeric(19, 4), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        sa.Column("win_back_attempted", sa.Boolean(), nullable=False, default=False),
        sa.Column("win_back_successful", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_churn_events_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_churn_events_subscription", ondelete="RESTRICT"),
        sa.Index("ix_churn_events_org_date", "organization_id", "churn_date"),
        sa.Index("ix_churn_events_type", "churn_type"),
        comment="Churn event tracking for analysis",
    )
    
    # =========================================================================
    # TAX CONFIGURATION TABLES
    # =========================================================================
    
    # Tax Configurations (per organization)
    op.create_table(
        "tax_configurations",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("tax_inclusive", sa.Boolean(), nullable=False, default=False),
        sa.Column("default_tax_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("default_tax_code", sa.String(50), nullable=True),
        sa.Column("tax_jurisdiction", sa.String(50), nullable=False, default="india"),
        sa.Column("gstin", sa.String(15), nullable=True),
        sa.Column("gstin_verified", sa.Boolean(), nullable=False, default=False),
        sa.Column("gstin_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pan", sa.String(10), nullable=True),
        sa.Column("tax_exempt", sa.Boolean(), nullable=False, default=False),
        sa.Column("tax_exempt_reason", sa.Text(), nullable=True),
        sa.Column("tax_exempt_certificate", sa.String(255), nullable=True),
        sa.Column("tax_exempt_expires", sa.Date(), nullable=True),
        sa.Column("place_of_supply", sa.String(50), nullable=True),
        sa.Column("is_sez", sa.Boolean(), nullable=False, default=False),
        sa.Column("sez_zone", sa.String(100), nullable=True),
        sa.Column("is_export_oriented", sa.Boolean(), nullable=False, default=False),
        sa.Column("default_hsn_code", sa.String(20), nullable=True),
        sa.Column("default_sac_code", sa.String(20), nullable=True),
        sa.Column("custom_tax_rates", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_tax_config_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_tax_config_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("gstin IS NULL OR gstin ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$'", name="ck_tax_config_gstin_format"),
        comment="Organization tax configuration and GST details",
    )
    
    # Tax Rates (Jurisdiction-specific)
    op.create_table(
        "tax_rates",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("jurisdiction", tax_jurisdiction_enum, nullable=False),
        sa.Column("tax_type", tax_type_enum, nullable=False),
        sa.Column("rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hsn_code", sa.String(20), nullable=True),
        sa.Column("sac_code", sa.String(20), nullable=True),
        sa.Column("applicable_from", sa.Date(), nullable=False),
        sa.Column("applicable_to", sa.Date(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, default=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint("rate >= 0 AND rate <= 1", name="ck_tax_rates_rate_valid"),
        sa.Index("ix_tax_rates_jurisdiction_type", "jurisdiction", "tax_type"),
        sa.Index("ix_tax_rates_active", "is_active", "applicable_from", "applicable_to"),
        comment="Tax rates by jurisdiction and type",
    )
    
    # Tax Jurisdictions (States/Regions for GST)
    op.create_table(
        "tax_jurisdictions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("jurisdiction", tax_jurisdiction_enum, nullable=False),
        sa.Column("code", sa.String(10), nullable=False),  # e.g., "MH" for Maharashtra
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=False, default="IN"),
        sa.Column("state_code", sa.String(10), nullable=True),
        sa.Column("gst_state_code", sa.String(2), nullable=True),
        sa.Column("is_union_territory", sa.Boolean(), nullable=False, default=False),
        sa.Column("is_sez", sa.Boolean(), nullable=False, default=False),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.UniqueConstraint("jurisdiction", "code", name="uq_tax_jurisdiction_code"),
        comment="Tax jurisdictions (states/regions) for place-of-supply determination",
    )
    
    # GST Supply Types (for India GST)
    op.create_table(
        "gst_supply_types",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("supply_type", gst_supply_type_enum, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("cgst_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("sgst_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("igst_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("cgst_rate_reverse", sa.Numeric(5, 4), nullable=True),
        sa.Column("sgst_rate_reverse", sa.Numeric(5, 4), nullable=True),
        sa.Column("igst_rate_reverse", sa.Numeric(5, 4), nullable=True),
        sa.Column("hsn_code", sa.String(20), nullable=True),
        sa.Column("sac_code", sa.String(20), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint("default_rate >= 0 AND default_rate <= 1", name="ck_gst_supply_rate_valid"),
        comment="GST supply type definitions with rates",
    )
    
    # Tax Exemptions
    op.create_table(
        "tax_exemptions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("exemption_type", sa.Enum("exempt", "sez", "export", "reverse_charge", "composition", name="exemption_type"), nullable=False),
        sa.Column("certificate_number", sa.String(100), nullable=True),
        sa.Column("certificate_expiry", sa.Date(), nullable=True),
        sa.Column("authority", sa.String(255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("applicable_from", sa.Date(), nullable=False),
        sa.Column("applicable_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_tax_exemptions_org", ondelete="CASCADE"),
        sa.Index("ix_tax_exemptions_org_active", "organization_id", "is_active"),
        comment="Tax exemption certificates and statuses",
    )
    
    # =========================================================================
    # DISCOUNTS & COUPONS
    # =========================================================================
    
    # Coupons
    op.create_table(
        "coupons",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("discount_type", sa.Enum("percentage", "fixed_amount", "free_trial_extension", name="coupon_discount_type"), nullable=False),
        sa.Column("discount_value", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("duration", sa.Enum("once", "repeating", "forever", name="coupon_duration"), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("max_redemptions", sa.Integer(), nullable=True),
        sa.Column("redemption_count", sa.Integer(), nullable=False, default=0),
        sa.Column("applies_to", sa.Enum("all_plans", "specific_plans", "all_products", name="coupon_applies_to"), nullable=False),
        sa.Column("plan_ids", JSONB, nullable=True),
        sa.Column("first_payment_only", sa.Boolean(), nullable=False, default=False),
        sa.Column("minimum_amount", sa.Numeric(19, 4), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_coupons_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("discount_value > 0", name="ck_coupons_discount_positive"),
        sa.Index("ix_coupons_code", "code"),
        sa.Index("ix_coupons_active_dates", "is_active", "valid_from", "valid_until"),
        comment="Promotional coupons and discount codes",
    )
    
    # Coupon Redemptions
    op.create_table(
        "coupon_redemptions",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("coupon_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("discount_amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["coupon_id"], ["coupons.id"], name="fk_coupon_redemptions_coupon", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_coupon_redemptions_subscription", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_coupon_redemptions_account", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_coupon_redemptions_invoice", ondelete="SET NULL"),
        sa.Index("ix_coupon_redemptions_coupon", "coupon_id"),
        sa.Index("ix_coupon_redemptions_subscription", "subscription_id"),
        comment="Tracks coupon redemptions per subscription",
    )
    
    # Discounts (Applied to subscriptions)
    op.create_table(
        "discounts",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("coupon_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("discount_type", sa.Enum("percentage", "fixed_amount", "free_trial_extension", name="discount_type"), nullable=False),
        sa.Column("discount_value", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("duration", sa.Enum("once", "repeating", "forever", name="discount_duration"), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=True),
        sa.Column("remaining_months", sa.Integer(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_discounts_subscription", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["coupon_id"], ["coupons.id"], name="fk_discounts_coupon", ondelete="SET NULL"),
        sa.Index("ix_discounts_subscription", "subscription_id"),
        sa.Index("ix_discounts_active", "is_active", "start_date", "end_date"),
        comment="Applied discounts on subscriptions",
    )
    
    # =========================================================================
    # ADDONS & SUBSCRIPTION ADDONS
    # =========================================================================
    
    # Addons (Billable add-on modules)
    op.create_table(
        "addons",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("compatible_plans", JSONB, nullable=False, default=[]),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_addons_price", ondelete="RESTRICT"),
        sa.Index("ix_addons_key", "key"),
        sa.Index("ix_addons_active", "is_active"),
        comment="Billable add-on modules",
    )
    
    # Subscription Addons
    op.create_table(
        "subscription_addons",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("addon_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_version", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, default=1),
        sa.Column("status", sa.Enum("active", "cancelled", "pending", name="addon_status"), nullable=False, default="active"),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_sub_addons_subscription", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["addon_id"], ["addons.id"], name="fk_sub_addons_addon", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_sub_addons_price", ondelete="RESTRICT"),
        sa.UniqueConstraint("subscription_id", "addon_id", name="uq_subscription_addon"),
        sa.Index("ix_subscription_addons_subscription", "subscription_id"),
        sa.Index("ix_subscription_addons_status", "status"),
        comment="Add-on subscriptions attached to main subscriptions",
    )
    
    # =========================================================================
    # BILLING ADJUSTMENTS
    # =========================================================================
    
    # Billing Adjustments (Manual adjustments by admins)
    op.create_table(
        "billing_adjustments",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("adjustment_type", sa.Enum("credit", "charge", "waiver", "write_off", name="adjustment_type"), nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.Enum("pending", "approved", "applied", "rejected", "cancelled", name="adjustment_status"), nullable=False, default="pending"),
        sa.Column("approved_by", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_to_invoice_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_billing_adjustments_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_billing_adjustments_account", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_billing_adjustments_subscription", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_billing_adjustments_invoice", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by"], ["users.id"], name="fk_billing_adjustments_approver", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["applied_to_invoice_id"], ["invoices.id"], name="fk_billing_adjustments_applied_invoice", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_billing_adjustments_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_billing_adjustments_currency"),
        sa.CheckConstraint("amount != 0", name="ck_billing_adjustments_amount_nonzero"),
        sa.Index("ix_billing_adjustments_org", "organization_id"),
        sa.Index("ix_billing_adjustments_status", "status"),
        comment="Manual billing adjustments by administrators",
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("billing_adjustments")
    op.drop_table("subscription_addons")
    op.drop_table("addons")
    op.drop_table("discounts")
    op.drop_table("coupon_redemptions")
    op.drop_table("coupons")
    op.drop_table("tax_exemptions")
    op.drop_table("gst_supply_types")
    op.drop_table("tax_jurisdictions")
    op.drop_table("tax_rates")
    op.drop_table("tax_configurations")
    op.drop_table("churn_events")
    op.drop_table("mrr_movements")
    op.drop_table("revenue_snapshots")
    
    # Drop enums
    enum_names = [
        "coupon_discount_type",
        "coupon_duration",
        "coupon_applies_to",
        "discount_type",
        "discount_duration",
        "addon_status",
        "adjustment_type",
        "adjustment_status",
        "gst_supply_type",
        "tax_jurisdiction",
        "tax_type",
        "gst_supply_type",
        "mrr_movement_type",
        "snapshot_frequency",
        "churn_type",
    ]
    
    bind = op.get_bind()
    for enum_name in enum_names:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
