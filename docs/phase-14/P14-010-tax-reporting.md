# P14-010 — Tax Reporting

**Product:** InvoiceTruth  
**Phase:** 14 — Financial Intelligence & Reporting  
**Prompt:** P14-010  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Tax Reporting Assessment

InvoiceTruth foundation layer supports:

- Tax configuration from Phase 01
- GSTIN validation from Phase 01
- CGST/SGST/IGST split logic from Phase 01
- Tax rates and jurisdictions from Phase 01

**Gap:** No tax reporting system exists. Phase 14-010 must define tax report generation and compliance.

---

## 2. Tax Reporting Overview

Tax reporting generates tax-compliant reports for GST, VAT, sales tax, and other tax obligations.

---

## 3. Tax Report Types

| Report Type | Description | Frequency |
|-------------|-------------|-----------|
| GST GSTR-1 | Outward supplies details | Monthly/Quarterly |
| GST GSTR-3B | Summary return | Monthly |
| GST GSTR-2A | Inward supplies auto-populated | Monthly |
| VAT return | Value-added tax return | Monthly/Quarterly |
| Sales tax report | Sales tax collected | Monthly/Quarterly |
| Tax liability report | Total tax liability | Monthly/Quarterly |
| Tax paid report | Total tax paid | Monthly/Quarterly |
| Tax reconciliation | Tax collected vs paid | Monthly/Quarterly |

---

## 4. GST GSTR-1 Report

| Field | Description |
|-------|-------------|
| GSTIN | Goods and Services Tax Identification Number |
| Legal name | Registered business name |
| Trade name | Business trading name |
| Period | Return period (month/year) |
| Outward supplies | Total value of outward supplies |
| Taxable value | Value on which tax is calculated |
| CGST | Central GST amount |
| SGST | State GST amount |
| IGST | Integrated GST amount |
| Cess | Cess amount (if applicable) |
| Total tax | Total tax liability |

---

## 5. Tax Liability Report

| Tax Type | Collected | Paid | Liability |
|----------|-----------|------|-----------|
| CGST | ₹50,000 | ₹45,000 | ₹5,000 |
| SGST | ₹50,000 | ₹45,000 | ₹5,000 |
| IGST | ₹30,000 | ₹25,000 | ₹5,000 |
| Cess | ₹5,000 | ₹4,000 | ₹1,000 |
| **Total** | **₹1,35,000** | **₹1,19,000** | **₹16,000** |

---

## 6. Tax Configuration Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `gstin` | String(15) | GSTIN for Indian orgs |
| `tax_registered` | Boolean | Default false |
| `reverse_charge` | Boolean | Default false |
| `place_of_supply` | String(100) | State/country of supply |
| `tax_rates` | JSONB | Tax rate configuration |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 7. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `financial_tax_reports` | Tax report definitions |
| `financial_tax_report_executions` | Tax report execution history |
| `financial_tax_liability` | Tax liability calculations |

### 8.2 Tax Report Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `report_type` | String(50) | gstr1, gstr3b, vat, sales_tax, etc. |
| `period_start` | DateTime(timezone=True) | Period start |
| `period_end` | DateTime(timezone=True) | Period end |
| `taxable_value` | Numeric(19,4) | Taxable value |
| `cgst_amount` | Numeric(19,4) | CGST amount |
| `sgst_amount` | Numeric(19,4) | SGST amount |
| `igst_amount` | Numeric(19,4) | IGST amount |
| `cess_amount` | Numeric(19,4) | Cess amount |
| `total_tax` | Numeric(19,4) | Total tax |
| `currency` | String(3) | ISO 4217 |
| `status` | String(20) | draft, submitted, acknowledged |
| `filing_date` | DateTime(timezone=True) | Filing date |
| `acknowledgment_number` | String(100) | GST acknowledgment number |
| `created_by` | UUID | FK to users.id |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 8.3 Indexes / Constraints

- Index on `(organization_id, report_type, period_start)` for report queries
- Index on `status` for status-based queries
- Index on `gstin` for GSTIN queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `created_by` → `users.id`
- Check constraint on currency format (^[A-Z]{3}$)
- Check constraint on report_type enum
- Check constraint on status enum

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

| Method | Path | Description | Capability |
|--------|------|-------------|------------|
| GET/POST | `/api/v1/financial/tax/reports` | Tax report CRUD | financial.read / financial.configure |
| GET/PUT/DELETE | `/api/v1/financial/tax/reports/{id}` | Tax report detail | financial.read / financial.configure |
| POST | `/api/v1/financial/tax/reports/{id}/generate` | Generate tax report | financial.read |
| POST | `/api/v1/financial/tax/reports/{id}/file` | File tax report | financial.configure |
| GET | `/api/v1/financial/tax/liability` | Get tax liability | financial.read |
| GET | `/api/v1/financial/tax/gstin/{gstin}` | Validate GSTIN | financial.read |
| GET | `/api/v1/financial/tax/rates` | Get tax rates | financial.read |
| POST | `/api/v1/financial/tax/rates` | Create tax rate | financial.configure |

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
| P14-009 | Vendor/customer analytics | Analytics implemented |
| **P14-010** | Tax reporting | Tax reports implemented; GSTIN validation working |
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
3. GSTIN validation must follow official format
4. Tax calculations must be auditable with actor, timestamp, method
5. Reconciliation and PayMatch tax data must never be conflated
6. Tenant isolation on all tax queries
7. Tax rates must be configurable per organization

---

## 9. Immediate Next Steps

1. Review tax reporting requirements with stakeholders
2. Implement tax report CRUD
3. Add GSTIN validation
4. Create tax calculation engine
5. Implement tax report generation (GSTR-1, GSTR-3B, etc.)
6. Add tax liability tracking
7. Obtain sign-off on tax reporting design