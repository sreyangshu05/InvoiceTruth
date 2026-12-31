# P01-029 — Invoice Tax Configuration

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-029  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Invoice Tax Assessment

InvoiceTruth foundation layer supports invoice tax through:

- Billing accounts with tax ID
- Tax configuration foundation
- Currency support (ISO 4217)

---

## 2. Invoice Tax Requirements

| ID | Requirement |
|----|-------------|
| TX-01 | Tax configuration per organization (GSTIN, place of supply) |
| TX-02 | GSTIN validation for Indian organizations |
| TX-03 | CGST/SGST/IGST split logic for India |
| TX-04 | Tax rates per jurisdiction |
| TX-05 | Tax exemptions for eligible organizations |
| TX-06 | Tax reporting data for compliance |
| TX-07 | Tenant isolation on all tax data |

---

## 3. Tax Configuration Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, unique |
| `gstin` | String(15) | GSTIN for Indian orgs |
| `place_of_supply` | String(100) | State/country of supply |
| `tax_registered` | Boolean | Whether org is tax registered |
| `reverse_charge` | Boolean | Reverse charge applicability |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Tax Rate Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `jurisdiction` | String(100) | Tax jurisdiction (state/country) |
| `tax_type` | String(20) | CGST, SGST, IGST, VAT, etc. |
| `rate` | Numeric(5,4) | Tax rate percentage |
| `effective_from` | DateTime(timezone=True) | Rate effective date |
| `effective_to` | DateTime(timezone=True) | Rate expiry date |
| `is_active` | Boolean | Whether rate is active |

---

## 5. GST Supply Types

| Supply Type | Description | Tax Treatment |
|-------------|-------------|---------------|
| Intra-state | Supplier and customer in same state | CGST + SGST |
| Inter-state | Supplier and customer in different states | IGST |
| Export | Customer outside country | Zero-rated |
| SEZ | Special Economic Zone | Zero-rated with refund |

---

## 6. Tax Calculation Logic

| Scenario | CGST | SGST | IGST |
|----------|------|------|------|
| Intra-state (same state) | 9% | 9% | 0% |
| Inter-state (different state) | 0% | 0% | 18% |
| Export | 0% | 0% | 0% |

**Rule:** Tax rates are configurable, never hardcoded.

---

## 7. Tax Exemptions

| Exemption Type | Description | Required Documentation |
|----------------|-------------|----------------------|
| Small business | Below threshold turnover | Registration certificate |
| Export | Zero-rated export | Export documentation |
| SEZ | Special Economic Zone | SEZ registration |
| Government | Government entity | Government ID |

---

## 8. Database Implementation Plan

### 8.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for invoice tax.

### 8.2 New tables needed

| Table | Purpose |
|-------|---------|
| `tax_configurations` | Tax config per organization |
| `tax_rates` | Tax rates per jurisdiction |
| `gst_supply_types` | GST supply type definitions |
| `tax_exemptions` | Tax exemption records |

### 8.3 Indexes / constraints

- Unique constraint on `organization_id` for tax config
- Index on `jurisdiction` for tax rate lookups
- Index on `tax_type` for type-based queries
- Foreign key: `organization_id` → `organizations.id`

---

## 9. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/tax/config` — Get tax configuration
- `PUT /api/v1/billing/tax/config` — Update tax configuration
- `GET /api/v1/billing/tax/rates` — List tax rates
- `POST /api/v1/billing/tax/rates` — Create tax rate
- `GET /api/v1/billing/tax/gstin/validate` — Validate GSTIN
- `GET /api/v1/billing/tax/exemptions` — List tax exemptions

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.adjust` capability.

---

## 10. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| P01-027 | Billing accounts | Billing account per organization |
| P01-028 | Invoice generation | Invoices generated; PDFs real; tax configurable |
| **P01-029** | Invoice tax configuration | GSTIN validation; CGST/SGST/IGST split |
| P01-030 to P01-036 | Billing continued | Payments, refunds, ledger, dunning |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode tax rates — all configurable.
3. Never auto-charge without valid authorization.
4. GSTIN validation for Indian organizations.
5. Currency codes must be ISO 4217 (String(3)).
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define tax configuration schema per organization
2. Implement GSTIN validation for Indian orgs
3. Add CGST/SGST/IGST split logic
4. Create tax rate management endpoints
5. Add tax exemption tracking