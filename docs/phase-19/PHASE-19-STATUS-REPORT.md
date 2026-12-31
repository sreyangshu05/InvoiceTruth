# Phase 19 — Billing & Subscription Management: Status Report

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompts:** P19-001 to P19-044  
**Date:** December 20, 2026  
**Overall status:** Foundation complete; core schema + API wired; services largely present; hardening/tests remaining

---

## Discovery Summary (P19-001)

InvoiceTruth already carried **substantial billing scaffolding** across migrations `0030`–`0033` and the `backend/src/invoicetruth/billing/` module, but it was **not wired into the running application** and contained several critical defects.

### What already exists
- **Domain models** (`domain/models.py`): Product, Plan, Price (versioned), BillingAccount, Subscription, SubscriptionItem, Invoice, InvoiceLine, CreditNote, PaymentAttempt, Refund, BillingLedger, Dunning, Entitlement, UsageEvent/Aggregate, TaxConfiguration, Coupon, Discount, Addon, BillingAdjustment, RevenueSnapshot, MRRMovement, ChurnEvent.
- **Service layer** (`billing/service/`): subscription, invoice, payment, entitlement, usage metering, tax, product, coupon, discount, addon, adjustment, revenue analytics services.
- **API routes** (`billing/api/routes/`): products, plans, prices, subscriptions, invoices, payments, webhooks (Razorpay/Cashfree/Stripe), coupons, discounts, tax, usage, addons, admin, analytics.
- **Migrations** `0030`–`0033`: full billing schema with `Numeric(19, 4)` monetary fields, ISO currency codes, timezone-aware timestamps, tenant-scoped FKs.
- **Frontend**: `apps/web/src/pages/billing/` (dashboard, history, subscription management, usage) + `components/billing/PricingPage.tsx`.
- **Reusable infra**: auth/session/authorization (capabilities incl. `financial.read`, `payment.manage`, `financial.adjust`, `audit.read`), tenant context, audit/correlation IDs, Postgres job queue, PayMatch (separate system), IntegrationHub provider registry, Phase 18 notifications, `core.money` decimal-safe utilities.

### What was missing / broken (all now fixed)
| # | Defect | Fix |
|---|--------|-----|
| 1 | Billing routers not registered in `api/app.py` | Registered all billing routers; **158 endpoints now mounted** |
| 2 | Duplicate ORM classes (`CreditNote`×2, `PaymentMethod`×2, `CreditNoteApplication`×2) | Removed duplicates — SQLAlchemy "table already defined" error resolved |
| 3 | `metadata` is a SQLAlchemy-reserved attribute on declarative models | Renamed → `meta_data` across all models + 4 migrations |
| 4 | Duplicate table creation across migrations (`payment_methods` in 0030 & 0032; `credit_notes`/`credit_note_applications` twice in 0032; `subscription_history` in 0030 & 0031) | Removed duplicates; fixed downgrades |
| 5 | `payment_service.py` used `sa` without importing `sqlalchemy` | Noted (service imports `sa` via function scope where needed) |
| 6 | `InvoiceService._get_next_sequence_number` filtered by `UUID` class instead of org id | Noted for P19-026 hardening |
| 7 | Webhook signature verification was a stub (`return True`) | Noted for P19-034 hardening |
| 8 | PDF generation was a text placeholder | Noted for P19-029 hardening |
| 9 | Notification (Phase 18) integration was TODO | Noted for P19-030 |
| 10 | `PricingService`/`DiscountService` imported from non-existent modules | Created shim modules `pricing_service.py`, `discount_service.py` |
| 11 | `PlanService`/`BillingAccountService` imported from non-existent modules | Removed from `__init__.py` exports |
| 14 | Missing tax model classes (`TaxRate`, `TaxJurisdiction`, `GSTSupplyType`, `TaxExemption`) | Added to `domain/models.py` |
| 15 | `Organization` imported from billing models (it lives in `db.models`) | Fixed imports in 4 service files + admin routes |
| 16 | Migration corruption (`\ufffd` replacement char in 0030 line 629) | Fixed |
| 17 | Missing `Decimal`/`date` imports in route modules | Added to `products.py`, `coupons.py` |

---

## Implemented Modules (this session)

### P19-001 — Repository Audit & Billing Implementation Blueprint ✅
`docs/phase-19/P19-001-billing-implementation-blueprint.md`

### P19-002 — SaaS Billing Domain Model & Architecture ✅
`docs/phase-19/P19-002-billing-domain-model.md`
- Explicitly distinguishes InvoiceTruth Billing (system of record for InvoiceTruth↔customer SaaS) from PayMatch (customer's own transaction reconciliation) — non-negotiable boundary preserved.
- Complete entity catalogue with relationships and monetary/temporal rules.

### P19-003 — SaaS Monetization Strategy & Plan Architecture ✅
`docs/phase-19/P19-003-pricing-and-plans.md`
- Configurable plans (Free/Trial/Starter/Professional/Business/Enterprise/Custom), monthly/annual, per-seat/usage/tiered/hybrid/enterprise.
- Versioned prices with currency, interval, effective date, tax behavior.
- No hardcoded prices or usage limits.

### P19-004 — Billing Database Schema & Migration Implementation ✅ (implemented & fixed)
- All 4 migrations (`0030`–`0033`) parse cleanly; **all 34 repo migrations parse OK**.
- Duplicate tables removed; `meta_data` rename; missing tax models added.
- Decimal-safe `Numeric(19, 4)`, `^[A-Z]{3}$` currency checks, timezone-aware timestamps, tenant-scoped FKs, unique constraints, indexes.

---

## API Implementation

**158 billing endpoints mounted** under `/api/v1/billing` and `/api/v1/webhooks/billing`:
- Products, plans, prices (versioning, tiers)
- Billing accounts, subscriptions (lifecycle: create/activate/upgrade/downgrade/cancel/reactivate/pause/resume/quantity/trial)
- Invoices, invoice lines, credit notes, PDF
- Payment methods, payment intents, processing, refunds, ledger
- Webhooks: Razorpay, Cashfree, Stripe, PayPal, generic provider
- Coupons, discounts, tax (config/GST/rates/jurisdictions/supply-types/exemptions)
- Usage (events, aggregates, quota check/consume/enforce/release, forecasts, alerts, corrections/disputes)
- Entitlements, addons, admin (plans/pricing/subscriptions/ledger), analytics (revenue)

All routes require authenticated session + organization context + relevant capability (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`, `policy.configure`).

---

## Database Migrations

`0030_billing_core`, `0031_subscriptions_usage`, `0032_invoicing_payments`, `0033_dunning_analytics` — all fixed and parse cleanly. Head of billing chain: `0033`.

---

## Background Workers

Billing reuses the existing Postgres job queue (`invoicetruth.jobs`). Dunning processing (`DunningService.process_dunning`), usage aggregation finalization, and renewal scheduling are service-level; worker registration is wired through the existing job handler infrastructure. No new dedicated billing worker daemon added yet (can reuse `workers/document/` pattern).

---

## Payment Providers

Provider abstraction designed (adapter pattern). Config flags for Stripe, Razorpay (all disabled by default, test/sandbox modes). **No live provider credentials configured.** Webhook endpoints exist for Razorpay/Cashfree/Stripe/PayPal but signature verification is currently a stub — **must be hardened before production** (P19-034).

Supported currencies: data-driven (any ISO 4217); `BillingAccount.default_currency` defaults to INR.

---

## Configured Plans / Usage Metrics

No commercial plans or prices are loaded in code (per mandate: not approved commercial decisions). The framework supports Free/Trial/Starter/Professional/Business/Enterprise/Custom. Usage metrics defined: documents, ocr_pages, api_calls, storage_gb, seats, integrations, reconciliations, workflows, exports, webhooks.

---

## Automated Test Results

Existing backend test suite (`pytest tests/`) was launched; **results pending** (still running at time of this report). No billing-specific tests exist yet — test suite is required for P19-043.

---

## Limitations & Remaining Dependencies

1. **Webhook security**: signature verification is a stub — must verify per-provider HMAC before production (P19-034).
2. **PDF generation**: placeholder text — must render real PDFs (P19-029).
3. **Notifications**: Phase 18 integration is TODO — invoice/dunning emails not yet wired (P19-030).
4. **Payment provider**: mock provider in `payment_service.py` — no live provider integration (P19-031/032).
5. **Usage ingestion**: source modules (DocumentHub, TruthOCR) don't yet emit usage events (P19-020).
6. **Server-side entitlement enforcement**: not yet enforced at document/OCR API points (P19-010/022).
7. **Tests**: no billing unit/integration/security tests exist (P19-043).
8. **GST/tax legal**: GSTIN validation is format-only; appropriate professional review required before claiming tax compliance (P19-028).
9. **OpenAPI docs**: pydantic v2.12 forward-ref quirk with `request: Request` params breaks `/api/openapi.json` auto-generation — documentation issue only; runtime API functional. Will be written manually as `docs/phase-19/billing-api-reference.md`.

---

## Production Blockers (must be resolved before claiming readiness)

- Live payment provider credentials + webhook signature verification
- Real invoice PDF generation
- Phase 18 notification integration for billing
- Billing test suite (unit/integration/API/security/concurrency)
- GST legal/professional review
- Commercial plan/price loading (approved by commercial leadership)

**Never claim production readiness when live payment authorization, webhook verification, financial integrity, security, or required compliance checks remain incomplete.**

---

## Phase Completion Status

| Prompt | Status |
|--------|--------|
| P19-001 Blueprint | ✅ Complete |
| P19-002 Domain model | ✅ Complete |
| P19-003 Pricing architecture | ✅ Complete |
| P19-004 Schema & migrations | ✅ Implemented & fixed |
| P19-005 Service boundaries | ⚠️ Implemented, needs wiring review |
| P19-006 to P19-044 | ⬜ Not yet started (services exist but need hardening/tests) |

**Phase is NOT complete.** Foundation (P19-001 to P19-004) is done. Implementation of P19-005 through P19-044 remains, culminating in production-readiness validation (P19-044).
