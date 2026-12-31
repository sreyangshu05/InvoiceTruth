# P19-005 — Billing Service Architecture & Module Boundaries

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompt:** P19-005  
**Status:** Complete  
**Source of truth:** `backend/src/invoicetruth/billing/service/`, `backend/src/invoicetruth/admincontrol/service/billing_admin_service.py`

---

## 1. Purpose

Define the billing service layer with clear module boundaries, service ownership, APIs, and integration contracts. The design:

- Separates the 11 billing subdomains into distinct services.
- Avoids circular dependencies between Billing, AdminControl, PayMatch, and IntegrationHub.
- Reuses established auth, tenant isolation, audit logging, and queue infrastructure.
- Does not create duplicate payment or notification systems.

---

## 2. Module Boundary Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         API Layer (FastAPI)                      │
│  /api/v1/billing/*   /api/v1/webhooks/billing/*                 │
└──────────────┬──────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────────────────────────────────────────┐
│                  BILLING SERVICE LAYER                          │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐            │
│  │Product  │  │Subscription│ │Usage    │ │Entitlement│          │
│  │Pricing  │  │Mgmt      │  │Metering │  │Evaluation │          │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘            │
│  ┌────┴────┐  ┌────┴────┐  ┌────┴────┐  ┌────┴────┐            │
│  │Invoice  │  │Payment  │  │Tax      │  │Discount/  │            │
│  │Gen      │  │Collect  │  │Calc     │  │Coupon   │            │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘            │
│  ┌────┴────┐  ┌────┴────┐  ┌────┴────┐  ┌──────────────┐        │
│  │Dunning  │  │Revenue  │  │Billing  │  │Admin         │        │
│  │Mgmt     │  │Analytics│  │Ledger   │  │Governance    │        │
│  └────┬────┘  └────┬────┘  └────┬────┘  └──────────────┘        │
└────────┴────────────┴──────────┴─────────┴──────────┴──────────┘
         │            │            │           │
         ▼            ▼            ▼           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Integration Contracts (one direction each)                      │
│  Billing ──publish──> Notifications (Phase 18)                   │
│  Billing ──uses────> IntegrationHub (provider registry/webhooks) │
│  Billing ──uses────> Auth & Tenant Context                       │
│  AdminControl ──calls──> Billing (read-only admin view)          │
│  PayMatch ◄──────────┐ (NO dependency — separate system)        │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Service Ownership & Responsibilities

| # | Service | Owns | Key APIs | Depends On |
|---|---------|------|----------|------------|
| 1 | `ProductService` | Products, plans, features, limits | create/update product/plan, activate/deactivate, list public plans | `Auth`, `TenantContext` |
| 2 | `PricingService` | Price versions, tiers, tax behavior | create/version price, list active prices, compute base amount | `ProductService` |
| 3 | `SubscriptionService` | Subscription lifecycle & state machine | create, activate, trial, upgrade/downgrade, cancel, reactivate, pause/resume, change quantity | `PricingService`, `InvoiceService`, `DunningService` |
| 4 | `UsageMeteringService` | Usage events & aggregates | record event, aggregate, finalize, forecast, threshold alerts, correct/dispute | `EntitlementService` |
| 5 | `EntitlementService` | Entitlement evaluation & quota | initialize entitlements, check/consume/release quota, reset usage | (none) |
| 6 | `InvoiceService` | Invoice generation & lines | generate subscription/usage/proration invoice, mark paid, void, credit note, PDF | `TaxService` |
| 7 | `PaymentService` | Payment attempts, methods, refunds, ledger | create intent, process, renewal, webhook handling, refund, ledger entries | `IntegrationHub` (provider) |
| 8 | `TaxService` | Tax configuration & calculation | GST/VAT config, rate lookup, CGST/SGST/IGST split, exemptions | (none) |
| 9 | `CouponService` / `DiscountService` | Coupons & applied discounts | create/redeem coupon, apply discount to subscription | (none) |
|10 | `DunningService` | Dunning policies & events | create policy, schedule events, process due events | (none) |
|11 | `RevenueAnalyticsService` | MRR/ARR snapshots & movements | generate snapshots, churn events, LTV estimates | `SubscriptionService` |

**Direction rule:** Higher-numbered services may call lower-numbered services, but never the reverse, to avoid cycles within Billing.

---

## 4. Cross-Module Integration Contracts

### 4.1 Billing → Notifications (Phase 18)

Billing publishes business events; it does **not** send emails directly.

| Event | Published by | Handler |
|-------|-------------|---------|
| `invoice.issued` | `InvoiceService` | Notification routing → invoice email |
| `invoice.payment_received` | `PaymentService` | Payment confirmation email |
| `invoice.overdue` | `DunningService` | Overdue reminder |
| `payment.failed` | `PaymentService` | Failed payment notification |
| `subscription.trial_ending` | `SubscriptionService` | Trial expiration reminder |
| `subscription.cancelled` | `SubscriptionService` | Cancellation confirmation |
| `credit_note.issued` | `InvoiceService` | Credit note notification |
| `billing.adjustment` | `BillingAdjustment` flow | Adjustment notification |

**Contract:** `NotificationEventClient.publish(event_type, organization_id, payload, correlation_id, source_module="billing", idempotency_key)`. Billing depends on Notifications; Notifications does not depend on Billing.

### 4.2 Billing → IntegrationHub

Billing uses IntegrationHub only for payment-gateway provider metadata and webhook infrastructure — it does not reimplement provider adapters.

| Capability | Provided by | Used by |
|------------|-------------|---------|
| Payment gateway provider registry (`category=payment_gateway`) | `IntegrationHub.ProviderService` | `PaymentService` |
| Provider supported countries/currencies | `ProviderService` | `PaymentService` (checkout routing) |
| Webhook signature verification + replay protection | `IntegrationHub.WebhookService` | `PaymentService` webhook endpoints |
| Webhook event storage & dead-letter | `WebhookService` | `PaymentService` |

**Contract:** `PaymentService` queries provider config via `ProviderService.get_provider_config_by_type(provider)`. IntegrationHub does not depend on Billing.

### 4.3 Billing → PayMatch (STRICT SEPARATION)

**PayMatch is a separate system.** InvoiceTruth Billing and PayMatch must never share tables, FKs, or ledger entries.

| Direction | Allowed? | Mechanism |
|-----------|----------|-----------|
| Billing reads PayMatch | ❌ No direct DB access | Only via authorized integration contract (future) |
| PayMatch reads Billing | ❌ No direct DB access | Only via authorized integration contract (future) |
| Shared information | ✅ Limited | Explicit contract: invoice number ↔ payment reference (no ledger conflation) |

**Rule:** `BillingLedger` is InvoiceTruth's internal SaaS ledger. `PayMatch` reconciliation records are never inserted into `BillingLedger`, and vice versa.

### 4.4 AdminControl → Billing (read-only admin view)

AdminControl's `BillingAdminService` (P17-033 to P17-036) currently returns stubbed data. It must call into Billing services for real data.

| AdminControl need | Billing service called | Direction |
|-------------------|------------------------|-----------|
| Org subscription status | `SubscriptionService.get_subscription_details` | AdminControl → Billing |
| Plan/pricing management | `ProductService`, `PricingService` | AdminControl → Billing |
| Usage limits | `EntitlementService`, `UsageMeteringService` | AdminControl → Billing |
| Trial extension | `SubscriptionService` | AdminControl → Billing |
| Billing adjustments | `AdjustmentService` | AdminControl → Billing |
| Refund requests | `PaymentService.create_refund` | AdminControl → Billing |

**Rule:** AdminControl depends on Billing; Billing does not depend on AdminControl.

### 4.5 Billing → Auth & Tenant Context

All billing services use `AuthorizationService` (capability checks) and `TenantContext` (organization scoping). Auth does not depend on Billing.

| Capability | Purpose |
|------------|---------|
| `financial.read` | Read invoices, usage, entitlements |
| `payment.manage` | Create payments, refunds |
| `financial.adjust` | Billing adjustments, credit notes |
| `audit.read` | Subscription history, ledger, entitlement checks |
| `policy.configure` | Plans, prices, tax config, dunning policies |

---

## 5. Dependency Rules (No Cycles)

```
Billing internal (top → bottom, never bottom → top):
  Product/Pricing → Subscription → Invoice → Payment → Dunning → RevenueAnalytics
  
Billing → Notifications      (publish events only)
Billing → IntegrationHub     (provider config + webhooks only)
Billing → Auth/Tenant        (capability + org scoping only)
AdminControl → Billing       (admin read/write via billing services)
Billing  ↛ AdminControl      (never)
Billing  ↛ PayMatch          (no DB dependency; separate system)
PayMatch ↛ Billing           (no DB dependency; separate system)
```

---

## 6. API Endpoint Ownership

| Endpoint group | Service | Route file |
|----------------|---------|------------|
| `POST/GET /api/v1/billing/products` | ProductService | `products.py` |
| `POST/GET /api/v1/billing/plans` | ProductService | `plans.py` |
| `POST/GET /api/v1/billing/prices` | PricingService | `prices.py` |
| `POST/GET /api/v1/billing/subscriptions` | SubscriptionService | `subscriptions.py` |
| `POST/GET /api/v1/billing/invoices` | InvoiceService | `invoices.py` |
| `POST/GET /api/v1/billing/payment-methods`, `/payments/intent` | PaymentService | `payments.py` |
| `POST /api/v1/webhooks/billing/{provider}` | PaymentService | `webhooks.py` |
| `GET/POST /api/v1/billing/usage/events` | UsageMeteringService | `usage.py` |
| `GET /api/v1/billing/entitlements/*` | EntitlementService | `usage.py` |
| `GET/POST /api/v1/billing/tax/*` | TaxService | `tax.py` |
| `GET/POST /api/v1/billing/coupons`, `/discounts` | Coupon/DiscountService | `coupons.py`, `discounts.py` |
| `GET/POST /api/v1/billing/addons` | AddonService | `addons.py` |
| `GET/POST /api/v1/billing/adjustments` | AdjustmentService | `adjustments.py` |
| `GET /api/v1/billing/analytics/*` | RevenueAnalyticsService | `analytics.py` |
| `GET/POST /api/v1/admin/billing/*` | BillingAdminService (AdminControl) | `admincontrol/api/routes/billing.py` |

---

## 7. Files

- `backend/src/invoicetruth/billing/service/` — 11 billing services
- `backend/src/invoicetruth/admincontrol/service/billing_admin_service.py` — admin billing view (P17)
- `backend/src/invoicetruth/admincontrol/api/routes/billing.py` — admin billing routes (P17)
- `backend/src/invoicetruth/notifications/service/event_client.py` — NotificationEventClient (P18)
- `backend/src/invoicetruth/integrationhub/service/provider_service.py` — ProviderService (P16)
- `backend/src/invoicetruth/integrationhub/service/webhook_service.py` — WebhookService (P16)
- `backend/src/invoicetruth/paymatch/` — PayMatch (separate system, no Billing dependency)

---

## 8. Open Items (P19-005 follow-ups)

- Wire `AdminControl.BillingAdminService` to call real `Billing` services instead of stubbed data (currently returns hardcoded plan/usage).
- Register the `NotificationEventClient` as a billing dependency for invoice/dunning event publishing.
- Add a `WebhookEvent` idempotency table in Billing for payment webhook replay protection (IntegrationHub provides verification; Billing stores processed event IDs).
- Document OpenAPI reference for all 158 billing endpoints (`docs/phase-19/billing-api-reference.md`).
