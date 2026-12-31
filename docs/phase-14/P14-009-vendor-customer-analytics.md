# P14-009 — Vendor & Customer Analytics

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-009  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Vendor/Customer Analytics Assessment

InvoiceTruth foundation layer supports:

- Vendor models from Phase 12
- Customer/user models from Phase 01
- Invoice and payment models from Phase 01
- Reconciliation models from Phase 12

**Gap:** No vendor/customer analytics system exists. Phase 14-009 must define analytics for vendors and customers.

---

## 2. Vendor & Customer Analytics Overview

Vendor and customer analytics provides visibility into transaction volumes, payment behavior, credit risk, and relationship health with vendors and customers.

---

## 3. Vendor Analytics

| Metric | Definition | Calculation |
|--------|------------|-------------|
| Total spend | Total amount paid to vendor | Sum of payments to vendor |
| Invoice count | Number of invoices from vendor | Count of invoices |
| Average invoice amount | Average amount per invoice | Total spend ÷ Invoice count |
| Payment terms compliance | % invoices paid on time | Paid on time ÷ Total invoices |
| Dispute count | Number of disputes with vendor | Count of disputes |
| Dispute rate | % of invoices disputed | Disputes ÷ Total invoices |
| Last transaction date | Most recent transaction | Max(transaction date) |
| Relationship duration | Time since first transaction | Current date - First transaction |

---

## 4. Customer Analytics

| Metric | Definition | Calculation |
|--------|------------|-------------|
| Total revenue | Total amount received from customer | Sum of payments from customer |
| Invoice count | Number of invoices to customer | Count of invoices |
| Average invoice amount | Average amount per invoice | Total revenue ÷ Invoice count |
| Payment terms compliance | % invoices paid on time | Paid on time ÷ Total invoices |
| Dispute count | Number of disputes with customer | Count of disputes |
| Dispute rate | % of invoices disputed | Disputes ÷ Total invoices |
| Last transaction date | Most recent transaction | Max(transaction date) |
| Customer lifetime value | Total expected revenue | Total revenue × Retention factor |
| Churn risk | Probability of customer churn | Based on payment behavior |

---

## 5. Vendor Performance Report

| Vendor | Total Spend | Invoice Count | Avg. Amount | Payment Terms | Disputes | Last Transaction |
|--------|-------------|---------------|-------------|---------------|----------|------------------|
| Acme Corp | ₹5,00,000 | 25 | ₹20,000 | Net 30 | 2 | Dec 15, 2026 |
| Beta Suppliers | ₹3,00,000 | 18 | ₹16,667 | Net 15 | 1 | Dec 10, 2026 |
| Gamma Traders | ₹2,00,000 | 12 | ₹16,667 | Net 45 | 0 | Dec 5, 2026 |
| Delta Corp | ₹1,50,000 | 8 | ₹18,750 | Net 60 | 3 | Nov 28, 2026 |

---

## 6. Customer Payment Behavior

| Customer | Total Revenue | Invoice Count | Avg. Amount | Payment Terms | Disputes | Churn Risk |
|----------|---------------|---------------|-------------|---------------|----------|------------|
| Retail Co | ₹8,00,000 | 40 | ₹20,000 | Net 30 | 1 | Low |
| Wholesale Inc | ₹6,00,000 | 30 | ₹20,000 | Net 15 | 2 | Medium |
| E-com Ltd | ₹4,00,000 | 20 | ₹20,000 | Net 45 | 0 | Low |
| Service Pvt | ₹2,00,000 | 10 | ₹20,000 | Net 60 | 1 | High |

---

## 7. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_vendor_analytics` | Vendor analytics snapshots |
| `financial_customer_analytics` | Customer analytics snapshots |

### 8.2 Vendor Analytics Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `vendor_id` | UUID | FK to vendors.id |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `total_spend` | Numeric(19,4) | Total amount paid |
| `invoice_count` | Integer | Number of invoices |
| `average_amount` | Numeric(19,4) | Average invoice amount |
| `payment_terms_compliance` | Numeric(5,2) | % paid on time |
| `dispute_count` | Integer | Number of disputes |
| `dispute_rate` | Numeric(5,2) | % of invoices disputed |
| `last_transaction_date` | DateTime(timezone=True) | Most recent transaction |
| `currency` | String(3) | ISO 4217 |
| `calculated_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 8.3 Customer Analytics Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `customer_id` | UUID | FK to users.id |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `total_revenue` | Numeric(19,4) | Total amount received |
| `invoice_count` | Integer | Number of invoices |
| `average_amount` | Numeric(19,4) | Average invoice amount |
| `payment_terms_compliance` | Numeric(5,2) | % paid on time |
| `dispute_count` | Integer | Number of disputes |
| `dispute_rate` | Numeric(5,2) | % of invoices disputed |
| `last_transaction_date` | DateTime(timezone=True) | Most recent transaction |
| `customer_lifetime_value` | Numeric(19,4) | CLV estimate |
| `churn_risk` | String(20) | low, medium, high |
| `currency` | String(3) | ISO 4217 |
| `calculated_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 8.4 Indexes / Constraints

- Index on `(organization_id, vendor_id, period_start)` for vendor queries
- Index on `(organization_id, customer_id, period_start)` for customer queries
- Index on `currency` for currency-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `vendor_id` → `vendors.id`
- Foreign key: `customer_id` → `users.id`
- Check constraint on currency format (^[A-Z]{3}$)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/analytics/vendors` | Get vendor analytics | financial.read |
| GET | `/api/v1/financial/analytics/vendors/{id}` | Get vendor detail | financial.read |
| GET | `/api/v1/financial/analytics/customers` | Get customer analytics | financial.read |
| GET | `/api/v1/financial/analytics/customers/{id}` | Get customer detail | financial.read |
| GET | `/api/v1/financial/analytics/top-vendors` | Get top vendors by spend | financial.read |
| GET | `/api/v1/financial/analytics/top-customers` | Get top customers by revenue | financial.read |
| GET | `/api/v1/financial/analytics/payment-behavior` | Get payment behavior | financial.read |
| POST | `/api/v1/financial/analytics/calculate` | Calculate analytics | financial.configure |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| P14-004 | Cash flow visibility | Cash flow implemented |
| P14-005 | KPI dashboards | KPI dashboards implemented |
| P14-006 | Custom report builder | Report builder implemented |
| P14-007 | Scheduled reports | Scheduled reports implemented |
| P14-008 | Data export | Export implemented |
| **P14-009** | Vendor/customer analytics | Analytics implemented |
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
3. All analytics data scoped to current organization
4. All analytics access respects RBAC capabilities
5. Reconciliation and PayMatch analytics data must never be conflated
6. All analytics calculations must be auditable
7. Tenant isolation on all analytics queries

---

## 9. Immediate Next Steps

1. Review analytics metrics with stakeholders
2. Implement vendor analytics calculation engine
3. Implement customer analytics calculation engine
4. Add vendor/customer dashboard components
5. Create vendor/customer reports
6. Implement churn risk scoring
7. Obtain sign-off on analytics design