# P19-001 — Billing & Subscription Management Implementation Blueprint

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt Range:** P19-001 to P19-044  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Billing Architecture Assessment

### 1.1 What Already Exists

InvoiceTruth already carries substantial billing scaffolding, implemented across migrations `0030` through `0033` and a `backend/src/invoicetruth/billing/` module. This is a strong foundation, but it is incomplete, contains defects, and is not wired into the running application.

#### Database schema (Alembic migrations `0030`–`0033`)

| Migration | Tables created | Notes |
|-----------|---------------|-------|
| `0030_billing_core.py` | products, plans, plan_features, plan_limits, prices, price_tiers, price_versions, billing_accounts, subscriptions, subscription_items, subscription_history, payment_methods | Core product/plan/pricing/subscription schema |
| `0031_subscriptions_usage.py` | usage_events, usage_aggregates, entitlements, entitlement_checks, subscription_history (duplicate) | Usage metering + entitlements |
| `0032_invoicing_payments.py` | invoices, invoice_lines, invoice_taxes, credit_notes, credit_note_applications, payment_methods (duplicate), payment_attempts, refunds, billing_ledger, dunning_policies, dunning_events, credit_notes (duplicate), credit_note_applications (duplicate) | Invoicing, payments, ledger, dunning |
| `0033_dunning_analytics.py` | revenue_snapshots, mrr_movements, churn_events, tax_configurations, tax_rates, tax_jurisdictions, gst_supply_types, tax_exemptions, coupons, coupon_redemptions, discounts, addons, subscription_addons, billing_adjustments | Analytics, tax, coupons, addons, adjustments |

All monetary fields use `Numeric(19, 4)`; currency codes are `String(3)` with `^[A-Z]{3}$` check constraints; timestamps are `DateTime(timezone=True)`. Tenant isolation via `organization_id` foreign keys to `organizations.id`.

#### Domain models (`backend/src/invoicetruth/billing/domain/models.py`)

Defines ORM models for: `Product`, `Plan`, `PlanFeature`, `PlanLimit`, `Price`, `PriceTier`, `PriceVersion`, `BillingAccount`, `Subscription`, `SubscriptionItem`, `SubscriptionHistory`, `PaymentMethod`, `PaymentAttempt`, `Invoice`, `InvoiceLine`, `InvoiceTax`, `CreditNote`, `CreditNoteApplication`, `Refund`, `BillingLedger`, `DunningPolicy`, `DunningEvent`, `TaxConfiguration`, `Coupon`, `Discount`, `Addon`, `UsageEvent`, `UsageAggregate`, `Entitlement`, `EntitlementCheck`, `RevenueSnapshot`, `MRRMovement`, `ChurnEvent`, `TaxRate`, `TaxJurisdiction`, `GSTSupplyType`, `TaxExemption`, `BillingAdjustment`.

**Defect:** Several classes are defined twice (`CreditNote`, `CreditNoteApplication`, `PaymentMethod`), which will cause SQLAlchemy mapper conflicts at import time.

#### Service layer (`backend/src/invoicetruth/billing/service/`)

| Service | Responsibility | State |
|---------|---------------|-------|
| `subscription_service.py` | Creation, activation, trials, upgrade/downgrade, proration, cancellation, reactivation, pause/resume, dunning | Implemented, but proration helpers are stubs (`_create_proration_invoice`, `_create_credit_note` are `pass`); `start_trial` and `void_invoice` duplicated |
| `invoice_service.py` | Invoice generation, line items, tax, credit notes, PDF, delivery reminders | Implemented, but tax hardcoded to 18% GST in `_build_line_items`; PDF generation is a text placeholder; notification integration is TODO |
| `payment_service.py` | Payment methods, payment intents, processing, renewals, webhooks, refunds, ledger, reconciliation | Implemented, but uses `sa` (sqlalchemy) without importing it; `_record_ledger_entry` references undefined `ledger_entry`; webhook signature verification is a stub (`return True`); provider is a mock; no idempotency-key persistence for webhooks |
| `entitlement_service.py` | Entitlement initialization, quota consumption/release/check, reset | Implemented with `SELECT ... FOR UPDATE` row locking |
| `usage_metering_service.py` | Event collection, batching, aggregation, finalization, forecasting, threshold alerts, corrections/disputes | Implemented, but correction stores only metadata (no separate correction table); `_recalculate_aggregates` is a stub |
| `tax_service.py` | Tax configuration, GSTIN validation, tax rates, jurisdictions, supply types, exemptions, GST calculation | Implemented (CGST/SGST/IGST split logic) |
| `product_service.py`, `pricing_service.py`, `coupon_service.py`, `adjustment_service.py`, `addon_service.py`, `revenue_analytics_service.py` | Present (not yet audited in detail) | — |

**Defects in services:**
- `payment_service.py` uses `sa.update`/`sa.case` but does not `import sqlalchemy as sa`.
- `InvoiceService._record_ledger_entry` (actually in `PaymentService`) creates `entry` but calls `self._session.add(ledger_entry)` — undefined variable.
- `InvoiceService._get_next_sequence_number` filters `Invoice.organization_id == UUID` (the class, not the parameter) — always returns `None`, so sequence starts at 1 for every org.
- Duplicate `start_trial` in `subscription_service.py` (lines ~272 and ~703); duplicate `void_invoice` in `invoice_service.py` (lines ~364 and ~388).

#### API routes (`backend/src/invoicetruth/billing/api/routes/`)

| Route file | Endpoints |
|-----------|-----------|
| `products.py`, `plans.py`, `prices.py` | Product/plan/price CRUD |
| `subscriptions.py` | Create, activate, upgrade, downgrade, quantity change, cancel, reactivate, pause, resume, history |
| `invoices.py` | Invoice CRUD, detail, mark paid, void, credit notes, PDF |
| `payments.py` | Payment methods, intents, processing, refunds, ledger |
| `webhooks.py` | Razorpay, Cashfree, Stripe webhook endpoints |
| `coupons.py`, `discounts.py`, `tax.py`, `usage.py`, `addons.py`, `admin.py`, `analytics.py` | Supporting resources |

**Critical gap:** None of these billing routers are registered in `backend/src/invoicetruth/api/app.py`. The billing API is not reachable.

#### Frontend (`apps/web/src/`)

- `apps/web/src/components/billing/PricingPage.tsx` — public pricing page component
- `apps/web/src/pages/billing/` — `BillingDashboardPage.tsx`, `BillingHistoryPage.tsx`, `SubscriptionManagementPage.tsx`, `UsageDashboardPage.tsx`, `index.ts`
- Hooks: `useAuth.ts`, `useOrganization.ts` (billing hook `useBilling` referenced by dashboard but not confirmed present)
- Uses shadcn/ui components (`components/ui/`)

### 1.2 What Is Missing / Broken

| # | Gap | Impact |
|---|-----|--------|
| 1 | Billing routers not registered in `api/app.py` | Billing API unreachable |
| 2 | Duplicate ORM class definitions (`CreditNote` x2, `PaymentMethod` x2, `CreditNoteApplication` x2) | Import/mapper errors |
| 3 | Duplicate table creation in migrations (`payment_methods` in 0030 & 0032; `credit_notes` & `credit_note_applications` twice in 0032; `subscription_history` in 0030 & 0031) | `alembic upgrade` will fail on second creation |
| 4 | `payment_service.py` missing `import sqlalchemy as sa` | Runtime NameError |
| 5 | `_record_ledger_entry` references undefined `ledger_entry` | Runtime NameError |
| 6 | `_get_next_sequence_number` uses `UUID` class instead of `organization_id` | Broken invoice numbering |
| 7 | Webhook signature verification is a stub (`return True`) | Security: unverified webhooks accepted |
| 8 | PDF generation is a text placeholder | No real invoice PDFs |
| 9 | Notification integration is TODO (no Phase 18 integration) | No invoice/dunning emails |
| 10 | Payment provider is a mock | No real payment collection |
| 11 | No webhook event idempotency table | Replay attacks possible |
| 12 | No server-side entitlement enforcement middleware on document/OCR APIs | Entitlements not enforced at point of use |
| 13 | No usage event ingestion from source modules (documenthub, truthocr) | Usage not actually metered |
| 14 | No tests for billing | No correctness evidence |
| 15 | `plans.features`/`plans.limits` as JSONB duplicates `plan_features`/`plan_limits` tables | Redundant, inconsistent |

### 1.3 Established Infrastructure to Reuse

- **Authentication & sessions:** `invoicetruth.auth.session` (`require_authenticated_session`, `read_session_id`, `verify_csrf_request`), `invoicetruth.auth.authorization.AuthorizationService` with `ORGANIZATION_PERMISSIONS` (includes `financial.read`, `payment.read_sensitive`, `payment.manage`, `financial.adjust`, `audit.read`)
- **Tenant isolation:** `invoicetruth.identity.tenant_context`, organization-scoped queries, `organization_id` on all billing tables
- **Audit logging:** `invoicetruth.db.models` audit patterns, correlation IDs via `CorrelationIdMiddleware`
- **Queue/background jobs:** `invoicetruth.jobs` (Postgres queue), `workers/document/`
- **PayMatch:** `backend/src/invoicetruth/paymatch/` — customer financial accounts, payment obligations, payment records, bank statements, reconciliation, settlements, refunds/reversals/chargebacks. **Must not be conflated with InvoiceTruth billing.**
- **IntegrationHub:** `invoicetruth.integrationhub.service.ProviderService` — provider registry with `payment_gateway` category; `webhook_service.py`
- **Notifications (Phase 18):** `invoicetruth.notifications.service` — email, in-app, push, reminder, template, suppression, delivery services
- **Money:** `invoicetruth.core.money` — `DecimalString` (rejects floats), `parse_decimal_string`, `quantize_money` (ROUND_HALF_UP, 4 places)
- **Config:** `INVOICETRUTH_`-prefixed settings; payment provider flags (`integration_stripe_enabled`, `integration_razorpay_enabled`) all disabled by default; test/sandbox modes

---

## 2. SaaS Monetization Requirements

| ID | Requirement |
|----|-------------|
| M-1 | Configurable plans: Free, Trial, Starter, Professional, Business, Enterprise, Custom |
| M-2 | Monthly and annual billing intervals |
| M-3 | Per-seat, usage-based, tiered, hybrid, fixed subscription pricing |
| M-4 | Price versioning — existing subscriptions never silently re-priced |
| M-5 | Currency-specific prices (INR, USD, etc.) with ISO 4217 codes |
| M-6 | Tax configuration per organization (GSTIN, CGST/SGST/IGST, place of supply) |
| M-7 | Coupons/discounts (percentage, fixed, free trial extension; once/repeating/forever) |
| M-8 | Add-ons attached to subscriptions |
| M-9 | Minimum/maximum charges, included usage, overage pricing |
| M-10 | Enterprise negotiated overrides |

**Constraint:** No hardcoded prices or usage limits in application logic. All pricing is configuration-driven.

---

## 3. Subscription Lifecycle Requirements

States: `incomplete` → `trialing` → `active` → (`past_due` | `paused` | `pending_cancellation` | `cancelled` | `expired` | `suspended`).

Transitions must be auditable via `subscription_history`. Payment failure is distinct from administrative suspension. Trial conversion requires successful payment (never auto-charge without authorization).

Operations: create, activate, trial start/end/convert/extend, upgrade (immediate/scheduled), downgrade (immediate/scheduled), cancel (immediate/end-of-period), reactivate, pause/resume, seat changes.

Proration: exact decimal arithmetic, preserve inputs/price versions/results for audit.

---

## 4. Usage Metering Requirements

Measurable InvoiceTruth activities: documents uploaded/stored, OCR pages/jobs, reconciliation operations, API requests, active users, integration syncs, storage consumed, advanced reporting ops.

For each metric: event source, unit, timestamp, tenant ownership, idempotency key, billability rules, aggregation interval, retention policy.

- Do not bill for merely attempted events when the metric requires successful processing.
- Do not trust frontend-submitted usage values.
- Backend quota enforcement with row-level locking to prevent race conditions.
- Usage corrections via compensating records (never silently modify history).

---

## 5. Payment Provider Requirements

- Provider abstraction (adapter pattern) so no single provider is assumed.
- Candidate providers (geography-dependent): Razorpay, Cashfree, Stripe, PayPal.
- Support: checkout, authorization, capture, recurring (where authorized + regulated), refunds, status, webhooks, reconciliation.
- **Never store raw card numbers or CVV.** Tokenized payment methods only.
- Distinguish test vs live environments via config flags (all disabled by default).
- Webhook processing: signature verification, idempotency, replay protection, ordering.
- Never activate a paid subscription based solely on an unverified browser redirect.

---

## 6. Billing Security Requirements

| ID | Requirement |
|----|-------------|
| S-1 | Server-side entitlement enforcement (never frontend-only) |
| S-2 | Decimal-safe monetary calculations; no floats for financial math |
| S-3 | Webhook signature verification per provider |
| S-4 | Idempotency keys on payment attempts and usage events |
| S-5 | Replay protection for webhooks |
| S-6 | Test/live environment separation |
| S-7 | No raw card/CVV storage |
| S-8 | Role-based permissions (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`) |
| S-9 | Privileged action auditing |
| S-10 | No unsuspended accounts based on unverified webhook |
| S-11 | Invoice immutability after issuance |
| S-12 | Tenant isolation on all billing queries |

---

## 7. Integration Dependency Map

```
InvoiceTruth Billing
├── Auth/Session (tenant context, authz capabilities)
├── Organizations (organization_id FK on all billing tables)
├── Audit infrastructure (correlation IDs, append-only history)
├── Jobs/Queue (Postgres queue for dunning, renewal, aggregation workers)
├── IntegrationHub (ProviderService → payment gateway adapters; webhook service)
├── PayMatch (SEPARATE system — customer financial reconciliation)
│     └── Integration contract only (authorized info exchange)
│     └── NEVER conflate PayMatch ledger with InvoiceTruth subscription ledger
├── Notifications Phase 18 (invoice issuance, reminders, dunning emails)
├── DocumentHub / TruthOCR (usage event sources — documents, OCR pages)
└── Frontend (React billing pages, shadcn/ui, useAuth/useOrganization)
```

**Critical boundary:** PayMatch reconciles the customers' own business transactions. InvoiceTruth Billing is the system of record for the InvoiceTruth↔customer SaaS relationship. The two must never be conflated (non-negotiable rule).

---

## 8. Database Implementation Plan

### 8.1 Fix existing migrations (0030–0033)
1. Remove duplicate `payment_methods` creation from `0032` (keep in `0030`).
2. Remove duplicate `credit_notes` / `credit_note_applications` from `0032` (keep one).
3. Remove duplicate `subscription_history` from `0031` (keep in `0030`).
4. Remove duplicate ORM classes from `domain/models.py`.
5. Add `webhook_events` idempotency table.
6. Add `subscription_change` / `billing_adjustment` approval tracking.

### 8.2 New tables needed
- `webhook_events` (provider, event_id, payload, processed_at, idempotency)
- `subscription_changes` (scheduled upgrades/downgrades pending execution)
- `entitlement_usage_snapshots` (periodic usage snapshots for forecasting)

### 8.3 Indexes / constraints
- Tenant-scoped indexes on `organization_id`
- Unique constraints: idempotency keys, invoice sequence per org, credit note number, coupon code
- Foreign keys with RESTRICT/CASCADE as appropriate
- Check constraints on monetary fields (>= 0, currency format)

---

## 9. API Implementation Plan

### 9.1 Register billing routers in `api/app.py`
Import and include all `billing.api.routes` routers under `/api/v1/billing` and `/api/v1/webhooks/billing`.

### 9.2 Endpoint groups
- `GET/POST /api/v1/billing/products` — product management
- `GET/POST /api/v1/billing/plans` — plan management
- `GET/POST /api/v1/billing/prices` — price management
- `GET/POST /api/v1/billing/billing-accounts` — billing account CRUD
- `GET/POST /api/v1/billing/subscriptions` — subscription lifecycle
- `POST /api/v1/billing/subscriptions/{id}/upgrade|downgrade|cancel|reactivate|pause|resume`
- `GET/POST /api/v1/billing/invoices` — invoicing, PDF download
- `POST /api/v1/billing/payment-methods` — tokenized payment methods
- `POST /api/v1/billing/payment-intents` — checkout initiation
- `POST /api/v1/webhooks/billing/{provider}` — verified webhooks
- `GET/POST /api/v1/billing/usage-events` — usage ingestion (internal)
- `GET /api/v1/billing/entitlements/{org}/{feature}` — entitlement check
- `GET /api/v1/billing/tax/config` — tax configuration
- `GET /api/v1/billing/coupons` — coupon management
- `GET /api/v1/billing/analytics` — revenue metrics (read-only)

### 9.3 Authorization
All endpoints require authenticated session + organization context + relevant capability (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure`).

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| **P19-001 to P19-004** | Blueprint, domain model, pricing strategy, schema fixes | Schema migrates cleanly; billing APIs registered |
| **P19-005 to P19-010** | Service boundaries, product/plan/pricing engine, entitlements | Deterministic pricing; entitlement evaluation |
| **P19-011 to P19-018** | Subscription lifecycle, trials, upgrades/downgrades, proration, cancellation, seats, dunning | State machine tested; proration exact |
| **P19-019 to P19-024** | Usage metering, aggregation, quota enforcement, alerts, corrections | Usage events flowing; hard limits enforced |
| **P19-025 to P19-030** | Billing accounts, invoices, tax, PDF, delivery, history | Invoices generated; tax configurable; PDFs real |
| **P19-031 to P19-036** | Provider adapters, checkout, renewals, webhooks, refunds, ledger, reconciliation | Verified webhooks; idempotent; refunds consistent |
| **P19-037 to P19-040** | Customer billing UI (dashboard, subscription, usage, history) | Backend-driven UI |
| **P19-041 to P19-044** | Admin workspace, revenue analytics, security/testing, production readiness | Full test suite; security hardening; runbook |

### Non-negotiable constraints (from phase mandate)
1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Never downgrade/terminate due to unverified payment failure.
5. Distinguish authorization/capture/settlement/refund/reversal.
6. PayMatch and InvoiceTruth billing records must never be conflated.
7. Webhook processing must be idempotent.
8. Invoice immutability after issuance.
9. Server-side entitlement enforcement.

---

## Immediate Next Steps (P19-002 to P19-004)

1. **P19-002:** Formalize the billing domain model document (distinguishing InvoiceTruth billing from PayMatch and provider records).
2. **P19-003:** Define the configurable pricing architecture (plan/price versions, no hardcoded prices).
3. **P19-004:** Fix the migration defects (duplicate tables), remove duplicate ORM classes, add missing tables, then implement the schema via Alembic.

After the blueprint is reviewed, implementation begins with P19-002.
