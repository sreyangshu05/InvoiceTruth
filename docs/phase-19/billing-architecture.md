# Billing Architecture

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Document:** `docs/phase-19/billing-architecture.md`

## System Overview

InvoiceTruth Billing is the commercial and financial system of record for the SaaS relationship between InvoiceTruth and its customers. It owns plans, prices, subscriptions, usage metering, entitlements, invoicing, tax, payment collection, refunds, and the internal billing ledger.

## Core Design Principles

1. **Decimal-safe monetary calculations** — All money uses `Numeric(19, 4)` and `Decimal` arithmetic. No floating-point.
2. **Explicit currency handling** — ISO 4217 codes on every monetary field.
3. **Server-side entitlement enforcement** — Never frontend-only.
4. **Immutable financial history** — Invoices, credit notes, ledger entries are append-only.
5. **No auto-charge without authorization** — Subscriptions start as `incomplete`.
6. **Idempotent webhooks** — HMAC signature verification + event deduplication.
7. **Test/live separation** — All providers disabled by default.
8. **PayMatch separation** — PayMatch reconciles customer's own transactions; never conflated with InvoiceTruth billing.

## Module Architecture

```
Billing Service Layer
├── ProductService        — Products, plans, features, limits
├── PricingService        — Price versions, tiers, tax behavior
├── SubscriptionService   — Lifecycle, trials, upgrades, cancellations
├── UsageMeteringService  — Event collection, aggregation, forecasting
├── EntitlementService    — Quota enforcement, feature access
├── InvoiceService        — Invoice generation, tax, credit notes, PDF
├── PaymentService        — Payment methods, intents, refunds, webhooks, ledger
├── TaxService            — GST/VAT calculation, jurisdictions
├── CouponService         — Coupons, discounts
├── DunningService        — Payment failure recovery
├── AdjustmentService     — Manual billing adjustments
└── RevenueAnalyticsService — MRR/ARR, churn, LTV
```

## Integration Contracts

| Direction | System | Mechanism |
|-----------|--------|-----------|
| Billing → | Notifications (Phase 18) | `NotificationEventClient.publish()` |
| Billing → | IntegrationHub | Provider config + webhook verification |
| Billing → | Auth/Tenant | Capability checks + org scoping |
| AdminControl → | Billing | Service calls for admin view |
| Billing ↛ | PayMatch | NO direct dependency — separate system |
| PayMatch ↛ | Billing | NO direct dependency — separate system |

## Data Flow

1. Customer selects plan → `SubscriptionService.create_subscription()` → status `incomplete`
2. Payment → `PaymentService.create_payment_intent()` → provider checkout
3. Webhook → `PaymentService.process_webhook()` → signature verified → `active`
4. Usage → `UsageMeteringService.record_usage_event()` → aggregated → invoiced
5. Invoice → `InvoiceService.generate_subscription_invoice()` → PDF → delivered
6. Renewal → `PaymentService.process_renewal()` → new period

## Security Boundaries

- Tenant isolation via `organization_id` on all tables
- Capability-based access control (`financial.read`, `payment.manage`, `financial.adjust`, `audit.read`)
- Webhook signature verification
- No raw card/CVV storage
- All timestamps UTC-aware
