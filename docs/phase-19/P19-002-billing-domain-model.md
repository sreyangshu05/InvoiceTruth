# P19-002 — SaaS Billing Domain Model & Architecture

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-002  
**Status:** Complete  
**Source of truth:** `backend/src/invoicetruth/billing/domain/models.py`, migrations `0030`–`0033`

---

## 1. Purpose

InvoiceTruth Billing is the **commercial and financial system of record for the SaaS relationship between InvoiceTruth and its customers**. It owns plans, prices, subscriptions, usage metering, entitlements, invoicing, tax, payment collection (via authorized providers), refunds, and the internal billing ledger.

**PayMatch remains a separate system** responsible for reconciling the customers' own business transactions (their payables/receivables, bank statements, supplier matching). InvoiceTruth Billing and PayMatch may exchange authorized information through explicit integration contracts, but their financial records, ownership, permissions, and business purposes must never be conflated. This is a non-negotiable architectural rule.

## 2. System Boundary & Record Ownership

| Concern | System of record | Notes |
|---------|------------------|-------|
| SaaS subscription plans, prices, billing | **InvoiceTruth Billing** | Configurable, versioned |
| Customer subscriptions & lifecycle | **InvoiceTruth Billing** | State machine, trials, upgrades |
| Billable usage (documents, OCR, storage, API) | **InvoiceTruth Billing** | Metered from source modules |
| Entitlement enforcement | **InvoiceTruth Billing** | Server-side |
| Customer invoices (InvoiceTruth charges customer) | **InvoiceTruth Billing** | Immutable after issue |
| Tax on InvoiceTruth SaaS charges | **InvoiceTruth Billing** | GST/VAT configured per org |
| Customer's supplier/customer transactions | **PayMatch** | NOT InvoiceTruth's domain |
| Customer's bank statements & reconciliation | **PayMatch** | NOT InvoiceTruth's domain |
| Customer's payment obligations to suppliers | **PayMatch** | NOT InvoiceTruth's domain |
| Payment provider transactions (Razorpay/Stripe/etc.) | **Provider** | Reflected in Billing ledger |

## 3. Core Domain Entities

### 3.1 Products, Plans & Prices

| Entity | Role | Key attributes |
|--------|------|----------------|
| `Product` | Sellable item (SaaS / usage / feature / addon) | name, type, status |
| `Plan` | Subscription plan with features & limits | name, interval, interval_count, trial_days, features, limits, version, parent_plan, is_public |
| `PlanFeature` | Detailed feature definition | feature_key, name, limit_value, limit_unit |
| `PlanLimit` | Detailed limit definition (soft/hard/overage) | limit_key, limit_value, soft_limit, hard_limit, overage_price |
| `Price` | Versioned price for a plan | currency, amount, billing_interval, billing_scheme, tiers, tax_behavior, tax_code, effective_from/to, version, status |
| `PriceTier` | Tiered/volume pricing brackets | up_to, unit_price |
| `PriceVersion` | Immutable price history snapshot | mirrors Price at a version |

**Pricing rule:** Every price carries currency, billing interval, effective date, version, tax treatment, and status. Active subscriptions are never silently re-priced; they keep their `price_version`.

### 3.2 Billing Account & Subscription

| Entity | Role | Key attributes |
|--------|------|----------------|
| `BillingAccount` | Customer billing identity (one per organization) | legal_name, billing_address, tax_id, tax_config, default_currency, provider_customer_id, status |
| `Subscription` | Active subscription linking account → plan/price | status (state machine), current_period_start/end, trial_start/end, quantity, cancel_at_period_end |
| `SubscriptionItem` | Line item within a subscription | plan_id, price_id, quantity, period |
| `SubscriptionHistory` | Immutable audit of state changes | action, from/to status, plan/price/quantity, proration amounts, reason |

**Subscription state machine:** `incomplete → trialing → active → {past_due, paused, pending_cancellation, cancelled, expired, suspended}`. Payment failure is distinct from administrative suspension. Every transition is auditable.

### 3.3 Usage Metering

| Entity | Role |
|--------|------|
| `UsageEvent` | Raw, immutable billable event from a source module (organization, metric_name, quantity, unit, idempotency_key, source_module, timestamp, billable flag) |
| `UsageAggregate` | Pre-computed, deterministic aggregate per billing period (total/billable/included/overage units & amounts) |

**Billability:** Only successful, billable events are aggregated. Events carry idempotency keys to prevent double-counting. Frontend-submitted usage is never trusted.

### 3.4 Entitlements

| Entity | Role |
|--------|------|
| `Entitlement` | Real-time feature/limit for an organization (limit_value, current_usage, status) |
| `EntitlementCheck` | Audit log of each entitlement evaluation (result: allowed/denied/soft_limit) |

Entitlements are initialized from the subscription's plan limits and enforced server-side with row-level locking to prevent quota race conditions.

### 3.5 Invoicing

| Entity | Role |
|--------|------|
| `Invoice` | Customer-facing invoice (number, sequence, status, dates, currency, subtotal, tax, total, amount_paid/due, snapshots) |
| `InvoiceLine` | Immutable line item (quantity, unit_price, tax, line totals, price/plan refs) |
| `InvoiceTax` | Detailed tax breakdown (type cgst/sgst/igst/vat/gst, rate, taxable/tax amounts, jurisdiction) |

Invoices are deterministic snapshots — later pricing changes cannot alter issued invoices.

### 3.6 Payments (InvoiceTruth collects FROM customer)

| Entity | Role |
|--------|------|
| `PaymentMethod` | Tokenized payment method (NO raw card/CVV stored) |
| `PaymentAttempt` | Every payment attempt with idempotency key; status tracks initiated→pending→authorized→captured→processing→settled→{failed,refunded,reversed,disputed} |
| `Refund` | Refund of a payment attempt (full/partial, status tracking) |

Authorization → capture → settlement → refund → reversal are explicitly distinguished. No auto-charge without valid authorization.

### 3.7 Financial Adjustments

| Entity | Role |
|--------|------|
| `CreditNote` | Negative invoice for refunds/cancellations/proration/dispute (immutable number) |
| `CreditNoteApplication` | Which invoices a credit note was applied to |
| `BillingAdjustment` | Manual admin credit/charge/waiver/write_off with approval workflow |
| `BillingLedger` | Append-only immutable ledger (entry_type, amount, currency, direction, reference, balance_after) |

### 3.8 Dunning

| Entity | Role |
|--------|------|
| `DunningPolicy` | Configurable retry schedule, grace period, max retries, escalation action |
| `DunningEvent` | Scheduled payment-recovery event per subscription |

Dunning is configurable; customers are never suspended based on an unverified webhook or temporary provider outage.

### 3.9 Coupons & Discounts

| Entity | Role |
|--------|------|
| `Coupon` | Promotional code (percentage/fixed/free-trial-extension, once/repeating/forever, redemption limits, date validity) |
| `Discount` | Discount applied to a subscription |

### 3.10 Addons

| Entity | Role |
|--------|------|
| `Addon` | Billable add-on module linked to a price |
| `SubscriptionAddon` | Addon attached to a subscription |

### 3.11 Tax Configuration

| Entity | Role |
|--------|------|
| `TaxConfiguration` | Per-org GST/VAT settings (GSTIN, jurisdiction, place of supply, SEZ, HSN/SAC, exemptions) |
| `TaxRate` | Jurisdiction/tax-type rate with effective dates |
| `TaxJurisdiction` | State/region for place-of-supply (incl. GST state codes) |
| `GSTSupplyType` | GST supply type with CGST/SGST/IGST rates |
| `TaxExemption` | Per-org exemption certificates |

India-focused: GSTIN collection/validation (format regex), CGST/SGST/IGST split by place of supply, HSN/SAC classification, tax invoice requirements, credit/debit note handling. Legal assumptions are configurable, never hardcoded.

### 3.12 Revenue Analytics

| Entity | Role |
|--------|------|
| `RevenueSnapshot` | Daily/weekly/monthly MRR/ARR snapshot per org/platform |
| `MRRMovement` | Individual MRR change events (new/expansion/contraction/churn/reactivation/proration) |
| `ChurnEvent` | Churn tracking (voluntary/involuntary/downgrade/non_renewal) |

Booked subscription value, invoiced amounts, collected cash, and recognized revenue are explicitly distinguished. Estimates are never labeled as audited financial results.

## 4. Provider References & Webhooks

| Entity | Role |
|--------|------|
| `WebhookEvent` | Provider webhook idempotency record (provider, event_id, payload, processed_at) |

Payment provider references (`provider_payment_id`, `provider_transaction_id`, `provider_refund_id`) link payment attempts/refunds to provider transactions. Webhook processing is signature-verified, idempotent, and replay-protected.

## 5. Key Relationships

```
Organization 1──┬──1 BillingAccount
                │
                1──N Subscription (organization_id)
                1──N UsageEvent / UsageAggregate / Entitlement
                1──N Invoice / CreditNote / BillingLedger / TaxConfiguration
                1──N CouponRedemption / RevenueSnapshot / MRRMovement / ChurnEvent

BillingAccount 1──N Subscription
BillingAccount 1──N PaymentMethod / PaymentAttempt / Invoice

Subscription 1──N SubscriptionItem / SubscriptionHistory / Invoice / DunningEvent
Subscription 1──N UsageAggregate / Discount / SubscriptionAddon

Price 1──N Subscription / PriceVersion / PriceTier / SubscriptionAddon
Plan 1──N PlanFeature / PlanLimit / Price / Subscription
```

All billing tables carry `organization_id` for tenant isolation with foreign keys to `organizations.id`.

## 6. Monetary & Temporal Rules

- All monetary fields: `Numeric(19, 4)` (decimal-safe). Currency codes: `String(3)` with `^[A-Z]{3}$` check constraint.
- No floating-point for authoritative financial calculations (uses `invoicetruth.core.money` `DecimalString`).
- Explicit rounding policy: `ROUND_HALF_UP`, quantized to 4 decimal places.
- All timestamps: `DateTime(timezone=True)`, stored in UTC; billing periods are date-aware.
- Immutable financial history: invoices, credit notes, ledger entries, subscription history are append-only and never mutated when plans/prices change.

## 7. Files

- `backend/src/invoicetruth/billing/domain/models.py` — ORM domain models
- `backend/src/invoicetruth/billing/domain/__init__.py` — domain exports
- `backend/alembic/versions/0030_billing_core.py` — core product/plan/price/subscription schema
- `backend/alembic/versions/0031_subscriptions_usage.py` — usage + entitlements schema
- `backend/alembic/versions/0032_invoicing_payments.py` — invoicing/payments/ledger/dunning schema
- `backend/alembic/versions/0033_dunning_analytics.py` — tax/coupons/analytics/adjustments schema

## 8. Open Items (to be closed in later prompts)

- Add a dedicated `WebhookEvent` idempotency table (currently provider references exist on `PaymentAttempt`, but no centralized webhook replay ledger).
- Add `SubscriptionChange` table for scheduled upgrades/downgrades pending execution.
- Add `UsageCorrection` / `UsageDispute` tables (currently corrections are tracked in `UsageEvent.meta_data`, which is acceptable for MVP but should be a formal table for audit-grade usage).
- Confirm GST legal configuration with appropriate professional review before production.
