# P01-034 — Billing Ledger & Reconciliation

**Product:** InvoiceTruth  
**Phase:** 01 — Foundation & Identity Infrastructure  
**Prompt:** P01-034  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Billing Ledger Assessment

InvoiceTruth foundation layer supports billing ledger through:

- Payment collection framework
- Invoice generation framework
- Refund framework
- Audit logging for ledger operations

---

## 2. Billing Ledger Requirements

| ID | Requirement |
|----|-------------|
| LD-01 | Append-only billing transaction ledger |
| LD-02 | Every financial transaction recorded |
| LD-03 | Transaction types: payment, refund, adjustment, credit, charge |
| LD-04 | Running balance per organization |
| LD-05 | Reconciliation with payment provider |
| LD-06 | Tenant isolation on all ledger data |
| LD-07 | Ledger immutability (no edits/deletes) |
| LD-08 | Ledger export for audit/compliance |

---

## 3. Ledger Entry Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `transaction_type` | String(50) | payment, refund, adjustment, credit, charge |
| `amount` | Numeric(19,4) | Transaction amount |
| `currency` | String(3) | ISO 4217 |
| `reference_id` | UUID | Reference to source transaction |
| `reference_type` | String(50) | invoice, payment, refund, adjustment |
| `description` | String(255) | Transaction description |
| `running_balance` | Numeric(19,4) | Balance after this transaction |
| `created_at` | DateTime(timezone=True) | Default now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Transaction Types

| Type | Description | Direction |
|------|-------------|-----------|
| `charge` | Invoice charge to customer | Debit |
| `payment` | Customer payment received | Credit |
| `refund` | Refund to customer | Debit |
| `adjustment` | Manual adjustment | Debit/Credit |
| `credit` | Credit note applied | Credit |

---

## 5. Reconciliation Process

```
1. Export ledger entries for period
2. Export payment provider transactions for period
3. Match entries by reference ID and amount
4. Identify unmatched entries
5. Investigate discrepancies
6. Record reconciliation result
7. Generate reconciliation report
```

---

## 6. Ledger Integrity Rules

| Rule | Description |
|------|-------------|
| Append-only | No edits or deletes after creation |
| Running balance | Calculated from all previous entries |
| Decimal-safe | All amounts use Numeric(19,4) |
| Tenant-scoped | All queries filtered by organization_id |
| Audit trail | Every entry has creation timestamp |

---

## 7. Database Implementation Plan

### 7.1 Fix existing migrations (`0001` through `0007`)

No schema changes needed for billing ledger.

### 7.2 New tables needed

| Table | Purpose |
|-------|---------|
| `billing_ledger` | Billing transaction ledger |

### 7.3 Indexes / constraints

- Index on `(organization_id, created_at)` for ledger queries
- Index on `transaction_type` for type-based queries
- Index on `reference_type` + `reference_id` for source lookups
- Foreign key: `organization_id` → `organizations.id`

---

## 8. API Implementation Plan

### 8.1 Endpoint groups

- `GET /api/v1/billing/ledger` — List ledger entries
- `GET /api/v1/billing/ledger/{id}` — Get ledger entry detail
- `GET /api/v1/billing/ledger/balance` — Get current balance
- `GET /api/v1/billing/ledger/reconcile` — Reconcile with provider
- `GET /api/v1/billing/ledger/export` — Export ledger data

### 8.2 Authorization

All endpoints require authenticated session + organization context + `financial.read` capability.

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
| **P01-034** | Billing ledger & reconciliation | Append-only ledger; reconciliation; export |
| P01-035 to P01-036 | Billing continued | Dunning, analytics |
| P01-037 to P01-044 | Admin workspace, analytics, runbooks | Production ready |

---

## Non-negotiable constraints

1. Never use floating-point for authoritative financial calculations.
2. Never hardcode subscription prices or usage limits.
3. Never auto-charge without valid authorization.
4. Ledger is append-only — no edits or deletes.
5. All amounts use Numeric(19,4) for decimal safety.
6. PayMatch and InvoiceTruth billing records must never be conflated.

---

## Immediate Next Steps

1. Define billing ledger schema
2. Implement ledger entry creation for all financial transactions
3. Add running balance calculation
4. Create reconciliation process with payment providers
5. Add ledger export functionality