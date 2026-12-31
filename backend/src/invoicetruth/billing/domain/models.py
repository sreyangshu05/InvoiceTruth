"""Billing Domain Models.

P19-002 through P19-004 — Billing Domain Model & Database Schema.

Defines the complete billing and subscription management domain.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base

# =============================================================================
# ENUMS / CONSTANTS (as CheckConstraint values)
# =============================================================================

# Product.type: saas | usage | feature | addon
# Plan.status: draft | active | inactive | archived
# Plan.interval: day | week | month | year | custom
# Price.type: recurring | usage | one_time | custom
# Price.billing_interval: day | week | month | year
# Price.billing_scheme: per_unit | per_seat | tiered | volume | graduated | flat | custom
# Price.usage_type: licensed | metered
# Price.tax_behavior: exclusive | inclusive | unspecified
# Price.status: draft | active | inactive | archived
# Plan.status: draft | active | inactive | archived
# Product.type: saas | usage | feature | addon
# Product.status: active | archived | deprecated
# Subscription.status: incomplete | trialing | active | past_due | paused | pending_cancellation |
# cancelled | expired | suspended
# SubscriptionItem.status: active | cancelled | pending
# BillingAccount.status: active | suspended | closed
# PaymentMethod.type: card | upi | bank_transfer | wallet | netbanking
# PaymentMethod.status: active | expired | cancelled | failed
# PaymentAttempt.status: initiated | pending | authorized | captured | processing | settled | failed
# | refunded | cancelled | disputed
# PaymentFailureReason: insufficient_funds | card_expired | card_declined | processing_error |
# fraud_suspected | cancelled_by_customer | insufficient_permissions | invalid_payment_method
# Refund.status: pending | processing | succeeded | failed | cancelled
# Refund.reason: customer_request | duplicate_charge | fraudulent | service_not_delivered |
# billing_error | goodwill
# Invoice.status: draft | open | paid | partially_paid | void | uncollectible | credit_note
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# PaymentAttempt.status: initiated | pending | authorized | captured | processing | settled | failed
# | refunded | cancelled | disputed
# PaymentFailureReason: insufficient_funds | card_expired | card_declined | processing_error |
# fraud_suspected | cancelled_by_customer | insufficient_permissions | invalid_payment_method
# Refund.status: pending | processing | succeeded | failed | cancelled
# Refund.reason: customer_request | duplicate_charge | fraudulent | service_not_delivered |
# billing_error | goodwill
# Invoice.status: draft | open | paid | partially_paid | void | uncollectible | credit_note
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# PaymentAttempt.status: initiated | pending | authorized | captured | processing | settled | failed
# | refunded | cancelled | disputed
# PaymentFailureReason: insufficient_funds | card_expired | card_declined | processing_error |
# fraud_suspected | cancelled_by_customer | insufficient_permissions | invalid_payment_method
# Refund.status: pending | processing | succeeded | failed | cancelled
# Refund.reason: customer_request | duplicate_charge | fraudulent | service_not_delivered |
# billing_error | goodwill
# Invoice.status: draft | open | paid | partially_paid | void | uncollectible | credit_note
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# PaymentMethod.type: card | upi | bank_transfer | wallet | netbanking
# PaymentMethod.status: active | expired | cancelled | failed
# PaymentAttempt.status: initiated | pending | authorized | captured | processing | settled | failed
# | refunded | cancelled | disputed
# PaymentFailureReason: insufficient_funds | card_expired | card_declined | processing_error |
# fraud_suspected | cancelled_by_customer | insufficient_permissions | invalid_payment_method
# Refund.status: pending | processing | succeeded | failed | cancelled
# Refund.reason: customer_request | duplicate_charge | fraudulent | service_not_delivered |
# billing_error | goodwill
# Invoice.status: draft | open | paid | partially_paid | void | uncollectible | credit_note
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# PaymentMethod.type: card | upi | bank_transfer | wallet | netbanking
# PaymentMethod.status: active | expired | cancelled | failed
# PaymentAttempt.status: initiated | pending | authorized | captured | processing | settled | failed
# | refunded | cancelled | disputed
# PaymentFailureReason: insufficient_funds | card_expired | card_declined | processing_error |
# fraud_suspected | cancelled_by_customer | insufficient_permissions | invalid_payment_method
# Refund.status: pending | processing | succeeded | failed | cancelled
# Refund.reason: customer_request | duplicate_charge | fraudulent | service_not_delivered |
# billing_error | goodwill
# Invoice.status: draft | open | paid | partially_paid | void | uncollectible | credit_note
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# BillingLedger.entry_type: invoice_issued | payment_received | payment_failed | refund_issued |
# credit_note_issued | adjustment | proration_charge | proration_credit | write_off
# BillingLedger.direction: debit | credit
# DunningPolicy.escalation_action: suspend | cancel | notify_admin
# DunningEvent.status: scheduled | sent | payment_received | failed | escalated | resolved |
# exhausted
# CreditNote.status: draft | issued | applied | voided
# CreditNote.reason: refund | cancellation | proration | dispute | goodwill | billing_error |
# price_adjustment
# Coupon.discount_type: percentage | fixed_amount | free_trial_extension
# Coupon.duration: once | repeating | forever
# Coupon.applies_to: all_plans | specific_plans | all_products
# Discount.duration: once | repeating | forever
# Addon.status: active | cancelled | pending
# Adjustment.type: credit | charge | waiver | write_off
# Adjustment.status: pending | approved | applied | rejected | cancelled
# TaxBehavior: exclusive | inclusive | unspecified
# TaxType: cgst | sgst | igst | vat | gst | sales_tax
# GSTSupplyType: goods | services | exports | sez | exempt
# TaxJurisdiction: india | us | eu | uk | singapore | australia
# GSTSupplyType: goods | services | exports | sez | exempt
# Coupon.discount_type: percentage | fixed_amount | free_trial_extension
# Coupon.duration: once | repeating | forever
# Coupon.applies_to: all_plans | specific_plans | all_products
# Discount.duration: once | repeating | forever
# Addon.status: active | cancelled | pending
# Adjustment.type: credit | charge | waiver | write_off
# Adjustment.status: pending | approved | applied | rejected | cancelled
# TaxBehavior: exclusive | inclusive | unspecified
# TaxType: cgst | sgst | igst | vat | gst | sales_tax
# GSTSupplyType: goods | services | exports | sez | exempt
# TaxJurisdiction: india | us | eu | uk | singapore | australia
# Coupon.duration: once | repeating | forever
# Coupon.applies_to: all_plans | specific_plans | all_products
# Discount.duration: once | repeating | forever
# Addon.status: active | cancelled | pending
# Adjustment.type: credit | charge | waiver | write_off
# Adjustment.status: pending | approved | applied | rejected | cancelled
# TaxBehavior: exclusive | inclusive | unspecified
# TaxType: cgst | sgst | igst | vat | gst | sales_tax
# GSTSupplyType: goods | services | exports | sez | exempt
# TaxJurisdiction: india | us | eu | uk | singapore | australia
# Coupon.duration: once | repeating | forever
# Coupon.applies_to: all_plans | specific_plans | all_products
# Discount.duration: once | repeating | forever
# Addon.status: active | cancelled | pending
# Adjustment.type: credit | charge | waiver | write_off
# Adjustment.status: pending | approved | applied | rejected | cancelled

# =============================================================================
# PRODUCTS & PLANS
# =============================================================================


class Product(Base):
    """Sellable product (SaaS, usage-based, feature add-on)."""

    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable product identifier",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Product name (e.g., InvoiceTruth Core, OCR Add-on)",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Detailed product description",
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Product type: saas | usage | feature | addon",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | archived | deprecated",
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Extensible metadata",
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
        sa.CheckConstraint(
            "type IN ('saas','usage','feature','addon')",
            name="ck_products_type",
        ),
        sa.CheckConstraint(
            "status IN ('active','archived','deprecated')",
            name="ck_products_status",
        ),
        Index("ix_products_status", "status"),
        {"comment": "Sellable products (SaaS, usage-based, feature add-ons)"},
    )

    def __repr__(self) -> str:
        return f"<Product id={self.id} name={self.name} type={self.type} status={self.status}>"


class Plan(Base):
    """Subscription plan with features and limits."""

    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Plan name (e.g., Professional Monthly)",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    interval: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Billing interval: day | week | month | year | custom",
    )

    interval_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    trial_days: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    features: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        comment="Feature flags and values: {ocr_pages: 25000, api_calls: 100000}",
    )

    limits: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        comment="Usage limits: {documents: 5000, ocr_pages: 25000, seats: 10}",
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    parent_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    is_public: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="draft | active | inactive | archived",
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_plans_product",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["parent_plan_id"],
            ["plans.id"],
            name="fk_plans_parent",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_plans_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "interval IN ('day','week','month','year','custom')",
            name="ck_plans_interval",
        ),
        sa.CheckConstraint(
            "interval_count > 0",
            name="ck_plans_interval_count_positive",
        ),
        sa.CheckConstraint(
            "trial_days >= 0",
            name="ck_plans_trial_days_nonnegative",
        ),
        sa.CheckConstraint(
            "status IN ('draft','active','inactive','archived')",
            name="ck_plans_status",
        ),
        sa.CheckConstraint(
            "sort_order >= 0",
            name="ck_plans_sort_order",
        ),
        Index("ix_plans_product", "product_id"),
        Index("ix_plans_status", "status"),
        Index("ix_plans_public_sort", "is_public", "sort_order"),
        {"comment": "Subscription plans with features and limits"},
    )

    def __repr__(self) -> str:
        return f"<Plan id={self.id} name={self.name} interval={self.interval} status={self.status}>"


class PlanFeature(Base):
    """Detailed feature definitions for plans."""

    __tablename__ = "plan_features"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    feature_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    included: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    limit_value: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    limit_unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_plan_features_plan",
            ondelete="CASCADE",
        ),
        UniqueConstraint("plan_id", "feature_key", name="uq_plan_feature"),
        Index("ix_plan_features_plan", "plan_id"),
        {"comment": "Detailed feature definitions for plans"},
    )

    def __repr__(self) -> str:
        return f"<PlanFeature plan_id={self.plan_id} key={self.feature_key}>"


class PlanLimit(Base):
    """Detailed limit definitions for plans."""

    __tablename__ = "plan_limits"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    limit_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    limit_value: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Limit value, None = unlimited",
    )

    limit_unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    soft_limit: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Warning threshold",
    )

    hard_limit: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Hard block threshold",
    )

    overage_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    overage_price: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    overage_unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_plan_limits_plan",
            ondelete="CASCADE",
        ),
        UniqueConstraint("plan_id", "limit_key", name="uq_plan_limit"),
        Index("ix_plan_limits_plan", "plan_id"),
        {"comment": "Detailed limit definitions for plans"},
    )

    def __repr__(self) -> str:
        return f"<PlanLimit plan_id={self.plan_id} key={self.limit_key} limit={self.limit_value}>"


# =============================================================================
# PRICING
# =============================================================================


class Price(Base):
    """Price definition for a plan - supports complex pricing models."""

    __tablename__ = "prices"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        comment="ISO 4217 currency code",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    billing_interval: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="day | week | month | year",
    )

    interval_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="recurring",
        comment="recurring | usage | one_time | custom",
    )

    billing_scheme: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="per_unit",
        comment="per_unit | per_seat | tiered | volume | graduated | flat | custom",
    )

    tiers: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="Tier definitions: [{up_to: 100, unit_price: 10}, ...]",
    )

    usage_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        comment="licensed | metered",
    )

    usage_unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    included_units: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    overage_price: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    tax_behavior: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="exclusive",
        comment="exclusive | inclusive | unspecified",
    )

    tax_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="draft | active | inactive | archived",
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_prices_plan",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_prices_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_prices_currency"),
        sa.CheckConstraint("amount >= 0", name="ck_prices_amount_nonnegative"),
        sa.CheckConstraint("interval_count > 0", name="ck_prices_interval_positive"),
        sa.CheckConstraint(
            "type IN ('recurring','usage','one_time','custom')",
            name="ck_prices_type",
        ),
        sa.CheckConstraint(
            (
                "billing_scheme IN "
                "('per_unit','per_seat','tiered','volume','gr"
                "aduated','flat','custom')"
            ),
            name="ck_prices_billing_scheme",
        ),
        sa.CheckConstraint(
            "tax_behavior IN ('exclusive','inclusive','unspecified')",
            name="ck_prices_tax_behavior",
        ),
        Index("ix_prices_plan", "plan_id"),
        Index("ix_prices_status", "status"),
        Index("ix_prices_effective", "effective_from", "effective_to"),
        {"comment": "Price definitions for plans with versioning"},
    )

    def __repr__(self) -> str:
        return (
            f"<Price id={self.id} plan_id={self.plan_id} "
            f"amount={self.amount} {self.currency} "
            f"{self.billing_scheme}>"
        )


class PriceTier(Base):
    """Tier definitions for tiered/volume/graduated pricing."""

    __tablename__ = "price_tiers"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    up_to: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="None = unlimited",
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_price_tiers_price",
            ondelete="CASCADE",
        ),
        Index("ix_price_tiers_price", "price_id"),
        {"comment": "Tier definitions for tiered/volume/graduated pricing"},
    )

    def __repr__(self) -> str:
        return f"<PriceTier price_id={self.price_id} up_to={self.up_to} price={self.unit_price}>"


class PriceVersion(Base):
    """Immutable price version history."""

    __tablename__ = "price_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    billing_interval: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    interval_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    billing_scheme: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    tiers: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    usage_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    usage_unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    included_units: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    overage_price: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    tax_behavior: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    tax_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    effective_to: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_price_versions_price",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_price_versions_creator",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("price_id", "version", name="uq_price_version"),
        Index("ix_price_versions_price", "price_id"),
        {"comment": "Immutable price version history"},
    )

    def __repr__(self) -> str:
        return f"<PriceVersion price_id={self.price_id} v={self.version} amount={self.amount}>"


# =============================================================================
# BILLING ACCOUNTS & SUBSCRIPTIONS
# =============================================================================


class BillingAccount(Base):
    """Customer billing identity - one per organization."""

    __tablename__ = "billing_accounts"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        unique=True,
    )

    legal_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    billing_address: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="{line1, line2, city, state, postal_code, country}",
    )

    tax_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment="GSTIN, VAT, EIN, etc.",
    )

    tax_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    default_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
    )

    payment_provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    provider_customer_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    payment_method_token: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | suspended | closed",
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
            name="fk_billing_accounts_org",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("default_currency ~ '^[A-Z]{3}$'", name="ck_billing_accounts_currency"),
        sa.CheckConstraint(
            "status IN ('active','suspended','closed')", name="ck_billing_accounts_status"
        ),
        Index("ix_billing_accounts_org", "organization_id"),
        Index("ix_billing_accounts_status", "status"),
        {"comment": "Customer billing identity - one per organization"},
    )

    def __repr__(self) -> str:
        return f"<BillingAccount id={self.id} org_id={self.organization_id} status={self.status}>"


class Subscription(Base):
    """Active subscription linking billing account to plan/price."""

    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="incomplete",
        comment=(
            "incomplete | trialing | active | past_due | "
            "paused | pending_cancellation | cancelled | "
            "expired | suspended"
        ),
    )

    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    current_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    trial_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    trial_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    trial_used: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    cancel_at_period_end: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    cancellation_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    cancel_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    paused_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_subscriptions_billing_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_subscriptions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_subscriptions_plan",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_subscriptions_price",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_subscriptions_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_subscriptions_quantity_positive"),
        sa.CheckConstraint(
            (
                "status IN "
                "('incomplete','trialing','active','past_due'"
                ",'paused','pending_cancellation','cancelled'"
                ",'expired','suspended')"
            ),
            name="ck_subscriptions_status",
        ),
        Index("ix_subscriptions_billing_account", "billing_account_id"),
        Index("ix_subscriptions_org", "organization_id"),
        Index("ix_subscriptions_status", "status"),
        Index("ix_subscriptions_period", "current_period_end"),
        {"comment": "Active subscriptions linking billing accounts to plans/prices"},
    )

    def __repr__(self) -> str:
        return (
            f"<Subscription id={self.id} org="
            f"{self.organization_id} status={self.status} "
            f"plan={self.plan_id}>"
        )


class SubscriptionItem(Base):
    """Line item within a subscription (for multi-plan subscriptions)."""

    __tablename__ = "subscription_items"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    plan_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | cancelled | pending",
    )

    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    current_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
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
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_subscription_items_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_subscription_items_plan",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_subscription_items_price",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_subscription_items_quantity_positive"),
        sa.CheckConstraint(
            "status IN ('active','cancelled','pending')",
            name="ck_subscription_items_status",
        ),
        Index("ix_subscription_items_subscription", "subscription_id"),
        {"comment": "Line items within a subscription (for multi-plan subscriptions)"},
    )

    def __repr__(self) -> str:
        return (
            f"<SubscriptionItem sub={self.subscription_id} plan={self.plan_id} qty={self.quantity}>"
        )


class SubscriptionHistory(Base):
    """Immutable audit trail of subscription state changes."""

    __tablename__ = "subscription_history"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment=(
            "created | activated | trial_started | "
            "trial_ended | upgraded | downgraded | "
            "renewed | payment_failed | past_due | paused "
            "| resumed | cancelled | reactivated | "
            "suspended | expired | seat_changed | "
            "price_changed"
        ),
    )

    from_status: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    to_status: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    from_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    to_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    from_price_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    to_price_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    from_quantity: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    to_quantity: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    proration_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    proration_credit: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_subscription_history_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_subscription_history_creator",
            ondelete="SET NULL",
        ),
        Index("ix_subscription_history_subscription", "subscription_id"),
        Index("ix_subscription_history_created", "created_at"),
        {"comment": "Immutable audit trail of subscription state changes"},
    )

    def __repr__(self) -> str:
        return f"<SubscriptionHistory sub={self.subscription_id} action={self.action}>"


# =============================================================================
# USAGE METERING
# =============================================================================


class UsageEvent(Base):
    """Raw usage event from a source module."""

    __tablename__ = "usage_events"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    metric_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=1,
    )

    unit: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
    )

    source_module: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    correlation_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    billable: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    price_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            name="fk_usage_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_usage_events_subscription",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_usage_events_price",
            ondelete="SET NULL",
        ),
        UniqueConstraint("idempotency_key", name="uq_usage_events_idempotency"),
        Index("ix_usage_events_org_timestamp", "organization_id", "timestamp"),
        Index("ix_usage_events_subscription", "subscription_id"),
        Index("ix_usage_events_metric", "metric_name"),
        Index("ix_usage_events_billable", "billable"),
        {"comment": "Raw usage events from source modules"},
    )

    def __repr__(self) -> str:
        return (
            f"<UsageEvent org={self.organization_id} metric={self.metric_name} qty={self.quantity}>"
        )


class UsageAggregate(Base):
    """Pre-computed usage aggregate for a billing period."""

    __tablename__ = "usage_aggregates"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    price_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    metric_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    aggregation_period: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="billing_period",
    )

    total_quantity: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    billable_quantity: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    included_units_used: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    overage_units: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    overage_price: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    included_units: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    base_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    overage_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    aggregation_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    last_event_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    is_finalized: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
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
            name="fk_usage_aggregates_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_usage_aggregates_subscription",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_usage_aggregates_price",
            ondelete="SET NULL",
        ),
        UniqueConstraint(
            "organization_id",
            "subscription_id",
            "metric_name",
            "period_start",
            "period_end",
            name="uq_usage_aggregate",
        ),
        Index("ix_usage_aggregates_org_period", "organization_id", "period_start", "period_end"),
        Index("ix_usage_aggregates_subscription", "subscription_id"),
        Index("ix_usage_aggregates_finalized", "is_finalized"),
        {"comment": "Pre-computed usage aggregates for billing periods"},
    )

    def __repr__(self) -> str:
        return (
            f"<UsageAggregate org={self.organization_id} "
            f"metric={self.metric_name} period="
            f"{self.period_start}>"
        )


class Entitlement(Base):
    """Real-time feature/limit entitlement for an organization."""

    __tablename__ = "entitlements"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    feature_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    limit_value: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    current_usage: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="allowed",
    )

    checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            name="fk_entitlements_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_entitlements_subscription",
            ondelete="SET NULL",
        ),
        UniqueConstraint("organization_id", "feature_key", name="uq_entitlement_org_feature"),
        Index("ix_entitlements_org_status", "organization_id", "status"),
        Index("ix_entitlements_subscription", "subscription_id"),
        sa.CheckConstraint(
            "status IN ('allowed','denied','soft_limit_exceeded','hard_limit_exceeded')",
            name="ck_entitlements_status",
        ),
        {"comment": "Real-time feature/limit entitlements for organizations"},
    )

    def __repr__(self) -> str:
        return (
            f"<Entitlement org={self.organization_id} "
            f"feature={self.feature_key} status="
            f"{self.status}>"
        )


class EntitlementCheck(Base):
    """Audit log of entitlement evaluations."""

    __tablename__ = "entitlement_checks"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    feature_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    requested_quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    current_usage: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    limit_value: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    result: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_entitlement_checks_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_entitlement_checks_subscription",
            ondelete="SET NULL",
        ),
        Index("ix_entitlement_checks_org", "organization_id"),
        Index("ix_entitlement_checks_feature", "feature_key"),
        Index("ix_entitlement_checks_checked", "checked_at"),
        sa.CheckConstraint(
            "result IN ('allowed','denied','soft_limit')",
            name="ck_entitlement_checks_result",
        ),
        {"comment": "Audit log of entitlement evaluations"},
    )

    def __repr__(self) -> str:
        return (
            f"<EntitlementCheck org={self.organization_id} "
            f"feature={self.feature_key} result="
            f"{self.result}>"
        )


# =============================================================================
# PAYMENT METHODS & ATTEMPTS
# =============================================================================


class PaymentMethod(Base):
    """Tokenized payment method."""

    __tablename__ = "payment_methods"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    provider_payment_method_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="card | upi | bank_transfer | wallet | netbanking",
    )

    brand: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    last4: Mapped[str | None] = mapped_column(
        String(4),
        nullable=True,
    )

    expiry_month: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    expiry_year: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    bank_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | expired | cancelled | failed",
    )

    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_payment_methods_account",
            ondelete="CASCADE",
        ),
        Index("ix_payment_methods_account", "billing_account_id"),
        Index("ix_payment_methods_default", "billing_account_id", "is_default"),
        sa.CheckConstraint(
            "type IN ('card','upi','bank_transfer','wallet','netbanking')",
            name="ck_payment_methods_type",
        ),
        sa.CheckConstraint(
            "status IN ('active','expired','cancelled','failed')",
            name="ck_payment_methods_status",
        ),
        {"comment": "Tokenized payment methods"},
    )

    def __repr__(self) -> str:
        return (
            f"<PaymentMethod id={self.id} account="
            f"{self.billing_account_id} type={self.type} "
            f"{self.brand} ending in {self.last4}>"
        )


class PaymentAttempt(Base):
    """Record of every payment attempt."""

    __tablename__ = "payment_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    provider_payment_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    provider_transaction_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    provider_payment_method_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="initiated",
        comment=(
            "initiated | pending | authorized | captured "
            "| processing | settled | failed | refunded | "
            "cancelled | disputed"
        ),
    )

    failure_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    failure_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    failure_reason: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        comment=(
            "insufficient_funds | card_expired | "
            "card_declined | processing_error | "
            "fraud_suspected | cancelled_by_customer | "
            "insufficient_permissions | "
            "invalid_payment_method"
        ),
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
    )

    initiated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    authorized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    captured_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    settled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    is_retry: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    parent_attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    retry_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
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
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_payment_attempts_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_payment_attempts_subscription",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_payment_attempts_invoice",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["parent_attempt_id"],
            ["payment_attempts.id"],
            name="fk_payment_attempts_parent",
            ondelete="SET NULL",
        ),
        UniqueConstraint("idempotency_key", name="uq_payment_attempt_idempotency"),
        Index("ix_payment_attempts_account_status", "billing_account_id", "status"),
        sa.CheckConstraint(
            (
                "status IN "
                "('initiated','pending','authorized','capture"
                "d','processing','settled','failed','refunded"
                "','cancelled','disputed')"
            ),
            name="ck_payment_attempts_status",
        ),
        Index("ix_payment_attempts_invoice", "invoice_id"),
        sa.CheckConstraint("retry_number >= 0", name="ck_payment_attempts_retry_nonnegative"),
        Index("ix_payment_attempts_provider", "provider", "provider_payment_id"),
        Index("ix_payment_attempts_status_time", "status", "initiated_at"),
        {"comment": "Record of every payment attempt"},
    )

    def __repr__(self) -> str:
        return (
            f"<PaymentAttempt id={self.id} amount="
            f"{self.amount} {self.currency} status="
            f"{self.status}>"
        )


# =============================================================================
# INVOICING
# =============================================================================


class Invoice(Base):
    """Customer-facing invoice."""

    __tablename__ = "invoices"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    invoice_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    sequence_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="draft",
        comment="draft | open | paid | partially_paid | void | uncollectible | credit_note",
    )

    issue_date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    due_date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    period_start: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    period_end: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    amount_due: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    tax_inclusive: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    tax_rates: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    billing_address_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    pdf_generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    pdf_url: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
    )

    pdf_version: Mapped[int] = mapped_column(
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

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_invoices_billing_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_invoices_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_invoices_subscription",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_invoices_creator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_invoices_currency"),
        sa.CheckConstraint("total_amount >= 0", name="ck_invoices_total_nonnegative"),
        sa.CheckConstraint("amount_due >= 0", name="ck_invoices_due_nonnegative"),
        UniqueConstraint("organization_id", "sequence_number", name="uq_invoice_seq"),
        Index("ix_invoices_billing_account_status", "billing_account_id", "status"),
        Index("ix_invoices_org_status", "organization_id", "status"),
        Index("ix_invoices_due_date", "due_date"),
        Index("ix_invoices_subscription", "subscription_id"),
        Index("ix_invoices_number", "invoice_number"),
        {"comment": "Customer-facing invoices"},
    )

    def __repr__(self) -> str:
        return (
            f"<Invoice {self.invoice_number} org="
            f"{self.organization_id} {self.total_amount} "
            f"{self.currency} {self.status}>"
        )


class InvoiceLine(Base):
    """Line item on an invoice."""

    __tablename__ = "invoice_lines"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    price_version: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    description: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    detail: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=1,
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    discount_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
        default=0,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    tax_type: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    taxable: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    line_subtotal: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_invoice_lines_invoice",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_invoice_lines_price",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["plan_id"],
            ["plans.id"],
            name="fk_invoice_lines_plan",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_invoice_lines_quantity_positive"),
        Index("ix_invoice_lines_invoice", "invoice_id"),
        {"comment": "Line items on an invoice"},
    )

    def __repr__(self) -> str:
        return (
            f"<InvoiceLine invoice={self.invoice_id} "
            f"{self.description} {self.quantity}x"
            f"{self.unit_price}>"
        )


class InvoiceTax(Base):
    """Detailed tax breakdown for invoices."""

    __tablename__ = "invoice_taxes"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    line_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    tax_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="cgst | sgst | igst | vat | gst",
    )

    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    taxable_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    jurisdiction: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    tax_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_invoice_taxes_invoice",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["line_id"],
            ["invoice_lines.id"],
            name="fk_invoice_taxes_line",
            ondelete="SET NULL",
        ),
        Index("ix_invoice_taxes_invoice", "invoice_id"),
        {"comment": "Detailed tax breakdown for invoices"},
    )

    def __repr__(self) -> str:
        return f"<InvoiceTax invoice={self.invoice_id} {self.tax_type} {self.tax_amount}>"


# =============================================================================
# CREDIT NOTES
# =============================================================================


class CreditNote(Base):
    """Credit note (negative invoice) for refunds and adjustments."""

    __tablename__ = "credit_notes"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    credit_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment=(
            "refund | cancellation | proration | dispute "
            "| goodwill | billing_error | "
            "price_adjustment"
        ),
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft",
        comment="draft | issued | applied | voided",
    )

    applied_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    remaining_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    issue_date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    voided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    void_reason: Mapped[str | None] = mapped_column(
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_credit_notes_invoice",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_credit_notes_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_credit_notes_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_credit_notes_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_credit_notes_currency"),
        sa.CheckConstraint("amount > 0", name="ck_credit_notes_amount_positive"),
        UniqueConstraint("credit_number", name="uq_credit_note_number"),
        sa.CheckConstraint(
            (
                "reason IN "
                "('refund','cancellation','proration','disput"
                "e','goodwill','billing_error','price_adjustm"
                "ent')"
            ),
            name="ck_credit_notes_reason",
        ),
        sa.CheckConstraint(
            "status IN ('draft','issued','applied','voided')",
            name="ck_credit_notes_status",
        ),
        UniqueConstraint("credit_number", name="uq_credit_note_number"),
        Index("ix_credit_notes_invoice", "invoice_id"),
        Index("ix_credit_notes_status", "status"),
        {"comment": "Credit notes for refunds and adjustments"},
    )

    def __repr__(self) -> str:
        return (
            f"<CreditNote {self.credit_number} {self.total_amount} {self.currency} {self.status}>"
        )


class CreditNoteApplication(Base):
    """Tracks which invoices a credit note was applied to."""

    __tablename__ = "credit_note_applications"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    credit_note_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    amount_applied: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["credit_note_id"],
            ["credit_notes.id"],
            name="fk_cn_applications_credit_note",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_cn_applications_invoice",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("credit_note_id", "invoice_id", name="uq_credit_note_application"),
        {"comment": "Tracks which invoices a credit note was applied to"},
    )

    def __repr__(self) -> str:
        return (
            f"<CreditNoteApplication cn="
            f"{self.credit_note_id} inv={self.invoice_id} "
            f"amount={self.amount_applied}>"
        )


# =============================================================================
# PAYMENTS
# =============================================================================


class Refund(Base):
    """Refund record."""

    __tablename__ = "refunds"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    payment_attempt_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    credit_note_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment=(
            "customer_request | duplicate_charge | "
            "fraudulent | service_not_delivered | "
            "billing_error | goodwill"
        ),
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    provider_refund_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending | processing | succeeded | failed | cancelled",
    )

    failure_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    initiated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["payment_attempt_id"],
            ["payment_attempts.id"],
            name="fk_refunds_payment_attempt",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_refunds_invoice",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["credit_note_id"],
            ["credit_notes.id"],
            name="fk_refunds_credit_note",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_refunds_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_refunds_currency"),
        sa.CheckConstraint("amount > 0", name="ck_refunds_amount_positive"),
        sa.CheckConstraint(
            (
                "reason IN "
                "('customer_request','duplicate_charge','frau"
                "dulent','service_not_delivered','billing_err"
                "or','goodwill')"
            ),
            name="ck_refunds_reason",
        ),
        sa.CheckConstraint(
            "status IN ('pending','processing','succeeded','failed','cancelled')",
            name="ck_refunds_status",
        ),
        Index("ix_refunds_payment_attempt", "payment_attempt_id"),
        Index("ix_refunds_invoice", "invoice_id"),
        Index("ix_refunds_status", "status"),
        {"comment": "Refund records"},
    )

    def __repr__(self) -> str:
        return f"<Refund id={self.id} amount={self.amount} {self.currency} status={self.status}>"


# =============================================================================
# FINANCIAL LEDGER
# =============================================================================


class BillingLedger(Base):
    """Immutable financial transaction ledger."""

    __tablename__ = "billing_ledger"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    entry_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment=(
            "invoice_issued | payment_received | "
            "payment_failed | refund_issued | "
            "credit_note_issued | adjustment | "
            "proration_charge | proration_credit | "
            "write_off"
        ),
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    direction: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="debit | credit",
    )

    reference_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    reference_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="invoice | payment | refund | credit_note | adjustment",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    balance_after: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_billing_ledger_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_billing_ledger_creator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_ledger_currency"),
        sa.CheckConstraint("amount > 0", name="ck_ledger_amount_positive"),
        sa.CheckConstraint(
            "direction IN ('debit','credit')",
            name="ck_ledger_direction",
        ),
        sa.CheckConstraint(
            (
                "entry_type IN "
                "('invoice_issued','payment_received','paymen"
                "t_failed','refund_issued','credit_note_issue"
                "d','adjustment','proration_charge','proratio"
                "n_credit','write_off')"
            ),
            name="ck_ledger_entry_type",
        ),
        sa.CheckConstraint(
            "direction IN ('debit','credit')",
            name="ck_ledger_direction",
        ),
        Index("ix_ledger_org_date", "organization_id", "created_at"),
        Index("ix_ledger_reference", "reference_id", "reference_type"),
        {"comment": "Immutable financial transaction ledger (append-only)"},
    )

    def __repr__(self) -> str:
        return (
            f"<BillingLedger org={self.organization_id} "
            f"{self.entry_type} {self.amount} "
            f"{self.currency}>"
        )


# =============================================================================
# DUNNING
# =============================================================================


class DunningPolicy(Base):
    """Configurable dunning workflow."""

    __tablename__ = "dunning_policies"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    grace_period_days: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=7,
    )

    retry_schedule: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="[{day: 1, action: 'retry'}, ...]",
    )

    max_retries: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    escalation_action: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="suspend",
        comment="suspend | cancel | notify_admin",
    )

    escalation_after_retries: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=3,
    )

    notification_template: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    notify_customer: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    notify_admin: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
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
        sa.CheckConstraint("grace_period_days >= 0", name="ck_dunning_grace_positive"),
        sa.CheckConstraint("max_retries >= 0", name="ck_dunning_max_retries_positive"),
        sa.CheckConstraint(
            "escalation_action IN ('suspend','cancel','notify_admin')",
            name="ck_dunning_escalation",
        ),
        sa.CheckConstraint("max_retries >= 0", name="ck_dunning_max_retries"),
        Index("ix_dunning_policies_default", "is_default"),
        {"comment": "Configurable dunning workflow policies"},
    )

    def __repr__(self) -> str:
        return (
            f"<DunningPolicy {self.name} grace="
            f"{self.grace_period_days}d retries="
            f"{self.max_retries}>"
        )


class DunningEvent(Base):
    """Dunning event for a subscription."""

    __tablename__ = "dunning_events"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    policy_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="scheduled",
        comment="scheduled | sent | payment_received | failed | escalated | resolved | exhausted",
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    payment_attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_dunning_events_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["policy_id"],
            ["dunning_policies.id"],
            name="fk_dunning_events_policy",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            (
                "status IN "
                "('scheduled','sent','payment_received','fail"
                "ed','escalated','resolved','exhausted')"
            ),
            name="ck_dunning_events_status",
        ),
        Index("ix_dunning_events_subscription", "subscription_id"),
        sa.CheckConstraint(
            (
                "status IN "
                "('scheduled','sent','payment_received','fail"
                "ed','escalated','resolved','exhausted')"
            ),
            name="ck_dunning_events_status",
        ),
        Index("ix_dunning_events_status_time", "status", "scheduled_at"),
        Index("ix_dunning_events_next_retry", "next_retry_at"),
        {"comment": "Dunning events for subscriptions"},
    )

    def __repr__(self) -> str:
        return (
            f"<DunningEvent sub={self.subscription_id} "
            f"attempt={self.attempt_number} status="
            f"{self.status}>"
        )


# =============================================================================
# CREDIT NOTES
# =============================================================================


class TaxConfiguration(Base):
    """Organization tax configuration and GST details."""

    __tablename__ = "tax_configurations"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
        unique=True,
    )

    tax_inclusive: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    default_tax_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    default_tax_code: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    tax_jurisdiction: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="india",
    )

    gstin: Mapped[str | None] = mapped_column(
        String(15),
        nullable=True,
    )

    gstin_verified: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    gstin_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    pan: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    tax_exempt: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    tax_exempt_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    tax_exempt_certificate: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    tax_exempt_expires: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    place_of_supply: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    is_sez: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    sez_zone: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    is_export_oriented: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    default_hsn_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    default_sac_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    custom_tax_rates: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_tax_config_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_tax_config_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "gstin IS NULL OR gstin ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$'",
            name="ck_tax_config_gstin_format",
        ),
        {"comment": "Organization tax configuration and GST details"},
    )

    def __repr__(self) -> str:
        return (
            f"<TaxConfig org={self.organization_id} "
            f"jurisdiction={self.tax_jurisdiction} gstin="
            f"{self.gstin}>"
        )


# =============================================================================
# COUPONS & DISCOUNTS
# =============================================================================


class Coupon(Base):
    """Promotional coupons and discount codes."""

    __tablename__ = "coupons"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    discount_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="percentage | fixed_amount | free_trial_extension",
    )

    discount_value: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    duration: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="once | repeating | forever",
    )

    duration_months: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    max_redemptions: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    redemption_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    applies_to: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="all_plans | specific_plans | all_products",
    )

    plan_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    first_payment_only: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    minimum_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_coupons_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("discount_value > 0", name="ck_coupons_discount_positive"),
        sa.CheckConstraint(
            "discount_type IN ('percentage','fixed_amount','free_trial_extension')",
            name="ck_coupons_type",
        ),
        sa.CheckConstraint(
            "duration IN ('once','repeating','forever')",
            name="ck_coupons_duration",
        ),
        sa.CheckConstraint(
            "applies_to IN ('all_plans','specific_plans','all_products')",
            name="ck_coupons_applies_to",
        ),
        Index("ix_coupons_code", "code"),
        sa.CheckConstraint(
            "valid_until IS NULL OR valid_until > valid_from", name="ck_coupons_dates"
        ),
        Index("ix_coupons_active_dates", "is_active", "valid_from", "valid_until"),
        {"comment": "Promotional coupons and discount codes"},
    )

    def __repr__(self) -> str:
        return (
            f"<Coupon {self.code} {self.discount_type} {self.discount_value} {self.currency or ''}>"
        )


class CouponRedemption(Base):
    """Tracks coupon redemptions per subscription."""

    __tablename__ = "coupon_redemptions"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    coupon_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    redeemed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["coupon_id"],
            ["coupons.id"],
            name="fk_coupon_redemptions_coupon",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_coupon_redemptions_subscription",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_coupon_redemptions_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_coupon_redemptions_invoice",
            ondelete="SET NULL",
        ),
        Index("ix_coupon_redemptions_coupon", "coupon_id"),
        Index("ix_coupon_redemptions_subscription", "subscription_id"),
        {"comment": "Tracks coupon redemptions per subscription"},
    )

    def __repr__(self) -> str:
        return (
            f"<CouponRedemption coupon={self.coupon_id} sub="
            f"{self.subscription_id} amount="
            f"{self.discount_amount}>"
        )


class Discount(Base):
    """Applied discounts on subscriptions."""

    __tablename__ = "discounts"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    coupon_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    discount_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="percentage | fixed_amount | free_trial_extension",
    )

    discount_value: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    duration: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="once | repeating | forever",
    )

    duration_months: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    remaining_months: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    start_date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    end_date: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_discounts_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["coupon_id"],
            ["coupons.id"],
            name="fk_discounts_coupon",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "discount_type IN ('percentage','fixed_amount','free_trial_extension')",
            name="ck_discounts_type",
        ),
        sa.CheckConstraint(
            "duration IN ('once','repeating','forever')",
            name="ck_discounts_duration",
        ),
        sa.CheckConstraint("discount_value > 0", name="ck_discounts_value_positive"),
        Index("ix_discounts_subscription", "subscription_id"),
        sa.CheckConstraint(
            "duration IN ('once','repeating','forever')",
            name="ck_discounts_duration",
        ),
        Index("ix_discounts_active", "is_active", "start_date", "end_date"),
        {"comment": "Applied discounts on subscriptions"},
    )

    def __repr__(self) -> str:
        return (
            f"<Discount sub={self.subscription_id} type="
            f"{self.discount_type} value="
            f"{self.discount_value}>"
        )


# =============================================================================
# ADDONS
# =============================================================================


class Addon(Base):
    """Billable add-on modules."""

    __tablename__ = "addons"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    compatible_plans: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            ["price_id"],
            ["prices.id"],
            name="fk_addons_price",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("is_active IN (true, false)", name="ck_addons_active"),
        Index("ix_addons_key", "key"),
        Index("ix_addons_active", "is_active"),
        {"comment": "Billable add-on modules"},
    )

    def __repr__(self) -> str:
        return f"<Addon {self.key} {self.name}>"


class SubscriptionAddon(Base):
    """Add-on subscriptions attached to main subscriptions."""

    __tablename__ = "subscription_addons"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    addon_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    price_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        comment="active | cancelled | pending",
    )

    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    current_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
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
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_sub_addons_subscription",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["addon_id"],
            ["addons.id"],
            name="fk_sub_addons_addon",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["price_id"],
            ["prices.id"],
            name="fk_sub_addons_price",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("subscription_id", "addon_id", name="uq_subscription_addon"),
        sa.CheckConstraint("quantity > 0", name="ck_sub_addons_quantity_positive"),
        sa.CheckConstraint(
            "status IN ('active','cancelled','pending')",
            name="ck_sub_addons_status",
        ),
        Index("ix_subscription_addons_subscription", "subscription_id"),
        Index("ix_subscription_addons_status", "status"),
        {"comment": "Add-on subscriptions attached to main subscriptions"},
    )

    def __repr__(self) -> str:
        return (
            f"<SubscriptionAddon sub={self.subscription_id} "
            f"addon={self.addon_id} qty={self.quantity}>"
        )


# =============================================================================
# BILLING ADJUSTMENTS
# =============================================================================


class BillingAdjustment(Base):
    """Manual billing adjustments by administrators."""

    __tablename__ = "billing_adjustments"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    billing_account_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    adjustment_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="credit | charge | waiver | write_off",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        comment="pending | approved | applied | rejected | cancelled",
    )

    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    applied_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    applied_to_invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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

    created_by: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_billing_adjustments_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["billing_account_id"],
            ["billing_accounts.id"],
            name="fk_billing_adjustments_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_billing_adjustments_subscription",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["invoices.id"],
            name="fk_billing_adjustments_invoice",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name="fk_billing_adjustments_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["applied_to_invoice_id"],
            ["invoices.id"],
            name="fk_billing_adjustments_applied_invoice",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_billing_adjustments_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_billing_adjustments_currency"),
        sa.CheckConstraint("amount != 0", name="ck_billing_adjustments_amount_nonzero"),
        sa.CheckConstraint(
            "adjustment_type IN ('credit','charge','waiver','write_off')",
            name="ck_billing_adjustments_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','applied','rejected','cancelled')",
            name="ck_billing_adjustments_status",
        ),
        Index("ix_billing_adjustments_org", "organization_id"),
        sa.CheckConstraint(
            "adjustment_type IN ('credit','charge','waiver','write_off')",
            name="ck_billing_adjustments_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending','approved','applied','rejected','cancelled')",
            name="ck_billing_adjustments_status",
        ),
        Index("ix_billing_adjustments_status", "status"),
        {"comment": "Manual billing adjustments by administrators"},
    )

    def __repr__(self) -> str:
        return (
            f"<BillingAdjustment org={self.organization_id} "
            f"type={self.adjustment_type} amount="
            f"{self.amount} {self.currency}>"
        )


# =============================================================================
# REVENUE ANALYTICS
# =============================================================================


class RevenueSnapshot(Base):
    """Daily revenue snapshot for analytics."""

    __tablename__ = "revenue_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    snapshot_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="daily",
        comment="daily | weekly | monthly",
    )

    # MRR Components
    mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    arr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    new_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    expansion_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    contraction_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    churned_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    reactivation_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    proration_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    # Subscription Counts
    active_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    trialing_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    past_due_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    paused_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    pending_cancellation_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    cancelled_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    expired_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Counts
    new_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    churned_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    reactivated_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    upgraded_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    downgraded_subscriptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Revenue
    gross_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    net_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    refunded_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    recognized_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    deferred_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    # Usage Revenue
    usage_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    overage_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    subscription_revenue: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    # Averages
    arpu: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    arpa: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    ltv_estimate: Mapped[Decimal | None] = mapped_column(
        Numeric(19, 4),
        nullable=True,
    )

    # Churn Metrics
    logo_churn_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    revenue_churn_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    net_revenue_retention: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    gross_revenue_retention: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    # Payment Recovery
    payment_recovery_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    recovered_mrr: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    # Outstanding
    outstanding_receivables: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
    )

    overdue_receivables: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
        default=0,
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
            name="fk_revenue_snapshots_org",
            ondelete="CASCADE",
        ),
        UniqueConstraint("organization_id", "date", name="uq_revenue_snapshot_org_date"),
        sa.CheckConstraint("date IS NOT NULL", name="ck_revenue_snapshots_date"),
        Index("ix_revenue_snapshots_date", "date"),
        Index("ix_revenue_snapshots_org_date", "organization_id", "date"),
        {"comment": "Daily revenue snapshots for analytics and reporting"},
    )

    def __repr__(self) -> str:
        return f"<RevenueSnapshot org={self.organization_id} date={self.date} mrr={self.mrr}>"


class MRRMovement(Base):
    """Individual MRR change events for audit trail."""

    __tablename__ = "mrr_movements"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    movement_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="new_business | expansion | contraction | churn | reactivation | proration",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    mrr_before: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    mrr_after: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            name="fk_mrr_movements_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_mrr_movements_subscription",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            (
                "movement_type IN "
                "('new_business','expansion','contraction','c"
                "hurn','reactivation','proration')"
            ),
            name="ck_mrr_movements_type",
        ),
        Index("ix_mrr_movements_org_date", "organization_id", "date"),
        Index("ix_mrr_movements_subscription", "subscription_id"),
        Index("ix_mrr_movements_type", "movement_type"),
        {"comment": "Individual MRR change events for audit trail"},
    )

    def __repr__(self) -> str:
        return (
            f"<MRRMovement org={self.organization_id} type="
            f"{self.movement_type} amount={self.amount}>"
        )


class ChurnEvent(Base):
    """Churn event tracking for analysis."""

    __tablename__ = "churn_events"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    churn_date: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    churn_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="voluntary | involuntary | downgrade | non_renewal",
    )

    mrr_lost: Mapped[Decimal] = mapped_column(
        Numeric(19, 4),
        nullable=False,
    )

    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    feedback: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    win_back_attempted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    win_back_successful: Mapped[bool | None] = mapped_column(
        Boolean(),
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
            name="fk_churn_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["subscription_id"],
            ["subscriptions.id"],
            name="fk_churn_events_subscription",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "churn_type IN ('voluntary','involuntary','downgrade','non_renewal')",
            name="ck_churn_events_type",
        ),
        Index("ix_churn_events_org_date", "organization_id", "churn_date"),
        Index("ix_churn_events_type", "churn_type"),
        {"comment": "Churn event tracking for analysis"},
    )

    def __repr__(self) -> str:
        return (
            f"<ChurnEvent org={self.organization_id} type="
            f"{self.churn_type} mrr_lost={self.mrr_lost}>"
        )


# =============================================================================
# TAX RATES & JURISDICTIONS
# =============================================================================


class TaxRate(Base):
    """Jurisdiction-specific tax rates."""

    __tablename__ = "tax_rates"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    jurisdiction: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    tax_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    hsn_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    sac_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    applicable_from: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    applicable_to: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
        sa.CheckConstraint("rate >= 0 AND rate <= 1", name="ck_tax_rates_rate_valid"),
        Index("ix_tax_rates_jurisdiction_type", "jurisdiction", "tax_type"),
        Index("ix_tax_rates_active", "is_active", "applicable_from", "applicable_to"),
        {"comment": "Tax rates by jurisdiction and type"},
    )

    def __repr__(self) -> str:
        return f"<TaxRate {self.jurisdiction} {self.tax_type} {self.rate}>"


class TaxJurisdiction(Base):
    """Tax jurisdictions (states/regions) for place-of-supply determination."""

    __tablename__ = "tax_jurisdictions"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    jurisdiction: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    code: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    country_code: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
        default="IN",
    )

    state_code: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    gst_state_code: Mapped[str | None] = mapped_column(
        String(2),
        nullable=True,
    )

    is_union_territory: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    is_sez: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
        UniqueConstraint("jurisdiction", "code", name="uq_tax_jurisdiction_code"),
        {"comment": "Tax jurisdictions (states/regions) for place-of-supply determination"},
    )

    def __repr__(self) -> str:
        return f"<TaxJurisdiction {self.jurisdiction} {self.code}>"


class GSTSupplyType(Base):
    """GST supply type definitions with rates."""

    __tablename__ = "gst_supply_types"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    supply_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    default_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
    )

    cgst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    sgst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    igst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    cgst_rate_reverse: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    sgst_rate_reverse: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    igst_rate_reverse: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4),
        nullable=True,
    )

    hsn_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    sac_code: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
        sa.CheckConstraint(
            "default_rate >= 0 AND default_rate <= 1", name="ck_gst_supply_rate_valid"
        ),
        {"comment": "GST supply type definitions with rates"},
    )

    def __repr__(self) -> str:
        return f"<GSTSupplyType {self.supply_type} {self.default_rate}>"


class TaxExemption(Base):
    """Tax exemption certificates and statuses."""

    __tablename__ = "tax_exemptions"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=False,
    )

    exemption_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    certificate_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    certificate_expiry: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    authority: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    applicable_from: Mapped[date] = mapped_column(
        Date(),
        nullable=False,
    )

    applicable_to: Mapped[date | None] = mapped_column(
        Date(),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    meta_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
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
            name="fk_tax_exemptions_org",
            ondelete="CASCADE",
        ),
        Index("ix_tax_exemptions_org_active", "organization_id", "is_active"),
        {"comment": "Tax exemption certificates and statuses"},
    )

    def __repr__(self) -> str:
        return f"<TaxExemption org={self.organization_id} type={self.exemption_type}>"


# =============================================================================
# DOMAIN EXPORTS
# =============================================================================

__all__ = [
    # Products & Plans
    "Product",
    "Plan",
    "PlanFeature",
    "PlanLimit",
    "Price",
    "PriceTier",
    "PriceVersion",
    # Billing Accounts & Subscriptions
    "BillingAccount",
    "Subscription",
    "SubscriptionItem",
    "SubscriptionHistory",
    # Payment Methods & Attempts
    "PaymentMethod",
    "PaymentAttempt",
    # Invoicing
    "Invoice",
    "InvoiceLine",
    "InvoiceTax",
    "CreditNote",
    "CreditNoteApplication",
    # Payments
    "PaymentMethod",
    "PaymentAttempt",
    "Refund",
    # Financial Ledger
    "BillingLedger",
    # Dunning
    "DunningPolicy",
    "DunningEvent",
    # Credit Notes
    "CreditNote",
    "CreditNoteApplication",
    # Tax
    "TaxConfiguration",
    # Coupons & Discounts
    "Coupon",
    "CouponRedemption",
    "Discount",
    # Addons
    "Addon",
    "SubscriptionAddon",
    # Adjustments
    "BillingAdjustment",
    # Revenue Analytics
    "RevenueSnapshot",
    "MRRMovement",
    "ChurnEvent",
]


# Type aliases for common patterns
Money = Decimal
Currency = str
Percentage = Decimal


class BillingWebhookEvent(Base):
    """Immutable record of processed payment provider webhooks for idempotency."""

    __tablename__ = "billing_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    event_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    processing_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="processed",
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_billing_webhook_event_provider_event"),
        Index("ix_billing_webhook_events_provider", "provider"),
        Index("ix_billing_webhook_events_event_id", "event_id"),
        Index("ix_billing_webhook_events_processed", "processed_at"),
        {"comment": "Immutable record of processed payment provider webhooks"},
    )

    def __repr__(self) -> str:
        return f"<BillingWebhookEvent provider={self.provider} event_id={self.event_id}>"
