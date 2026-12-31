# P14-003 — Revenue Analytics

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-003  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Revenue Analytics Assessment

InvoiceTruth foundation layer supports:

- Billing models (invoices, payments, subscriptions) from Phase 01
- Revenue snapshots and MRR movements from Phase 01
- Audit logging for all changes

**Gap:** No revenue analytics engine exists. Phase 14-003 must define revenue calculation and analytics.

---

## 2. Revenue Analytics Overview

Revenue analytics provides visibility into recurring revenue, growth, churn, and customer lifetime value.

---

## 3. Revenue Metrics

| Metric | Definition | Calculation |
|--------|------------|-------------|
| MRR | Monthly Recurring Revenue | Sum of active subscription monthly fees |
| ARR | Annual Recurring Revenue | MRR × 12 |
| Churn Rate | % of customers cancelling | Cancelled MRR ÷ Previous MRR |
| Expansion Revenue | Revenue from upgrades | New MRR − Churned MRR − New Customer MRR |
| NRR | Net Revenue Retention | (Starting MRR + Expansion − Churn) ÷ Starting MRR |
| LTV | Customer Lifetime Value | Average revenue per customer ÷ Churn rate |
| CAC Payback | Months to recover CAC | CAC ÷ (MRR × Gross Margin) |
| New Business MRR | MRR from new customers | Sum of new subscription MRR |
| Reactivation MRR | MRR from reactivated customers | Sum of reactivated subscription MRR |
| Contraction MRR | MRR lost from downgrades | Sum of downgraded subscription MRR |

---

## 4. Revenue Recognition

| Method | Description | Use Case |
|--------|-------------|----------|
| Cash basis | Recognize when payment received | Simple businesses |
| Accrual basis | Recognize when service provided | GAAP compliance |
| Percentage of completion | Recognize over service period | Long-term contracts |

**Rule:** Revenue recognition method is configurable per organization — never hardcoded.

---

## 5. Revenue by Customer Segment

| Segment | Criteria | MRR | Count |
|---------|----------|-----|-------|
| Enterprise | >$10,000/mo | $45,000 | 3 |
| Business | $2,000–$10,000/mo | $36,000 | 8 |
| Professional | $500–$2,000/mo | $15,000 | 15 |
| Starter | $100–$500/mo | $4,500 | 15 |
| Free | $0/mo | $0 | 4 |

---

## 6. Revenue by Plan

| Plan | MRR | Count | % of Total |
|------|-----|-------|------------|
| Enterprise | $45,000 | 3 | 45% |
| Business | $36,000 | 8 | 36% |
| Professional | $15,000 | 15 | 15% |
| Starter | $4,500 | 15 | 4% |
| Free | $0 | 15 | 0% |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_revenue_metrics` | Revenue metric snapshots |
| `financial_revenue_by_segment` | Revenue by customer segment |
| `financial_revenue_by_plan` | Revenue by plan |

### 7.2 Revenue Metric Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `metric_name` | String(50) | mrr, arr, churn, expansion, nrr |
| `metric_value` | Numeric(19,4) | Not nullable |
| `currency` | String(3) | ISO 4217 |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `calculated_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 7.3 Indexes / Constraints

- Index on `(organization_id, metric_name, period_start)` for metric queries
- Index on `currency` for currency-based queries
- Foreign key: `organization_id` → `organizations.id`
- Check constraint on metric_name enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/revenue/mrr` | Get MRR metrics | financial.read |
| GET | `/api/v1/financial/revenue/arr` | Get ARR metrics | financial.read |
| GET | `/api/v1/financial/revenue/churn` | Get churn metrics | financial.read |
| GET | `/api/v1/financial/revenue/nrr` | Get NRR metrics | financial.read |
| GET | `/api/v1/financial/revenue/segments` | Get revenue by segment | financial.read |
| GET | `/api/v1/financial/revenue/plans` | Get revenue by plan | financial.read |
| GET | `/api/v1/financial/revenue/trend` | Get revenue trend | financial.read |
| POST | `/api/v1/financial/revenue/calculate` | Calculate revenue metrics | financial.configure |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| **P14-003** | Revenue analytics | Revenue metrics calculated; dashboards working |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| P14-009 | Vendor/customer analytics | Analytics implemented |
| P14-010 | Tax reporting | Tax reports implemented |
| P14-011 | Compliance reporting | Compliance reports implemented |
| P14-012 | Multi-currency reporting | Multi-currency implemented |
| P14-013 | Real-time vs batch | Real-time + batch implemented |
| P14-014 | Data retention | Retention implemented |
| P14-015 | Financial security | Security hardened |
| P14-016 | Financial testing | Full test suite |
| P14-017 | Financial API | APIs documented |
| P14-018 | Financial schema | Schema migrated |
| P14-019 | Multi-tenant | Tenant isolation verified |
| P14-020 | Performance | Performance optimized |
| P14-021 | Integration | Integration with BusinessPulse verified |
| P14-022 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All currency codes must be ISO 4217 (String(3))
3. Revenue calculations must be auditable with actor, timestamp, method
4. Reconciliation and PayMatch revenue data must never be conflated
5. Tenant isolation on all revenue queries
6. Revenue recognition methods are configurable per organization

---

## 9. Immediate Next Steps

1. Review revenue metrics with stakeholders
2. Implement revenue calculation engine
3. Add MRR/ARR/churn/NRR calculations
4. Create revenue dashboard components
5. Add revenue trend visualization
6. Implement revenue recognition methods
7. Obtain sign-off on revenue analytics design