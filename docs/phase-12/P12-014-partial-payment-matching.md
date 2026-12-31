# P12-014 — Partial Payment Matching

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-014  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Partial Payment Assessment

InvoiceTruth foundation layer supports:

- Invoice model with total_amount and status
- Payment model with amount and status
- Reconciliation matching engine (from P12-003)
- Confidence scoring system (from P12-006)

**Gap:** No partial payment matching exists. Phase 12-014 must define how partial payments are matched to invoices.

---

## 2. Partial Payment Overview

Partial payment matching handles cases where a bank transaction or payment covers only part of an invoice, or where multiple payments cover a single invoice.

---

## 3. Payment-to-Invoice Scenarios

| Scenario | Description | Match Logic |
|----------|-------------|-------------|
| Full payment | Single payment covers full invoice | Exact match |
| Partial payment | Single payment covers part of invoice | Partial match, remaining balance tracked |
| Multiple payments | Multiple payments cover one invoice | Cumulative match |
| Overpayment | Payment exceeds invoice amount | Excess flagged as credit |
| Split payment | One payment covers multiple invoices | Allocation across invoices |

---

## 4. Payment Allocation Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `payment_id` | UUID | FK to payment_attempts.id |
| `invoice_id` | UUID | FK to invoices.id |
| `allocated_amount` | Numeric(19,4) | Amount allocated to this invoice |
| `allocated_at` | DateTime(timezone=True) | Default now |
| `allocation_type` | String(50) | full, partial, credit, adjustment |
| `meta_data` | JSONB | Extensible metadata |

---

## 5. Invoice Balance Tracking

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `invoice_id` | UUID | FK to invoices.id |
| `total_amount` | Numeric(19,4) | Original invoice total |
| `paid_amount` | Numeric(19,4) | Total amount paid |
| `outstanding_amount` | Numeric(19,4) | Remaining balance |
| `credit_amount` | Numeric(19,4) | Excess payment as credit |
| `status` | String(20) | unpaid, partial, paid, overpaid |
| `last_payment_date` | DateTime(timezone=True) | Last payment date |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 6. Partial Payment Matching Logic

| Step | Description |
|------|-------------|
| 1 | Receive bank transaction or payment |
| 2 | Find matching invoices (same vendor, amount within tolerance) |
| 3 | Calculate outstanding balance for each invoice |
| 4 | Allocate payment to invoices (FIFO or configured rule) |
| 5.1 | If payment ≥ invoice total → Full match |
| 5.2 | If payment < invoice total → Partial match |
| 5.3 | If payment > invoice total → Full match + credit |
| 6 | Update invoice balance and status |
| 7 | Create payment allocation records |
| 8 | Run reconciliation confidence scoring |

---

## 7. Allocation Rules

| Rule Type | Description | Configuration |
|-----------|-------------|---------------|
| FIFO | Allocate to oldest invoice first | Default |
| FILO | Allocate to newest invoice first | Configurable |
| By amount | Allocate to largest invoice first | Configurable |
| By due date | Allocate to most overdue first | Configurable |
| Manual | User selects allocation | Configurable |

---

## 8. Invoice Status Lifecycle (Payment-aware)

| Status | Condition | Transition |
|--------|-----------|------------|
| `draft` | Invoice created, not sent | → `sent` |
| `sent` | Invoice sent to customer | → `partial` or `paid` or `overdue` |
| `partial` | Partial payment received | → `paid` or `overdue` |
| `paid` | Full payment received | Terminal |
| `overpaid` | Payment exceeds invoice total | Terminal (credit created) |
| `overdue` | Past due date, not fully paid | → `paid` or `overpaid` |
| `void` | Invoice cancelled | Terminal |

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_payment_allocations` | Payment-to-invoice allocations |
| `reconciliation_invoice_balances` | Invoice balance tracking |

### 9.2 Indexes / Constraints

- Index on `(organization_id, invoice_id)` for balance queries
- Index on `payment_id` for payment lookups
- Index on `invoice_id` for invoice lookups
- Index on `status` for status-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `payment_id` → `payment_attempts.id`
- Foreign key: `invoice_id` → `invoices.id`
- Check constraint on allocated_amount (> 0)
- Check constraint on outstanding_amount (>= 0)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET /api/v1/reconciliation/invoices/{id}/balance` — Get invoice balance
- `GET /api/v1/reconciliation/payments/{id}/allocations` — Get payment allocations
- `POST /api/v1/reconciliation/payments/{id}/allocate` — Allocate payment to invoices
- `POST /api/v1/reconciliation/allocations/{id}/adjust` — Adjust allocation
- `GET /api/v1/reconciliation/partial-payments` — List partial payments
- `POST /api/v1/reconciliation/partial-payments/{id}/apply-credit` — Apply credit to future invoice

### 10.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| P12-008 | Manual review | Review UI implemented |
| P12-009 | Match override | Override functionality |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| P12-013 | Cross-currency | Multi-currency support |
| **P12-014** | Partial payment matching | Partial payments matched; balances tracked |
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| P12-017 | Refunds | Refunds |
| P12-018 | Reporting | Reports generated |
| P12-019 | Performance | Performance optimized |
| P12-020 | Security | Security hardened |
| P12-021 | Testing | Full test suite |
| P12-022 | PayMatch integration | Integration verified |
| P12-023 | API design | APIs documented |
| P12-024 | Database schema | Schema migrated |
| P12-025 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations — `Numeric(19,4)`
2. All payment allocations must sum to the payment amount
3. Invoice outstanding_amount must never go negative (credit tracked separately)
4. Partial payment matching is server-side only
5. Reconciliation and PayMatch records must never be conflated
6. All allocation decisions must be auditable
7. Tenant isolation on all payment allocation queries

---

## 9. Immediate Next Steps

1. Review partial payment logic with stakeholders
2. Implement invoice balance tracking
3. Create payment allocation service
4. Add allocation rules engine (FIFO, FILO, etc.)
5. Implement overpayment credit handling
6. Create partial payment dashboard
7. Obtain sign-off on partial payment design