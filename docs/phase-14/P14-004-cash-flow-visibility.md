# P14-004 — Cash Flow Visibility

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-004  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Cash Flow Assessment

InvoiceTruth foundation layer supports:

- Payment models from Phase 01
- Invoice models from Phase 01
- Bank transaction models from Phase 12
- Reconciliation matching from Phase 12

**Gap:** No cash flow visibility system exists. Phase 14-004 must define cash flow tracking and forecasting.

---

## 2. Cash Flow Overview

Cash flow visibility tracks money coming in (receipts) and going out (payments), providing visibility into cash position and forecasting.

---

## 3. Cash Flow Components

| Component | Description | Source |
|-----------|-------------|--------|
| Operating cash flow | Cash from core business operations | Invoices, payments |
| Investing cash flow | Cash from investments | Asset purchases/sales |
| Financing cash flow | Cash from financing activities | Loans, equity |
| Net cash flow | Total cash movement | Sum of all components |
| Cash balance | Current cash position | Bank reconciliation |

---

## 4. Cash Flow Statement

| Line Item | Period | Amount | Currency |
|-----------|--------|--------|----------|
| Beginning cash balance | Month | ₹5,00,000 | INR |
| Cash receipts from customers | Month | ₹8,00,000 | INR |
| Cash payments to suppliers | Month | (₹4,00,000) | INR |
| Cash payments for operations | Month | (₹2,00,000) | INR |
| Net cash from operations | Month | ₹2,00,000 | INR |
| Cash from investing | Month | (₹1,00,000) | INR |
| Cash from financing | Month | ₹50,000 | INR |
| Net change in cash | Month | ₹1,50,000 | INR |
| Ending cash balance | Month | ₹6,50,000 | INR |

---

## 5. Aging Analysis

### 5.1 Accounts Receivable Aging

| Age Bucket | Amount | % of Total | Customers |
|------------|--------|------------|-----------|
| Current (0–30 days) | ₹4,00,000 | 60% | 15 |
| 31–60 days | ₹1,50,000 | 22% | 5 |
| 61–90 days | ₹1,00,000 | 15% | 3 |
| 91–120 days | ₹50,000 | 7% | 2 |
| Over 120 days | ₹50,000 | 7% | 1 |
| **Total** | **₹6,50,000** | **100%** | **26** |

### 5.2 Accounts Payable Aging

| Age Bucket | Amount | % of Total | Vendors |
|------------|--------|------------|---------|
| Current (0–30 days) | ₹3,00,000 | 50% | 8 |
| 31–60 days | ₹1,00,000 | 17% | 3 |
| 61–90 days | ₹1,00,000 | 17% | 2 |
| 91–120 days | ₹50,000 | 8% | 1 |
| Over 120 days | ₹50,000 | 8% | 1 |
| **Total** | **₹6,00,000** | **100%** | **15** |

---

## 6. Cash Flow Forecasting

| Period | Inflow | Outflow | Net | Ending Balance |
|--------|--------|---------|-----|----------------|
| Week 1 | ₹2,00,000 | ₹1,50,000 | ₹50,000 | ₹7,00,000 |
| Week 2 | ₹1,50,000 | ₹1,80,000 | (₹30,000) | ₹6,70,000 |
| Week 3 | ₹3,00,000 | ₹2,00,000 | ₹1,00,000 | ₹7,70,000 |
| Week 4 | ₹1,00,000 | ₹2,50,000 | (₹1,50,000) | ₹6,20,000 |

**Rule:** Forecasting models are configurable per organization — never hardcoded.

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_cash_flow` | Cash flow statement records |
| `financial_cash_flow_forecast` | Cash flow forecasts |
| `financial_aging_ar` | Accounts receivable aging |
| `financial_aging_ap` | Accounts payable aging |

### 7.2 Cash Flow Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `beginning_balance` | Numeric(19,4) | Beginning cash balance |
| `cash_inflow` | Numeric(19,4) | Total cash inflow |
| `cash_outflow` | Numeric(19,4) | Total cash outflow |
| `net_cash_flow` | Numeric(19,4) | Net cash flow |
| `ending_balance` | Numeric(19,4) | Ending cash balance |
| `currency` | String(3) | ISO 4217 |
| `calculated_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 7.3 Indexes / Constraints

- Index on `(organization_id, period_start)` for period queries
- Index on `currency` for currency-based queries
- Foreign key: `organization_id` → `organizations.id`
- Check constraint on currency format (^[A-Z]{3}$)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET | `/api/v1/financial/cash-flow/statement` | Get cash flow statement | financial.read |
| GET | `/api/v1/financial/cash-flow/aging/ar` | Get AR aging | financial.read |
| GET | `/api/v1/financial/cash-flow/aging/ap` | Get AP aging | financial.read |
| GET | `/api/v1/financial/cash-flow/forecast` | Get cash flow forecast | financial.read |
| POST | `/api/v1/financial/cash-flow/calculate` | Calculate cash flow | financial.configure |
| GET | `/api/v1/financial/cash-flow/net-position` | Get net cash position | financial.read |

### 10.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.configure` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P14-001 | Blueprint | Blueprint documented |
| P14-002 | Domain model | Domain models defined |
| P14-003 | Revenue analytics | Revenue analytics implemented |
| **P14-004** | Cash flow visibility | Cash flow tracking implemented; forecasts generated |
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
3. Cash flow calculations must be auditable with actor, timestamp, method
4. Reconciliation and PayMatch cash flow data must never be conflated
5. Tenant isolation on all cash flow queries
6. Cash flow forecasting models are configurable per organization

---

## 9. Immediate Next Steps

1. Review cash flow model with stakeholders
2. Implement cash flow calculation engine
3. Add aging analysis (AR/AP)
4. Create cash flow dashboard components
5. Add forecasting models
6. Implement cash position tracking
7. Obtain sign-off on cash flow design