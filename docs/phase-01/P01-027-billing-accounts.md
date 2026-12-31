# P01-027 — Billing Accounts

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-027  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Billing Accounts Assessment

InvoiceTruth foundation layer supports billing accounts through:

- Organization model (tenant entity)
- Auth/authorization for billing capability checks
- Tenant isolation for billing data

---

## 2. Billing Account Requirements

| ID | Requirement |
|----|-------------|
| BA-01 | One billing account per organization |
| BA-02 | Billing account linked to organization |
| BA-03 | Billing contact information (email, name, address) |
| BA-04 | Tax identification (GSTIN, VAT, etc.) |
| BA-05 | Currency preference (ISO 4217) |
| BA-06 | Billing interval preference (monthly/annual) |
| BA-07 | Payment method association |
| BA-08 | Invoice delivery preferences |
| BA-09 | Tenant isolation on all billing account data |

---

## 3. Billing Account Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id, unique |
| `billing_email` | String(255) | Not nullable |
| `billing_name` | String(255) | Not nullable |
| `billing_address` | JSONB | Address details |
| `tax_id` | String(100) | GSTIN/VAT/etc. |
| `currency` | String(3) | ISO 4217, default INR |
| `billing_interval` | String(20) | monthly/annual |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Billing Account Lifecycle

| Operation | Description |
|-----------|-------------|
| Create | Create billing account when organization is created |
| Read | View billing account details |
| Update | Update billing contact, tax ID, currency, interval |
| Deactivate | Deactivate billing account (no new invoices) |
| Reactivate | Reactivate deactivated billing account |

---

## 5. Tax Identification

| Country | Tax ID Format | Example |
|---------|--------------|---------|
| India | GSTIN | 22AAAAA0000A1Z5 |
| US | EIN | 12-3456789 |
| EU | VAT | EU123456789 |
| UK | VAT | GB123456789 |

---

## 6. Currency Preferences

| Currency | Code | Symbol |
|----------|------|--------|
| Indian Rupee | INR | ₹ |
| US Dollar | USD | $ |
| Euro | EUR | € |
| British Pound | GBP | £ |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for billing accounts.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `billing_accounts` | Billing account per organization |

### 7.3 Indexes / constraints

- Unique constraint on `organization_id` (one billing account per org)
- Check constraint on `currency` format (^[A-Z]{3}$)
- Check constraint on `billing_interval` (monthly/annual)
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/accounts` — List billing accounts
- `GET /api/v1/billing/accounts/{id}` — Get billing account detail
- `PUT /api/v1/billing/accounts/{id}` — Update billing account
- `POST /api/v1/billing/accounts` — Create billing account

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` or `financial.adjust` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit criteria |
|-------|-------|---------------|
| P01-001 to P01-018 | Foundation layer complete | All foundation components implemented |
| P01-019 to P01-024 | Usage metering complete | Usage events flowing; dashboards working |
| P01-025 to P01-026 | Billing integration contracts | Provider abstraction; webhook processing |
| **P01-027** | Billing accounts | Billing account per organization |
| P01-028 to P01-036 | Billing, invoicing, tax continued | Invoices generated; tax configurable |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Currency codes must be ISO 4217 (String(3)).
5. One billing account per organization.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define billing account schema
2. Implement billing account CRUD endpoints
3. Link billing account to organization creation
4. Add tax ID validation per country
5. Add integration tests for billing account operations