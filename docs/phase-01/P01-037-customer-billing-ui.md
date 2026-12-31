# P01-037 — Customer Billing Dashboard UI

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-037  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Customer Billing UI Assessment

InvoiceTruth frontend already carries billing UI scaffolding:

- `apps/web/src/components/billing/PricingPage.tsx` — Public pricing page
- `apps/web/src/pages/billing/` — BillingDashboardPage, BillingHistoryPage, SubscriptionManagementPage, UsageDashboardPage
- Hooks: `useAuth.ts`, `useOrganization.ts`

---

## 2. Customer Billing UI Requirements

| ID | Requirement |
|----|-------------|
| UI-01 | Billing dashboard showing current plan and subscription status |
| UI-02 | Invoice history and download |
| UI-03 | Subscription management (upgrade, downgrade, cancel) |
| UI-04 | Usage dashboard with quota consumption |
| UI-05 | Payment method management |
| UI-06 | Billing account information |
| UI-07 | Pricing page with plan comparison |
| UI-08 | Tenant isolation on all UI data |

---

## 3. Billing Dashboard Pages

| Page | Path | Description |
|------|------|-------------|
| Billing Dashboard | `/billing` | Current plan, subscription status, next renewal |
| Billing History | `/billing/history` | Invoice list, download, status |
| Subscription Management | `/billing/subscription` | Upgrade, downgrade, cancel, reactivate |
| Usage Dashboard | `/billing/usage` | Quota consumption, usage trends |
| Payment Methods | `/billing/payment-methods` | Add, edit, remove payment methods |

---

## 4. Dashboard Data Requirements

| Component | Data Source | Authorization |
|-----------|-------------|---------------|
| Current plan | Subscription service | `financial.read` |
| Subscription status | Subscription service | `financial.read` |
| Invoice history | Invoice service | `financial.read` |
| Usage metrics | Usage metering service | `financial.read` |
| Payment methods | Payment service | `payment.manage` |
| Billing account | Billing account service | `financial.read` |

---

## 5. Frontend Components

| Component | Location | Purpose |
|-----------|----------|---------|
| PricingPage | `components/billing/PricingPage.tsx` | Public pricing page |
| BillingDashboardPage | `pages/billing/BillingDashboardPage.tsx` | Main billing dashboard |
| BillingHistoryPage | `pages/billing/BillingHistoryPage.tsx` | Invoice history |
| SubscriptionManagementPage | `pages/billing/SubscriptionManagementPage.tsx` | Subscription management |
| UsageDashboardPage | `pages/billing/UsageDashboardPage.tsx` | Usage monitoring |

---

## 6. API Integration

| Frontend Hook | Backend Endpoint | Purpose |
|---------------|------------------|---------|
| `useBilling()` | `GET /api/v1/billing/subscriptions` | Subscription data |
| `useInvoices()` | `GET /api/v1/billing/invoices` | Invoice data |
| `useUsage()` | `GET /api/v1/usage/aggregates` | Usage data |
| `usePaymentMethods()` | `GET /api/v1/billing/payment-methods` | Payment method data |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for customer billing UI.

---

## 8. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| P01-027 | Billing accounts | Billing account per organization |
| P01-028 | Invoice generation | Invoices generated; PDFs real; tax configurable |
| P01-029 | Invoice tax configuration | GSTIN validation; CGST/SGST/IGST split |
| P01-030 | Invoice PDF generation & delivery | Real PDF generation; email delivery |
| P01-031 | Payment collection & processing | Checkout, authorization, capture, refunds |
| P01-032 | Payment webhook processing | Signature verification; idempotency; replay protection |
| P01-033 | Payment refunds & adjustments | Full/partial refunds; approval workflow; ledger |
| P01-034 | Billing ledger & reconciliation | Append-only ledger; reconciliation; export |
| P01-035 | Dunning policies & failed payment recovery | Retry scheduling; escalation; suspension |
| P01-036 | Revenue analytics | MRR/ARR tracking; churn calculation; snapshots |
| **P01-037** | Customer billing dashboard UI | Backend-driven UI for customers |
| P01-038 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations in UI.
2. Never hardcode subscription prices or usage limits in UI.
3. All UI data must be backend-driven with proper authorization.
4. Tenant isolation on all UI data.
5. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Verify existing billing UI components are functional
2. Implement frontend hooks for billing data
3. Add invoice download functionality
4. Create subscription management UI (upgrade/downgrade/cancel)
5. Add usage dashboard with quota consumption