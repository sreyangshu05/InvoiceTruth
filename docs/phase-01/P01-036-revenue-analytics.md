# P01-036 — Revenue Analytics

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-036  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Revenue Analytics Assessment

InvoiceTruth foundation layer supports revenue analytics through:

- Billing ledger framework
- Invoice generation framework
- Subscription framework
- Audit logging for analytics events

---

## 2. Revenue Analytics Requirements

| ID | Requirement |
|----|-------------|
| RA-01 | Monthly Recurring Revenue (MRR) tracking |
| RA-02 | Annual Recurring Revenue (ARR) tracking |
| RA-03 | Churn rate calculation |
| RA-04 | Expansion revenue tracking |
| RA-05 | Revenue snapshot per period |
| RA-06 | Tenant isolation on all analytics data |
| RA-07 | Revenue forecasting |
| RA-08 | Analytics export for reporting |

---

## 3. Revenue Metrics

| Metric | Definition | Calculation |
|--------|------------|-------------|
| MRR | Monthly recurring revenue | Sum of active subscription monthly fees |
| ARR | Annual recurring revenue | MRR × 12 |
| Churn Rate | % of customers cancelling | Cancelled MRR ÷ Previous MRR |
| Expansion | Revenue from upgrades | New MRR − Churned MRR − New Customer MRR |
| NRR | Net Revenue Retention | (Starting MRR + Expansion − Churn) ÷ Starting MRR |

---

## 4. Revenue Snapshot Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `mrr` | Numeric(19,4) | Monthly recurring revenue |
| `arr` | Numeric(19,4) | Annual recurring revenue |
| `churn_mrr` | Numeric(19,4) | Churned MRR |
| `expansion_mrr` | Numeric(19,4) | Expansion MRR |
| `new_business_mrr` | Numeric(19,4) | New business MRR |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. MRR Movement Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `movement_type` | String(50) | new_business, expansion, contraction, churn, reactivation |
| `amount` | Numeric(19,4) | Movement amount |
| `subscription_id` | UUID | FK to subscriptions.id |
| `effective_date` | DateTime(timezone=True) | Movement effective date |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 6. Churn Event Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `subscription_id` | UUID | FK to subscriptions.id |
| `churn_type` | String(50) | voluntary, involuntary, downgrade |
| `churned_at` | DateTime(timezone=True) | Churn timestamp |
| `final_mrr` | Numeric(19,4) | MRR at churn |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for revenue analytics.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `revenue_snapshots` | Revenue snapshot per period |
| `mrr_movements` | MRR movement tracking |
| `churn_events` | Churn event records |

### 7.3 Indexes / constraints

- Index on `(organization_id, period_start)` for snapshot queries
- Index on `movement_type` for movement-based queries
- Index on `churn_type` for churn analysis
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `subscription_id` → `subscriptions.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/analytics/mrr` — Get MRR metrics
- `GET /api/v1/billing/analytics/arr` — Get ARR metrics
- `GET /api/v1/billing/analytics/churn` — Get churn metrics
- `GET /api/v1/billing/analytics/snapshots` — Get revenue snapshots
- `GET /api/v1/billing/analytics/movements` — Get MRR movements
- `GET /api/v1/billing/analytics/export` — Export analytics data

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `audit.read` capability.

---

## 9. Production-Readiness Roadmap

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
| **P01-036** | Revenue analytics | MRR/ARR tracking; churn calculation; snapshots |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. All amounts use Numeric(19,4) for decimal safety.
5. Tenant isolation on all analytics data.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define revenue snapshot schema
2. Implement MRR calculation engine
3. Add churn rate calculation
4. Create revenue snapshot generation (monthly)
5. Add analytics export functionality