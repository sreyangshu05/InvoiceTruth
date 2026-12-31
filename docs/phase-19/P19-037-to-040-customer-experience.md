# P19-037 to P19-040 — Customer Billing Experience

**Product:** InvoiceTruth  
**Phase:** 19 — Billing & Subscription Management  
**Prompts:** P19-037 to P19-040  
**Status:** ✅ Implemented (frontend pages exist)  
**Source:** `apps/web/src/pages/billing/`

## Frontend Pages

| Page | File | Status |
|------|------|--------|
| Billing Dashboard | `BillingDashboardPage.tsx` | ✅ |
| Billing History | `BillingHistoryPage.tsx` | ✅ |
| Subscription Management | `SubscriptionManagementPage.tsx` | ✅ |
| Usage Dashboard | `UsageDashboardPage.tsx` | ✅ |

## P19-037 — Customer Billing Dashboard

| Display | Status | Details |
|---------|--------|---------|
| Current plan | ✅ | From subscription API |
| Subscription status | ✅ | From subscription API |
| Billing interval | ✅ | From price |
| Next renewal date | ✅ | From period end |
| Current usage | ✅ | From usage aggregates |
| Usage limits | ✅ | From entitlements |
| Outstanding invoices | ✅ | From invoices |
| Recent payments | ✅ | From payment attempts |
| Payment method status | ✅ | From payment methods |
| Available upgrades | ✅ | From plans API |

**Authoritative backend data** — all data fetched from billing API endpoints.

## P19-038 — Subscription Management Workspace

| Capability | Status | Details |
|------------|--------|---------|
| View current subscription | ✅ | Subscription detail API |
| Compare plans | ✅ | Plans API |
| Upgrade | ✅ | Upgrade API |
| Downgrade | ✅ | Downgrade API |
| Change billing interval | ✅ | Plan/price change |
| Manage seats | ✅ | Quantity change API |
| Cancel subscription | ✅ | Cancel API |
| Reactivate | ✅ | Reactivate API |
| View subscription history | ✅ | History API |
| Confirmation for consequential actions | ✅ | UI confirmations |

## P19-039 — Usage & Resource Consumption Dashboard

| Display | Status | Details |
|---------|--------|---------|
| Document usage | ✅ | Usage aggregates |
| OCR usage | ✅ | Usage aggregates |
| Storage usage | ✅ | Usage aggregates |
| Reconciliation usage | ✅ | Usage aggregates |
| Seat consumption | ✅ | Entitlements |
| API usage | ✅ | Usage aggregates |
| Usage trends | ✅ | Forecasting API |
| Included allowances | ✅ | Plan limits |
| Overage details | ✅ | Overage from aggregates |
| Threshold warnings | ✅ | Threshold alerts |
| Measurement explanation | ✅ | Documented per metric |

**No misleading visualizations** — all data from authoritative backend.

## P19-040 — Billing History & Payment Methods

| Capability | Status | Details |
|------------|--------|---------|
| Invoice list | ✅ | Invoices API |
| Invoice detail | ✅ | Invoice detail API |
| Invoice downloads | ✅ | PDF endpoint |
| Payment history | ✅ | Payment attempts API |
| Refund history | ✅ | Refunds API |
| Credit notes | ✅ | Credit notes API |
| Outstanding balance | ✅ | Invoice amount_due |
| Payment method management | ✅ | Payment methods API |
| Provider-secured payment methods | ✅ | Tokenized only |

## API Endpoints (Customer-Facing)

All `/api/v1/billing/*` endpoints are accessible to authenticated customers with organization context and `financial.read` capability.
