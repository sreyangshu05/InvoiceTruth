# P19-002 — SaaS Billing Domain Model & Architecture

**Date:** December 17, 2026  
**Phase:** 19 - Billing & Subscription Management  
**Prompt:** P19-002

---

## 1. Domain Model Overview

### 1.1 Core Entities & Relationships

```
┌─────────────────────────────────────────────────────────────────────────────────────────────┐
│                              BILLING DOMAIN MODEL                                           │
├─────────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                             │
│  ORGANIZATION (Tenant)                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ id (PK)                                                                            │   │
│  │ name, slug, status                                                                 │   │
│  │ billing_email, billing_address, tax_id, currency, timezone                         │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                    │                                                                      │
│                    │ 1:N                                                                 │
│                    ▼                                                                      │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ BILLING ACCOUNT                                                                       │   │
│  │ id (PK)                                                                            │   │
│  │ organization_id (FK)                                                                 │   │
│  │ legal_name, billing_address, tax_id, tax_config, default_currency                  │   │
│  │ payment_method_token, payment_provider, status                                     │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                    │                                                                      │
│         ┌──────────┴──────────┐                                                            │
│         ▼                     ▼                                                            │
│  ┌─────────────────┐   ┌─────────────────┐                                                │
│  │  SUBSCRIPTION   │   │  INVOICE        │                                                │
│  │ id (PK)         │   │ id (PK)         │                                                │
│  │ billing_account │   │ billing_account │                                                │
│  │ status          │   │ subscription_id │                                                │
│  │ current_period_ │   │ period_start/end│                                                │
│  │   start/end     │   │ subtotal, tax,  │                                                │
│  │ trial_end       │   │   total, paid   │                                                │
│  │ cancel_at_end   │   │ status          │                                                │
│  │ trial_used      │   │ due_date        │                                                │
│  │ metadata        │   │ paid_at         │                                                │
│  └────────┬────────┘   └────────┬────────┘                                                │
│           │                     │                                                           │
│           │ 1:N                 │ 1:N                                                         │
│           ▼                     ▼                                                           │
│  ┌─────────────────┐   ┌─────────────────┐                                                │
│  │ SUBSCRIPTION    │   │ INVOICE LINE    │                                                │
│  │ ITEM            │   │ id (PK)         │                                                │
│  │ id (PK)         │   │ invoice_id (FK) │                                                │
│  │ subscription_id │   │ price_id (FK)   │                                                │
│  │ plan_id (FK)    │   │ quantity        │                                                │
│  │ price_id (FK)   │   │ unit_price      │                                                │
│  │ quantity        │   │ discount_amount │                                                │
│  │ status          │   │ tax_amount      │                                                │
│  │ current_period_ │   │ total_amount    │                                                │
│  │   start/end     │   │ description     │                                                │
│  └─────────────────┘   └─────────────────┘                                                │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ PRODUCT & PRICING HIERARCHY                                                          │   │
│  │                                                                                       │   │
│  │  PRODUCT                                                                      1:N    │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐   │   │
│  │ │ id (PK), name, description, type (saas, usage, feature), status             │   │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘   │   │
│  │           │                                                                         │   │
│  │           ▼ 1:N                                                                     │   │
│  │  PLAN                                                              N:M             │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐   │   │
│  │ │ id (PK), product_id (FK), name, description, interval, interval_count,      │   │   │
│  │ │ trial_days, features (JSON), limits (JSON), status, version                 │   │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘   │   │
│  │           │                                                                         │   │
│  │           ▼ 1:N                                                                     │   │
│  │  PRICE                                                                             │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐   │   │
│  │ │ id (PK), plan_id (FK), currency, amount, billing_interval, interval_count,   │   │   │
│  │ │ type (recurring, usage, one_time), billing_scheme (per_seat, tiered, etc.),  │   │   │
│  │ │ tiers (JSON), usage_type, usage_unit, included_units, overage_price,         │   │   │
│  │ │ effective_from, effective_to, version, status, tax_behavior                  │   │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘   │   │
│  │           │                                                                         │   │
│  │           ▼ 1:N (versioning)                                                        │   │
│  │  PRICE VERSION (immutable history)                                                  │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐   │   │
│  │ │ id (PK), price_id (FK), version, amount, currency, tiers, effective_from,    │   │   │
│  │ │ created_by, created_at                                                        │   │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ USAGE METERING & ENTITLEMENTS                                                         │   │
│  │                                                                                       │   │
│  │  USAGE EVENT                                              1:N                        │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), organization_id (FK), event_type, metric_name, quantity,            │     │   │
│  │ │ unit, timestamp, idempotency_key, source_module, correlation_id,             │     │   │
│  │ │ subscription_id, billable, metadata (JSON)                                    │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │           │                                                                           │   │
│  │           ▼ 1:N (aggregation)                                                         │   │
│  │  USAGE AGGREGATE                                                                      │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), organization_id (FK), subscription_id, metric_name, period_start,    │     │   │
│  │ │ period_end, quantity, billable_quantity, aggregation_version                 │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │           │                                                                           │   │
│  │           ▼ 1:N                                                                       │   │
│  │  ENTITLEMENT CHECK (real-time enforcement)                                            │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), organization_id, subscription_id, feature_key, limit,               │     │   │
│  │ │ current_usage, status (allowed/denied/soft_limit), checked_at, metadata      │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ PAYMENTS & FINANCIAL LEDGER                                                             │   │
│  │                                                                                       │   │
│  │  PAYMENT METHOD                                        1:N                            │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), billing_account_id (FK), provider, provider_payment_method_id,      │     │   │
│  │ │ type (card, upi, bank), brand, last4, expiry, is_default, status             │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │                                                                                       │   │
│  │  PAYMENT ATTEMPT                                          1:N                        │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), billing_account_id, subscription_id, invoice_id, amount,            │     │   │
│  │ │ currency, provider, provider_payment_id, provider_transaction_id,            │     │   │
│  │ │ status (initiated, authorized, captured, failed, refunded),                  │     │   │
│  │ │ failure_reason, initiated_at, completed_at, idempotency_key                  │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │                                                                                       │   │
│  │  REFUND / CREDIT NOTE                                      1:N                       │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), invoice_id, payment_attempt_id, amount, currency, reason,          │     │   │
│  │ │ status (pending, processed, failed), processed_at, processed_by              │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │                                                                                       │   │
│  │  BILLING LEDGER ENTRY (append-only, immutable)                                        │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), organization_id, entry_type (invoice, payment, refund, credit,      │     │   │
│  │ │ adjustment), amount, currency, direction (debit/credit), reference_id,        │     │   │
│  │ │ reference_type, description, balance_after, created_at, created_by            │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────────────────────┐   │
│  │ DUNNING & LIFECYCLE                                                                   │   │
│  │                                                                                       │   │
│  │  DUNNING POLICY                                                                       │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), name, grace_period_days, retry_schedule (JSON), max_retries,        │     │   │
│  │ │ escalation_action (suspend, cancel), notification_template, is_default       │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  │                                                                                       │   │
│  │  DUNNING EVENT                                                                          │   │
│  │ ┌─────────────────────────────────────────────────────────────────────────────┐     │   │
│  │ │ id (PK), subscription_id, policy_id, attempt_number, scheduled_at,           │     │   │
│  │ │ status (scheduled, sent, payment_received, failed, escalated, resolved),     │     │   │
│  │ │ next_retry_at, payment_attempt_id, metadata                                  │     │   │
│  │ └─────────────────────────────────────────────────────────────────────────────┘     │   │
│  └─────────────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                             │
└─────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Entity Definitions

### 2.1 Core Billing Entities

#### Organization (Tenant)
```python
class Organization(Base):
    """Root tenant entity - extends existing Organization model"""
    id: UUID (PK)
    name: str
    slug: str
    status: Enum(active, suspended, restricted, closing, archived)
    country: str (ISO 3166-1 alpha-2)
    timezone: str (IANA)
    default_currency: str (ISO 4217)
    
    # Billing-specific
    billing_email: str | None
    billing_address: JSONB | None  # {line1, line2, city, state, postal_code, country}
    tax_id: str | None             # GSTIN, VAT, etc.
    tax_config: JSONB | None       # {tax_inclusive, default_tax_rate, exempt}
    default_payment_method_id: UUID | None
```

#### Billing Account
```python
class BillingAccount(Base):
    """Customer billing identity - one per organization"""
    id: UUID (PK)
    organization_id: UUID (FK, unique)  # One billing account per org
    
    # Legal entity
    legal_name: str
    billing_address: JSONB              # {line1, line2, city, state, postal_code, country}
    tax_id: str | None                  # GSTIN, VAT, EIN, etc.
    tax_config: JSONB                   # {tax_inclusive: bool, default_tax_rate: Decimal, exempt: bool}
    
    # Payment
    default_currency: str (ISO 4217)    # e.g., "INR", "USD"
    payment_provider: str | None        # "razorpay", "stripe", etc.
    provider_customer_id: str | None    # Provider's customer ID
    payment_method_token: str | None    # Tokenized default payment method
    
    # Status
    status: Enum(active, suspended, closed)
    created_at, updated_at: DateTime(timezone=True)
```

#### Product
```python
class Product(Base):
    """Sellable product (SaaS, usage-based, feature add-on)"""
    id: UUID (PK)
    name: str                           # e.g., "InvoiceTruth Core", "OCR Add-on"
    description: str | None
    type: Enum(saas, usage, feature, addon)
    status: Enum(active, archived, deprecated)
    metadata: JSONB | None              # Extensible attributes
    created_at, updated_at: DateTime
```

#### Plan
```python
class Plan(Base):
    """Subscription plan with features and limits"""
    id: UUID (PK)
    product_id: UUID (FK)
    name: str                           # e.g., "Professional Monthly"
    description: str | None
    interval: Enum(month, year, week, day, custom)
    interval_count: int                 # e.g., 1 for monthly, 12 for annual
    trial_days: int                     # 0 = no trial
    
    # Features & Limits (versioned)
    features: JSONB                     # {"ocr_pages": 1000, "api_calls": 10000, "integrations": 5}
    limits: JSONB                       # {"documents": 5000, "storage_gb": 10, "seats": 10}
    
    # Versioning
    version: int                        # Incremented on changes
    parent_plan_id: UUID | None         # For plan migrations
    
    # Visibility
    is_public: bool                     # Show on pricing page
    sort_order: int
    
    status: Enum(active, inactive, archived)
    created_at, updated_at: DateTime
    created_by: UUID (FK)
```

#### Price
```python
class Price(Base):
    """Price definition for a plan - supports complex pricing models"""
    id: UUID (PK)
    plan_id: UUID (FK)
    
    # Core pricing
    currency: str (ISO 4217)            # "INR", "USD", "EUR"
    amount: Decimal(19, 4)              # Base amount (0 for usage-only)
    
    # Billing cadence
    billing_interval: Enum(month, year, week, day)
    interval_count: int                 # Usually 1
    
    # Pricing model
    type: Enum(recurring, usage, one_time)
    billing_scheme: Enum(per_unit, tiered, volume, graduated, per_seat)
    
    # Tiered/Volume pricing (JSON)
    tiers: JSONB | None                 # [{"up_to": 100, "unit_price": 10}, {"up_to": 1000, "unit_price": 8}]
    
    # Usage-based pricing
    usage_type: Enum(licensed, metered) # licensed = per seat, metered = usage
    usage_unit: str | None              # "seat", "page", "api_call", "gb"
    included_units: int | None          # Units included in base price
    overage_price: Decimal(19, 4) | None # Price per unit over included
    
    # Tax
    tax_behavior: Enum(exclusive, inclusive, unspecified)
    tax_code: str | None                # e.g., "GST_18", "VAT_20"
    
    # Validity
    effective_from: DateTime(timezone=True)
    effective_to: DateTime(timezone=True) | None
    version: int                        # Price version for subscriptions
    
    status: Enum(active, inactive, archived)
    created_at, updated_at: DateTime
    created_by: UUID (FK)
```

#### PriceVersion (Immutable History)
```python
class PriceVersion(Base):
    """Immutable snapshot of price at a point in time"""
    id: UUID (PK)
    price_id: UUID (FK)
    version: int
    
    # Full price snapshot
    currency: str
    amount: Decimal(19, 4)
    billing_interval: str
    interval_count: int
    type: str
    billing_scheme: str
    tiers: JSONB | None
    usage_type: str | None
    usage_unit: str | None
    included_units: int | None
    overage_price: Decimal(19, 4) | None
    tax_behavior: str
    tax_code: str | None
    effective_from: DateTime
    effective_to: DateTime | None
    
    created_at: DateTime
    created_by: UUID (FK)
```

#### Subscription
```python
class Subscription(Base):
    """Active subscription linking billing account to plan/price"""
    id: UUID (PK)
    billing_account_id: UUID (FK)
    organization_id: UUID (FK)          # Denormalized for queries
    
    # Plan/Price
    plan_id: UUID (FK)
    price_id: UUID (FK)                 # Points to specific price version
    price_version: int                  # Locked to price version
    
    # Lifecycle
    status: Enum(
        incomplete,       # Created, awaiting payment
        trialing,         # In trial period
        active,           # Active and paid
        past_due,         # Payment failed, in grace period
        paused,           # Voluntarily paused
        pending_cancellation,  # Cancelled but access continues
        cancelled,        # Fully cancelled
        expired,          # Trial ended without payment
        suspended         # Admin suspended (non-payment)
    )
    
    # Billing period
    current_period_start: DateTime(timezone=True)
    current_period_end: DateTime(timezone=True)
    
    # Trial
    trial_start: DateTime | None
    trial_end: DateTime | None
    trial_used: bool                    # Prevent trial re-use
    
    # Cancellation
    cancel_at_period_end: bool
    cancelled_at: DateTime | None
    cancellation_reason: str | None
    
    # Seats (for per-seat pricing)
    quantity: int                       # Number of seats/units
    
    # Renewal
    cancel_at: DateTime | None          # Scheduled cancellation
    paused_at: DateTime | None
    
    # Metadata
    metadata: JSONB | None              # Custom attributes
    created_at, updated_at: DateTime
    created_by: UUID (FK)
```

#### SubscriptionItem
```python
class SubscriptionItem(Base):
    """Line item within a subscription (for multi-plan subscriptions)"""
    id: UUID (PK)
    subscription_id: UUID (FK)
    plan_id: UUID (FK)
    price_id: UUID (FK)
    price_version: int
    quantity: int
    status: Enum(active, cancelled, pending)
    current_period_start: DateTime
    current_period_end: DateTime
    created_at, updated_at: DateTime
```

#### SubscriptionHistory (Immutable Audit)
```python
class SubscriptionHistory(Base):
    """Immutable record of every subscription state change"""
    id: UUID (PK)
    subscription_id: UUID (FK)
    action: Enum(
        created, activated, trial_started, trial_ended, 
        upgraded, downgraded, renewed, payment_failed,
        past_due, paused, resumed, cancelled, reactivated,
        suspended, expired, seat_changed, price_changed
    )
    from_status: str | None
    to_status: str | None
    from_plan_id: UUID | None
    to_plan_id: UUID | None
    from_price_id: UUID | None
    to_price_id: UUID | None
    from_quantity: int | None
    to_quantity: int | None
    proration_amount: Decimal(19, 4) | None
    proration_credit: Decimal(19, 4) | None
    reason: str | None
    metadata: JSONB | None
    created_at: DateTime
    created_by: UUID | None
```

---

### 2.2 Usage Metering Entities

#### UsageEvent
```python
class UsageEvent(Base):
    """Raw usage event from source modules"""
    id: UUID (PK)
    organization_id: UUID (FK)
    subscription_id: UUID | None (FK)
    
    # Event identity
    event_type: str                     # e.g., "document.uploaded", "ocr.page_processed"
    metric_name: str                    # Normalized metric: "documents", "ocr_pages", "api_calls"
    quantity: Decimal(19, 4)            # Usually 1, but can be fractional (GB, hours)
    unit: str                           # "count", "page", "gb", "hour", "seat"
    
    # Idempotency & provenance
    idempotency_key: str (unique)       # Prevents duplicate ingestion
    source_module: str                  # "documenthub", "truthocr", "paymatch", etc.
    correlation_id: str | None          # Links to originating request
    
    # Timing
    timestamp: DateTime(timezone=True)  # When the event occurred
    received_at: DateTime(timezone=True) # When we received it
    
    # Billability
    billable: bool                      # True if this event counts toward billing
    subscription_id: UUID | None        # Linked subscription at event time
    price_id: UUID | None               # Applicable price at event time
    
    # Additional context
    metadata: JSONB | None              # {document_id, file_size, processing_time_ms}
    created_at: DateTime(timezone=True)
    
    # Indexes
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_usage_event_idempotency"),
        Index("ix_usage_event_org_timestamp", "organization_id", "timestamp"),
        Index("ix_usage_event_subscription", "subscription_id"),
        Index("ix_usage_event_metric", "metric_name"),
    )
```

#### UsageAggregate
```python
class UsageAggregate(Base):
    """Pre-computed usage aggregates for billing periods"""
    id: UUID (PK)
    organization_id: UUID (FK)
    subscription_id: UUID | None (FK)
    price_id: UUID | None (FK)
    
    metric_name: str
    period_start: DateTime(timezone=True)
    period_end: DateTime(timezone=True)
    aggregation_period: Enum(hour, day, month, billing_period)
    
    # Quantities
    total_quantity: Decimal(19, 4)
    billable_quantity: Decimal(19, 4)   # After applying included units
    included_units_used: Decimal(19, 4)
    overage_units: Decimal(19, 4)
    
    # Pricing snapshot
    unit_price: Decimal(19, 4)
    overage_price: Decimal(19, 4) | None
    included_units: int | None
    currency: str
    
    # Calculated amounts
    base_amount: Decimal(19, 4)
    overage_amount: Decimal(19, 4)
    total_amount: Decimal(19, 4)
    
    # Versioning for corrections
    aggregation_version: int
    last_event_timestamp: DateTime | None
    is_finalized: bool
    
    created_at, updated_at: DateTime
    
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "subscription_id", "metric_name", 
            "period_start", "period_end", name="uq_usage_aggregate"
        ),
        Index("ix_usage_aggregate_org_period", "organization_id", "period_start", "period_end"),
    )
```

---

### 2.3 Entitlement Entities

#### Entitlement
```python
class Entitlement(Base):
    """Real-time feature/limit entitlement for an organization"""
    id: UUID (PK)
    organization_id: UUID (FK)
    subscription_id: UUID | None (FK)
    
    feature_key: str                    # "ocr_pages", "api_calls", "documents", "seats"
    limit: int | None                   # None = unlimited
    current_usage: int                  # Current consumption
    status: Enum(allowed, denied, soft_limit_exceeded, hard_limit_exceeded)
    
    # For real-time checks
    checked_at: DateTime(timezone=True)
    metadata: JSONB | None              # {reset_at, warning_threshold}
    
    __table_args__ = (
        UniqueConstraint("organization_id", "feature_key", name="uq_entitlement_org_feature"),
        Index("ix_entitlement_org_status", "organization_id", "status"),
    )
```

#### EntitlementCheck (Audit)
```python
class EntitlementCheck(Base):
    """Audit log of entitlement evaluations"""
    id: UUID (PK)
    organization_id: UUID (FK)
    subscription_id: UUID | None (FK)
    feature_key: str
    requested_quantity: int
    current_usage: int
    limit: int | None
    result: Enum(allowed, denied, soft_limit)
    checked_at: DateTime(timezone=True)
    metadata: JSONB | None
```

---

### 2.4 Invoicing Entities

#### Invoice
```python
class Invoice(Base):
    """Customer-facing invoice"""
    id: UUID (PK)
    billing_account_id: UUID (FK)
    organization_id: UUID (FK)          # Denormalized
    subscription_id: UUID | None (FK)
    
    # Invoice identity
    invoice_number: str (unique)        # Human-readable: INV-2026-000123
    sequence_number: int                # Per-organization sequence
    
    # Status
    status: Enum(
        draft,           # Being composed
        open,            # Issued, awaiting payment
        paid,            # Fully paid
        partially_paid,  # Partial payment received
        void,            # Voided before payment
        uncollectible,   # Written off
        credit_note      # This is a credit note (negative invoice)
    )
    
    # Dates
    issue_date: Date
    due_date: Date
    period_start: Date | None
    period_end: Date | None
    paid_at: DateTime | None
    
    # Currency
    currency: str (ISO 4217)
    
    # Amounts (all Decimal(19,4))
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    amount_due: Decimal               # total - paid
    
    # Tax
    tax_inclusive: bool
    tax_rates: JSONB                  # [{"rate": 0.18, "amount": 180.00, "tax_type": "GST"}]
    
    # Metadata
    billing_address_snapshot: JSONB   # Frozen at issuance
    notes: str | None
    metadata: JSONB | None
    
    # PDF
    pdf_generated_at: DateTime | None
    pdf_url: str | None
    pdf_version: int
    
    created_at, updated_at: DateTime
    created_by: UUID | None
    
    __table_args__ = (
        UniqueConstraint("organization_id", "sequence_number", name="uq_invoice_seq"),
        Index("ix_invoice_org_status", "organization_id", "status"),
        Index("ix_invoice_due_date", "due_date"),
    )
```

#### InvoiceLine
```python
class InvoiceLine(Base):
    """Line item on an invoice"""
    id: UUID (PK)
    invoice_id: UUID (FK)
    
    # Reference
    price_id: UUID | None (FK)
    price_version: int | None
    plan_id: UUID | None (FK)
    
    # Description
    description: str
    detail: JSONB | None              # {metric, period_start, period_end, quantity}
    
    # Pricing
    quantity: Decimal(19, 4)
    unit_price: Decimal(19, 4)
    discount_amount: Decimal(19, 4)   # Line-level discount
    discount_rate: Decimal(5, 4) | None  # Percentage if applicable
    
    # Tax
    tax_rate: Decimal(5, 4)           # e.g., 0.18 for 18%
    tax_amount: Decimal(19, 4)
    tax_type: str | None              # "GST", "VAT", "IGST"
    taxable: bool
    
    # Totals
    line_subtotal: Decimal(19, 4)     # quantity * unit_price - discount
    line_total: Decimal(19, 4)        # line_subtotal + tax
    
    # Ordering
    sort_order: int
    
    __table_args__ = (
        Index("ix_invoice_line_invoice", "invoice_id"),
    )
```

#### CreditNote
```python
class CreditNote(Base):
    """Credit note (negative invoice) for refunds/adjustments"""
    id: UUID (PK)
    invoice_id: UUID (FK)             # Original invoice
    organization_id: UUID (FK)
    billing_account_id: UUID (FK)
    
    credit_number: str (unique)       # CN-2026-000123
    reason: Enum(
        refund, cancellation, proration, dispute, 
        goodwill, billing_error, price_adjustment
    )
    
    # Amounts
    currency: str
    amount: Decimal(19, 4)
    tax_amount: Decimal(19, 4)
    total_amount: Decimal(19, 4)
    
    # Status
    status: Enum(draft, issued, applied, voided)
    applied_amount: Decimal(19, 4)    # Amount applied to invoices
    remaining_amount: Decimal(19, 4)  # Amount still available
    
    issue_date: Date
    applied_at: DateTime | None
    voided_at: DateTime | None
    void_reason: str | None
    
    created_at, updated_at: DateTime
    created_by: UUID (FK)
```

---

### 2.5 Payment Entities

#### PaymentMethod
```python
class PaymentMethod(Base):
    """Tokenized payment method"""
    id: UUID (PK)
    billing_account_id: UUID (FK)
    
    provider: str                     # "razorpay", "stripe", "cashfree"
    provider_payment_method_id: str   # Provider's token ID
    
    type: Enum(card, upi, bank_transfer, wallet, netbanking)
    brand: str | None                 # "Visa", "Mastercard", "Rupay"
    last4: str | None
    expiry_month: int | None
    expiry_year: int | None
    bank_name: str | None
    
    is_default: bool
    status: Enum(active, expired, cancelled, failed)
    
    # Metadata
    provider_metadata: JSONB | None
    created_at, updated_at: DateTime
```

#### PaymentAttempt
```python
class PaymentAttempt(Base):
    """Record of every payment attempt"""
    id: UUID (PK)
    billing_account_id: UUID (FK)
    subscription_id: UUID | None (FK)
    invoice_id: UUID | None (FK)
    
    # Amounts
    amount: Decimal(19, 4)
    currency: str
    
    # Provider
    provider: str
    provider_payment_id: str | None
    provider_transaction_id: str | None
    provider_payment_method_id: str | None
    
    # Status
    status: Enum(
        initiated,      # Created, not yet sent to provider
        pending,        # Sent to provider, awaiting result
        authorized,     # Authorized but not captured
        captured,       # Successfully captured
        processing,     # Processing (async)
        settled,        # Funds settled
        failed,         # Failed
        refunded,       # Refunded
        cancelled,      # Cancelled before capture
        disputed        # Chargeback/dispute
    )
    
    # Failure details
    failure_code: str | None
    failure_message: str | None
    failure_reason: Enum(
        insufficient_funds, card_expired, card_declined, 
        processing_error, fraud_suspected, cancelled_by_customer,
        insufficient_permissions, invalid_payment_method
    ) | None
    
    # Idempotency
    idempotency_key: str (unique)
    
    # Timing
    initiated_at: DateTime(timezone=True)
    authorized_at: DateTime | None
    captured_at: DateTime | None
    settled_at: DateTime | None
    failed_at: DateTime | None
    completed_at: DateTime | None
    
    # Retry
    is_retry: bool
    parent_attempt_id: UUID | None (FK)
    retry_number: int
    
    created_at, updated_at: DateTime
    
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_payment_attempt_idempotency"),
        Index("ix_payment_attempt_account_status", "billing_account_id", "status"),
        Index("ix_payment_attempt_invoice", "invoice_id"),
        Index("ix_payment_attempt_provider", "provider", "provider_payment_id"),
    )
```

#### Refund
```python
class Refund(Base):
    """Refund record"""
    id: UUID (PK)
    payment_attempt_id: UUID (FK)
    invoice_id: UUID | None (FK)
    credit_note_id: UUID | None (FK)
    
    amount: Decimal(19, 4)
    currency: str
    reason: Enum(
        customer_request, duplicate_charge, fraudulent,
        service_not_delivered, billing_error, goodwill
    )
    description: str | None
    
    # Provider
    provider_refund_id: str | None
    
    status: Enum(pending, processing, succeeded, failed, cancelled)
    failure_reason: str | None
    
    # Timing
    initiated_at: DateTime(timezone=True)
    processed_at: DateTime | None
    completed_at: DateTime | None
    
    created_by: UUID (FK)
```

---

### 2.6 Dunning & Financial Ledger

#### DunningPolicy
```python
class DunningPolicy(Base):
    """Configurable dunning workflow"""
    id: UUID (PK)
    name: str
    description: str | None
    
    # Grace period before dunning starts
    grace_period_days: int
    
    # Retry schedule: [{"day": 1, "action": "retry"}, {"day": 3, "action": "retry"}, ...]
    retry_schedule: JSONB               # List of {day, action, notification_template}
    max_retries: int
    
    # Escalation
    escalation_action: Enum(suspend, cancel, notify_admin)
    escalation_after_retries: int
    
    # Notifications
    notification_template: str
    notify_customer: bool
    notify_admin: bool
    
    is_default: bool
    is_active: bool
    created_at, updated_at: DateTime
```

#### DunningEvent
```python
class DunningEvent(Base):
    """Dunning event for a subscription"""
    id: UUID (PK)
    subscription_id: UUID (FK)
    policy_id: UUID (FK)
    
    attempt_number: int                 # 1, 2, 3...
    status: Enum(
        scheduled,      # Waiting for retry time
        sent,           # Notification sent, awaiting payment
        payment_received, # Payment succeeded during dunning
        failed,         # Retry failed
        escalated,      # Moved to next stage
        resolved,       # Subscription recovered
        exhausted       # Max retries reached
    )
    
    scheduled_at: DateTime(timezone=True)
    sent_at: DateTime | None
    next_retry_at: DateTime | None
    
    payment_attempt_id: UUID | None
    metadata: JSONB | None
    
    created_at, updated_at: DateTime
```

#### BillingLedgerEntry (Append-only, Immutable)
```python
class BillingLedgerEntry(Base):
    """Immutable financial transaction ledger"""
    id: UUID (PK)
    organization_id: UUID (FK)
    
    entry_type: Enum(
        invoice_issued, payment_received, payment_failed, 
        refund_issued, credit_note_issued, adjustment, 
        proration_charge, proration_credit, write_off
    )
    
    # Amounts (always positive, direction indicates debit/credit)
    amount: Decimal(19, 4)
    currency: str
    direction: Enum(debit, credit)      # Debit = asset increase / liability decrease
    
    # Reference
    reference_id: UUID                  # invoice_id, payment_attempt_id, etc.
    reference_type: str                 # "invoice", "payment", "refund", "credit_note"
    
    # Description
    description: str
    balance_after: Decimal(19, 4)       # Running balance for this organization
    
    # Metadata
    metadata: JSONB | None
    created_at: DateTime(timezone=True)
    created_by: UUID | None
    
    __table_args__ = (
        Index("ix_ledger_org_date", "organization_id", "created_at"),
        Index("ix_ledger_reference", "reference_id", "reference_type"),
    )
```

---

## 3. Key Relationships Summary

### 3.1 Core Relationships
| Parent | Child | Cardinality | Notes |
|--------|-------|-------------|-------|
| Organization | BillingAccount | 1:1 | One billing account per org |
| BillingAccount | Subscription | 1:N | Multiple subscriptions possible |
| Subscription | SubscriptionItem | 1:N | Multi-plan subscriptions |
| Subscription | Invoice | 1:N | One invoice per period |
| Invoice | InvoiceLine | 1:N | Line items |
| Invoice | CreditNote | 1:N | Refunds/adjustments |
| BillingAccount | PaymentMethod | 1:N | Multiple payment methods |
| PaymentAttempt | Refund | 1:N | Multiple partial refunds |
| Subscription | UsageAggregate | 1:N | Per metric per period |
| Organization | UsageEvent | 1:N | Raw events |
| Organization | Entitlement | 1:N | Per feature |

### 3.2 Critical Foreign Keys
- All tenant-scoped tables have `organization_id` FK
- All billing tables cascade appropriately (CASCADE for children, RESTRICT for parents)
- Immutable tables (History, Ledger, Events) use RESTRICT on parent deletion

---

## 4. Subscription State Machine

### 4.1 Valid Transitions
```
INCOMPLETE ──payment_success──→ ACTIVE
INCOMPLETE ──payment_failed──→ INCOMPLETE (retry)
INCOMPLETE ──trial_start──→ TRIALING

TRIALING ──trial_end+payment──→ ACTIVE
TRIALING ──trial_end+no_payment──→ EXPIRED
TRIALING ──cancel──→ CANCELLED

ACTIVE ──upgrade──→ ACTIVE (immediate/prorated)
ACTIVE ──downgrade──→ ACTIVE (end of period/immediate)
ACTIVE ──payment_failed──→ PAST_DUE
ACTIVE ──cancel_at_period_end──→ PENDING_CANCELLATION
ACTIVE ──immediate_cancel──→ CANCELLED
ACTIVE ──pause──→ PAUSED
ACTIVE ──suspend (admin)──→ SUSPENDED

PAST_DUE ──payment_received──→ ACTIVE
PAST_DUE ──grace_period_end──→ SUSPENDED / CANCELLED (per policy)

PAUSED ──resume──→ ACTIVE
PAUSED ──cancel──→ CANCELLED

PENDING_CANCELLATION ──period_end──→ CANCELLED
PENDING_CANCELLATION ──reactivate──→ ACTIVE

SUSPENDED ──payment_received──→ ACTIVE
SUSPENDED ──admin_unsuspend──→ ACTIVE
SUSPENDED ──cancel──→ CANCELLED

EXPIRED ──reactivate (if allowed)──→ ACTIVE
CANCELLED ──reactivate (if allowed)──→ ACTIVE
```

### 4.2 Transition Rules
| From | To | Trigger | Validation |
|------|-----|---------|------------|
| any | CANCELLED | Customer request | Confirm if active/pending |
| ACTIVE | PAST_DUE | Payment failed | After grace period |
| PAST_DUE | ACTIVE | Payment received | Before suspension |
| PAST_DUE | SUSPENDED | Grace period end | Per dunning policy |
| TRIALING | ACTIVE | Trial end + payment | Auto or manual |
| TRIALING | EXPIRED | Trial end + no payment | Auto |
| ACTIVE | PAUSED | Customer request | Max pause duration |
| PAUSED | ACTIVE | Customer request | - |
| any | SUSPENDED | Admin action | Requires billing_admin |

---

## 5. Pricing Calculations

### 5.1 Recurring Price Calculation
```python
def calculate_recurring_amount(price: Price, quantity: int) -> Decimal:
    """Calculate recurring charge amount"""
    if price.billing_scheme == "per_seat":
        return price.amount * quantity
    elif price.billing_scheme == "tiered":
        return calculate_tiered_amount(price.tiers, quantity)
    elif price.billing_scheme == "volume":
        return calculate_volume_amount(price.tiers, quantity)
    else:  # per_unit
        return price.amount * quantity
```

### 5.2 Usage-Based Calculation
```python
def calculate_usage_amount(
    price: Price, 
    usage_quantity: Decimal, 
    included_units: int
) -> tuple[Decimal, Decimal, Decimal]:
    """Returns (base_amount, overage_amount, total_amount)"""
    billable = max(Decimal(0), usage_quantity - included_units)
    base_amount = price.amount  # Base subscription fee
    overage_amount = billable * price.overage_price if price.overage_price else Decimal(0)
    return base_amount, overage_amount, base_amount + overage_amount
```

### 5.3 Proration Calculation
```python
def calculate_proration(
    old_price: Price, new_price: Price,
    old_quantity: int, new_quantity: int,
    period_start: DateTime, period_end: DateTime,
    change_date: DateTime
) -> tuple[Decimal, Decimal]:
    """Returns (proration_charge, proration_credit)"""
    # Calculate unused portion of old plan
    total_seconds = (period_end - period_start).total_seconds()
    unused_seconds = (period_end - change_date).total_seconds()
    unused_ratio = Decimal(unused_seconds) / Decimal(total_seconds)
    
    old_daily = calculate_recurring_amount(old_price, old_quantity) / total_seconds
    new_daily = calculate_recurring_amount(new_price, new_quantity) / total_seconds
    
    credit = old_daily * unused_seconds * unused_ratio
    charge = new_daily * unused_seconds * unused_ratio
    
    return charge, credit
```

---

## 6. Tax Calculation (India GST)

### 6.1 GST Rules
```python
class GSTCalculator:
    """India GST calculation"""
    
    # GST Rates
    RATES = {
        "goods": Decimal("0.18"),      # 18% standard
        "services": Decimal("0.18"),   # 18% standard
        "exports": Decimal("0.00"),    # Zero-rated
        "exempt": Decimal("0.00"),     # Exempt
    }
    
    def calculate(
        self, 
        amount: Decimal, 
        from_state: str, 
        to_state: str,
        supply_type: str = "services",
        is_export: bool = False
    ) -> tuple[Decimal, Decimal, Decimal]:
        """
        Returns (cgst, sgst, igst) - only one of CGST/SGST or IGST applies
        """
        if is_export:
            return Decimal(0), Decimal(0), Decimal(0)
        
        rate = self.RATES.get(supply_type, Decimal("0.18"))
        tax_amount = amount * rate
        
        if from_state == to_state:
            # Intra-state: CGST + SGST
            cgst = tax_amount / 2
            sgst = tax_amount / 2
            return cgst, sgst, Decimal(0)
        else:
            # Inter-state: IGST
            return Decimal(0), Decimal(0), tax_amount
```

### 6.2 Invoice Tax Breakdown
```json
{
  "tax_inclusive": false,
  "tax_rates": [
    {"rate": 0.18, "amount": 1800.00, "tax_type": "CGST", "state": "MH"},
    {"rate": 0.18, "amount": 1800.00, "tax_type": "SGST", "state": "MH"}
  ],
  "total_tax": 3600.00
}
```

---

## 7. Entitlement Enforcement

### 7.1 Real-time Check
```python
async def check_entitlement(
    organization_id: UUID,
    feature_key: str,
    requested_quantity: int = 1
) -> EntitlementResult:
    """Real-time entitlement check"""
    entitlement = await get_entitlement(organization_id, feature_key)
    
    if entitlement.limit is None:
        return EntitlementResult(allowed=True)
    
    if entitlement.current_usage + requested_quantity <= entitlement.limit:
        return EntitlementResult(allowed=True)
    
    if entitlement.status == "soft_limit_exceeded":
        return EntitlementResult(
            allowed=True, 
            warning="Approaching limit",
            remaining=entitlement.limit - entitlement.current_usage
        )
    
    return EntitlementResult(
        allowed=False,
        reason=f"Limit exceeded: {entitlement.current_usage}/{entitlement.limit}",
        retry_after=None
    )
```

### 7.2 Quota Consumption (Atomic)
```python
async def consume_quota(
    organization_id: UUID,
    feature_key: str,
    quantity: int = 1
) -> bool:
    """Atomically consume quota - returns True if allowed"""
    async with db.transaction():
        entitlement = await db.query(Entitlement).filter(
            Entitlement.organization_id == organization_id,
            Entitlement.feature_key == feature_key
        ).with_for_update().first()
        
        if not entitlement or entitlement.limit is None:
            return True
        
        if entitlement.current_usage + quantity <= entitlement.limit:
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            return True
        
        # Check if soft limit allows overage
        if entitlement.status == "soft_limit_exceeded":
            entitlement.current_usage += quantity
            entitlement.checked_at = datetime.now(UTC)
            return True
        
        return False
```

---

## 7. Revenue Analytics Entities

### 7.1 Revenue Snapshot
```python
class RevenueSnapshot(Base):
    """Daily revenue snapshot for analytics"""
    id: UUID (PK)
    organization_id: UUID | None (FK)  # None = platform-wide
    date: Date (unique per org)
    
    # MRR Components
    mrr: Decimal(19, 4)
    arr: Decimal(19, 4)
    new_mrr: Decimal(19, 4)
    expansion_mrr: Decimal(19, 4)
    contraction_mrr: Decimal(19, 4)
    churned_mrr: Decimal(19, 4)
    reactivation_mrr: Decimal(19, 4)
    
    # Subscription counts
    active_subscriptions: int
    trialing_subscriptions: int
    past_due_subscriptions: int
    cancelled_subscriptions: int
    new_subscriptions: int
    churned_subscriptions: int
    
    # Revenue
    gross_revenue: Decimal(19, 4)
    net_revenue: Decimal(19, 4)
    refunded_revenue: Decimal(19, 4)
    
    # Usage revenue
    usage_revenue: Decimal(19, 4)
    overage_revenue: Decimal(19, 4)
    
    # Average
    arpu: Decimal(19, 4)              # Average revenue per user
    arpa: Decimal(19, 4)              # Average revenue per account
    
    created_at: DateTime
    
    __table_args__ = (
        UniqueConstraint("organization_id", "date", name="uq_revenue_snapshot"),
    )
```

### 7.2 MRR Movement
```python
class MRRMovement(Base):
    """Individual MRR change events for audit trail"""
    id: UUID (PK)
    organization_id: UUID (FK)
    subscription_id: UUID (FK)
    date: Date
    
    movement_type: Enum(
        new_business, expansion, contraction, 
        churn, reactivation, proration
    )
    amount: Decimal(19, 4)
    mrr_before: Decimal(19, 4)
    mrr_after: Decimal(19, 4)
    
    metadata: JSONB | None
    created_at: DateTime
```

---

## 8. Indexing Strategy

### 8.1 Critical Indexes
```sql
-- Subscription queries
CREATE INDEX ix_subscription_account_status ON subscription (billing_account_id, status);
CREATE INDEX ix_subscription_org_period ON subscription (organization_id, current_period_end);

-- Invoice queries
CREATE INDEX ix_invoice_account_status ON invoice (billing_account_id, status);
CREATE INDEX ix_invoice_due_date ON invoice (due_date) WHERE status IN ('open', 'partially_paid');
CREATE INDEX ix_invoice_org_date ON invoice (organization_id, issue_date DESC);

-- Usage queries
CREATE INDEX ix_usage_event_org_metric_time ON usage_event (organization_id, metric_name, timestamp);
CREATE INDEX ix_usage_aggregate_org_period ON usage_aggregate (organization_id, period_start, period_end);

-- Payment queries
CREATE INDEX ix_payment_attempt_account_status ON payment_attempt (billing_account_id, status);
CREATE INDEX ix_payment_attempt_invoice ON payment_attempt (invoice_id);

-- Ledger queries
CREATE INDEX ix_ledger_org_date ON billing_ledger_entry (organization_id, created_at DESC);

-- Entitlement checks
CREATE INDEX ix_entitlement_org_feature ON entitlement (organization_id, feature_key);
```

---

## 9. Migration Strategy

### 9.1 Migration Files (Estimated 5 migrations)
1. `0030_billing_core.py` - Core tables (products, plans, prices, billing_accounts)
2. `0031_subscriptions.py` - Subscriptions, items, history
3. `0032_usage_metering.py` - Usage events, aggregates, entitlements
4. `0033_invoicing_payments.py` - Invoices, lines, payments, refunds, ledger
5. `0034_dunning_analytics.py` - Dunning, revenue analytics, tax

### 9.2 Safe Migration Practices
- All new tables created with `IF NOT EXISTS`
- Backfill scripts for existing organizations
- Default plans/prices created during migration
- No destructive operations (DROP COLUMN, ALTER TYPE)
- Run backfills in batches with progress tracking

---

## 10. Configuration

### 10.1 Settings (config/billing.yaml)
```yaml
billing:
  # Defaults
  default_currency: "INR"
  default_trial_days: 14
  default_grace_period_days: 7
  
  # Proration
  proration_enabled: true
  proration_precision_days: 1
  
  # Dunning
  default_dunning_policy: "standard"
  max_dunning_retries: 3
  grace_period_days: 7
  
  # Usage
  usage_aggregation_schedule: "0 2 * * *"  # Daily at 2 AM UTC
  usage_retention_days: 365
  aggregate_retention_days: 1095
  
  # Invoice
  invoice_number_prefix: "INV"
  invoice_due_days: 7
  pdf_generation_enabled: true
  
  # Tax
  default_tax_region: "IN"
  gst_rates:
    services: 0.18
    goods: 0.18
    exports: 0.00
  
  # Limits
  max_seats_per_subscription: 10000
  max_usage_events_per_hour: 100000
  
  # Providers
  default_payment_provider: "razorpay"
  test_mode: true
  
  # Webhooks
  webhook_timeout_seconds: 30
  webhook_retry_schedule: [60, 300, 900, 3600]  # seconds
```

---

## 11. Security & Compliance Checklist

- [ ] All monetary fields use `Decimal(19,4)` - no float
- [ ] Currency codes validated against ISO 4217
- [ ] Invoice snapshots immutable after issuance
- [ ] Price versions immutable
- [ ] Payment webhooks verified per provider
- [ ] PCI DSS: No raw card data stored
- [ ] AES-256-GCM for provider credentials
- [ ] Idempotency keys on all payment/usage operations
- [ ] Audit trail on all financial mutations
- [ ] GSTIN validation for Indian customers
- [ ] Place-of-supply determination for GST
- [ ] Credit note workflow for refunds
- [ ] Data retention: 7 years for financial records
- [ ] PCI SAQ-D compliance for payment handling

---

## 12. Summary

This domain model provides:

| Aspect | Coverage |
|--------|----------|
| **Products & Plans** | Hierarchical (Product → Plan → Price → Version) |
| **Subscriptions** | Full lifecycle, proration, trials, multi-item |
| **Usage Metering** | Events → Aggregates → Billable quantities |
| **Entitlements** | Real-time enforcement with atomic quota consumption |
| **Invoicing** | Full invoice lifecycle, PDF, tax, credit notes |
| **Payments** | Provider abstraction, webhooks, retries, refunds |
| **Dunning** | Configurable policies, grace periods, escalation |
| **Financial Ledger** | Immutable double-entry ledger |
| **Revenue Analytics** | MRR/ARR snapshots, movement tracking |
| **Tax** | India GST (CGST/SGST/IGST), extensible |
| **Security** | Decimal arithmetic, encryption, audit, PCI awareness |

The model cleanly separates:
- **InvoiceTruth Billing** (SaaS subscriptions, usage, invoices)
- **PayMatch** (Customer payment reconciliation, financial accounts)
- **IntegrationHub** (Provider connections, webhooks, sync)

All while maintaining strict tenant isolation and financial precision.

---

*End of P19-002 SaaS Billing Domain Model & Architecture*