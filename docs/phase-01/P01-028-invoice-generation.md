# P01-028 — Invoice Generation

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-028  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Invoice Generation Assessment

InvoiceTruth foundation layer supports invoice generation through:

- Billing accounts per organization
- Usage metering and aggregation
- Tax configuration foundation
- PDF generation infrastructure

---

## 2. Invoice Generation Requirements

| ID | Requirement |
|----|-------------|
| IG-01 | Generate invoices from subscription + usage data |
| IG-02 | Line items for subscription fees, usage overage, add-ons |
| IG-03 | Tax calculation (CGST/SGST/IGST for India) |
| IG-04 | Invoice numbering per organization |
| IG-05 | Invoice PDF generation |
| IG-06 | Invoice immutability after issuance |
| IG-07 | Tenant isolation on all invoice data |
| IG-08 | Invoice status tracking (draft, issued, paid, void, overdue) |
| IG-09 | Credit notes for adjustments |
| IG-10 | Invoice delivery via notifications |

---

## 3. Invoice Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `billing_account_id` | UUID | FK to billing_accounts.id |
| `invoice_number` | String(50) | Unique per organization |
| `status` | String(20) | draft, issued, paid, void, overdue |
| `subtotal` | Numeric(19,4) | Before tax |
| `tax_amount` | Numeric(19,4) | Tax amount |
| `total` | Numeric(19,4) | Subtotal + tax |
| `currency` | String(3) | ISO 4217 |
| `issued_at` | DateTime(timezone=True) | Issue timestamp |
| `due_at` | DateTime(timezone=True) | Due date |
| `paid_at` | DateTime(timezone=True) | Payment timestamp |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Invoice Line Item Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `invoice_id` | UUID | FK to invoices.id |
| `description` | String(255) | Line item description |
| `quantity` | Numeric(19,4) | Quantity |
| `unit_price` | Numeric(19,4) | Price per unit |
| `line_total` | Numeric(19,4) | Quantity × unit price |
| `tax_rate` | Numeric(5,4) | Tax rate percentage |
| `tax_amount` | Numeric(19,4) | Tax amount for line |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Invoice Status Lifecycle

| Status | Description | Transition |
|--------|-------------|------------|
| `draft` | Invoice being prepared | → `issued` |
| `issued` | Invoice sent to customer | → `paid` or `void` or `overdue` |
| `paid` | Invoice fully paid | Terminal |
| `void` | Invoice cancelled | Terminal |
| `overdue` | Invoice past due date | → `paid` or `void` |

---

## 6. Tax Calculation (India GST)

| Tax Type | Applicability | Rate |
|----------|--------------|------|
| CGST | Intra-state supply | Up to 9% |
| SGST | Intra-state supply | Up to 9% |
| IGST | Inter-state supply | Up to 18% |

**Rule:** Tax configuration per organization (GSTIN, place of supply).

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for invoice generation.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `invoices` | Invoice records |
| `invoice_lines` | Invoice line items |
| `invoice_taxes` | Tax breakdown per invoice |

### 7.3 Indexes / constraints

- Unique constraint on invoice_number per organization
- Index on `organization_id` for tenant-scoped queries
- Index on `status` for status-based queries
- Index on `due_at` for overdue detection
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `billing_account_id` → `billing_accounts.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/invoices` — List invoices
- `GET /api/v1/billing/invoices/{id}` — Get invoice detail
- `POST /api/v1/billing/invoices` — Create invoice
- `POST /api/v1/billing/invoices/{id}/issue` — Issue invoice
- `POST /api/v1/billing/invoices/{id}/void` — Void invoice
- `GET /api/v1/billing/invoices/{id}/pdf` — Download invoice PDF
- `POST /api/v1/billing/invoices/{id}/mark-paid` — Mark invoice as paid

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.adjust` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| P01-027 | Billing accounts | Billing account per organization |
| **P01-028** | Invoice generation | Invoices generated; PDFs real; tax configurable |
| P01-029 to P01-036 | Billing continued | Payments, refunds, ledger, dunning |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Invoice immutability after issuance.
5. Currency codes must be ISO 4217 (String(3)).
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define invoice schema and line item schema
2. Implement invoice generation from subscription + usage
3. Add tax calculation (CGST/SGST/IGST for India)
4. Implement PDF generation for invoices
5. Add invoice status lifecycle management