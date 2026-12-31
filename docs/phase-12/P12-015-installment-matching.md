# P12-015 — Installment Payment Matching

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-015  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Installment Assessment

InvoiceTruth foundation layer supports:

- Invoice model with total_amount and status
- Payment model with amount and status
- Partial payment matching (from P12-014)
- Reconciliation matching engine (from P12-003)

**Gap:** No installment payment matching exists. Phase 12-015 must define installment plan tracking and matching.

---

## 2. Installment Overview

Installment payments allow a single invoice to be paid over multiple scheduled payments. Each installment is tracked individually and matched to bank transactions.

---

## 3. Installment Plan Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `invoice_id` | UUID | FK to invoices.id |
| `plan_name` | String(255) | Installment plan name |
| `total_installments` | Integer | Total number of installments |
| `installment_amount` | Numeric(19,4) | Amount per installment |
| `frequency` | String(20) | monthly, quarterly, yearly, custom |
| `start_date` | Date | First installment date |
| `end_date` | Date | Last installment date |
| `status` | String(20) | active, completed, cancelled, defaulted |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

---

## 4. Installment Record Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `installment_plan_id` | UUID | FK to installment_plans.id |
| `installment_number` | Integer | Installment sequence number |
| `due_date` | Date | Installment due date |
| `amount` | Numeric(19,4) | Installment amount |
| `status` | String(20) | pending, paid, partial, overdue, cancelled |
| `paid_amount` | Numeric(19,4) | Amount paid for this installment |
| `paid_at` | DateTime(timezone=True) | Payment date |
| `bank_transaction_id` | UUID | FK to bank_transactions.id |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 5. Installment Matching Logic

| Step | Description |
|------|-------------|
| 1 | Receive bank transaction |
| 2 | Find matching installment plans (same vendor, amount within tolerance) |
| 3 | Match transaction to specific installment (by amount + due date proximity) |
| 4 | Update installment status and paid amount |
| 5 | Update installment plan overall status |
| 6 | Check if all installments paid → Mark invoice as paid |
| 7 | Create reconciliation match record |

---

## 6. Installment Status Lifecycle

| State | Condition | Transition |
|-------|-----------|------------|
| `pending` | Installment created, not yet due | → `paid`, `partial`, `overdue` |
| `paid` | Full installment amount received | Terminal |
| `partial` | Partial payment received | → `paid` or `overdue` |
| `overdue` | Past due date, not fully paid | → `paid` or `defaulted` |
| `defaulted` | Installment not paid after grace period | Terminal |
| `cancelled` | Installment plan cancelled | Terminal |

---

## 7. Installment Plan Status

| State | Condition | Transition |
|-------|-----------|------------|
| `active` | Installment plan active, installments pending | → `completed`, `cancelled`, `defaulted` |
| `completed` | All installments paid | Terminal |
| `cancelled` | Plan cancelled by agreement | Terminal |
| `defaulted` | One or more installments defaulted | Terminal |

---

## 8. Grace Period Configuration

| Setting | Default Value | Configurable |
|---------|---------------|--------------|
| Grace period days | 7 days | Yes |
| Late fee percentage | 1.5% | Yes |
| Late fee flat amount | ₹0 | Yes |
| Default threshold | 30 days overdue | Yes |

**Rule:** All grace period and late fee settings are configurable per organization — never hardcoded.

---

## 9. Database Implementation Plan

### 9.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_installment_plans` | Installment plan definitions |
| `reconciliation_installment_records` | Individual installment records |

### 9.2 Indexes / Constraints

- Index on `(organization_id, status)` for plan queries
- Index on `invoice_id` for invoice lookups
- Index on `installment_plan_id` for record lookups
- Index on `due_date` for date-based queries
- Index on `status` for status-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `invoice_id` → `invoices.id`
- Foreign key: `installment_plan_id` → `reconciliation_installment_plans.id`
- Foreign key: `bank_transaction_id` → `bank_transactions.id`
- Check constraint on total_installments (> 0)
- Check constraint on installment_number (1 to total_installments)

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/installment-plans` — Plan CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/installment-plans/{id}` — Plan detail
- `GET /api/v1/reconciliation/installment-plans/{id}/installments` — List installments
- `GET/PUT/DELETE /api/v1/reconciliation/installments/{id}` — Installment detail
- `POST /api/v1/reconciliation/installments/{id}/match` — Match bank transaction
- `GET /api/v1/reconciliation/installments/overdue` — List overdue installments
- `POST /api/v1/reconciliation/installment-plans/{id}/cancel` — Cancel plan
- `GET /api/v1/reconciliation/installment-plans/{id}/schedule` — Payment schedule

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
| P12-014 | Partial payments | Partial payments |
| **P12-015** | Installment matching | Installment plans implemented; installment matching |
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
2. Installment amounts must sum to invoice total (within tolerance)
3. All grace period and late fee settings are configurable — never hardcoded
4. Installment matching is server-side only
5. Reconciliation and PayMatch records must never be conflated
6. All installment status changes must be auditable
7. Tenant isolation on all installment queries

---

## 9. Immediate Next Steps

1. Review installment model with stakeholders
2. Implement installment plan CRUD
3. Create installment record tracking
4. Add installment matching service
5. Implement grace period and late fee logic
6. Create installment schedule visualization
7. Obtain sign-off on installment design