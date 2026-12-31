# P12-017 — Refund Matching

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-017  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Refund Assessment

InvoiceTruth foundation layer supports:

- Refund model (from Phase 01 billing)
- Payment collection framework (from Phase 01)
- Reconciliation matching engine (from P12-003)
- Payment allocation model (from P12-014)

**Gap:** No refund matching exists. Phase 12-017 must define how refunds are matched to original payments and invoices.

---

## 2. Refund Overview

Refund matching connects refund transactions to their original payments and invoices, ensuring refund amounts don't exceed original payment amounts and are properly accounted for.

---

## 3. Refund to Payment Matching

| Field | Original Payment | Refund | Match Rule |
|-------|-----------------|--------|------------|
| Amount | payment.amount | refund.amount | refund.amount ≤ payment.amount |
| Currency | payment.currency | refund.currency | Must match |
| Transaction ID | payment.provider_payment_id | refund.provider_refund_id | Link via refund record |
| Date | payment.paid_at | refund.refunded_at | refunded_at ≥ paid_at |
| Reference | payment.reference | refund.reference | Contains original reference |

---

## 4. Refund Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `payment_id` | UUID | FK to payment_attempts.id |
| `invoice_id` | UUID | FK to invoices.id |
| `refund_amount` | Numeric(19,4) | Refund amount |
| `currency` | String(3) | ISO 4217 |
| `reason` | String(255) | Refund reason |
| `reason_category` | String(50) | duplicate, overcharge, cancellation, etc. |
| `provider_refund_id` | String(255) | Provider's refund ID |
| `status` | String(20) | pending, processed, completed, failed, rejected |
| `refunded_at` | DateTime(timezone=True) | Refund timestamp |
| `approved_by` | UUID | FK to users.id |
| `approved_at` | DateTime(timezone=True) | Approval timestamp |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 5. Refund Approval Workflow

| Refund Amount | Approval Required | Approver Role |
|---------------|-------------------|---------------|
| Up to ₹5,000 | No | — |
| ₹5,001–₹50,000 | Yes | Billing Manager |
| ₹50,001–₹5,00,000 | Yes | Admin |
| Above ₹5,00,000 | Yes | Owner |

**Rule:** Approval thresholds are configurable per organization — never hardcoded.

---

## 6. Refund Status Lifecycle

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Refund requested, awaiting approval | → `processed` or `rejected` |
| `processed` | Refund sent to provider | → `completed` or `failed` |
| `completed` | Refund completed by provider | Terminal |
| `failed` | Refund failed | → `pending` (retry) or `rejected` |
| `rejected` | Refund request rejected | Terminal |

---

## 7. Refund Validation Rules

| Rule | Description |
|------|-------------|
| Amount limit | Refund amount cannot exceed original payment amount |
| Currency match | Refund currency must match original payment currency |
| Payment status | Original payment must be captured/settled |
| Time window | Refund must be within configurable time window from payment |
| Duplicate check | No duplicate refunds for same payment |
| Approval required | Refunds above threshold require approval |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_refunds` | Refund records (linked to billing refunds) |
| `reconciliation_refund_allocations` | Refund-to-invoice allocations |

### 8.2 Indexes / Constraints

- Index on `(organization_id, status)` for refund queries
- Index on `payment_id` for payment lookups
- Index on `invoice_id` for invoice lookups
- Index on `provider_refund_id` for provider lookups
- Index on `refunded_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `payment_id` → `payment_attempts.id`
- Foreign key: `invoice_id` → `invoices.id`
- Foreign key: `approved_by` → `users.id`
- Check constraint on refund_amount (> 0)
- Check constraint on refund_amount ≤ payment amount

---

## 9. API Implementation Plan

### 9.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/refunds` — Refund CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/refunds/{id}` — Refund detail
- `POST /api/v1/reconciliation/refunds/{id}/approve` — Approve refund
- `POST /api/v1/reconciliation/refunds/{id}/reject` — Reject refund
- `POST /api/v1/reconciliation/refunds/{id}/process` — Process refund
- `POST /api/v1/reconciliation/refunds/{id}/match` — Match refund to payment
- `GET /api/v1/reconciliation/refunds/by-payment/{payment_id}` — Refunds by payment
- `GET /api/v1/reconciliation/refunds/pending` — Pending refunds for approval

### 9.2 Authorization

- Create refund: `financial.adjust` capability
- Approve/reject refund: `financial.adjust` capability (plus amount-based approval)
- View refunds: `financial.read` capability
- Process refund: `payment.manage` capability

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
| P12-015 | Installments | Installment support |
| P12-016 | Credit notes | Credit notes |
| **P12-017** | Refund matching | Refunds implemented; matching to payments |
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
2. Refund amount cannot exceed original payment amount
3. Refund approval thresholds are configurable — never hardcoded
4. Refund matching is server-side only
5. Reconciliation and PayMatch records must never be conflated
6. All refund actions must be auditable with actor, timestamp, reason
7. Tenant isolation on all refund queries

---

## 9. Immediate Next Steps

1. Review refund model with stakeholders
2. Implement refund CRUD linked to billing refunds
3. Create refund-to-payment matching service
4. Add refund approval workflow
5. Implement refund validation rules
6. Create refund dashboard
7. Obtain sign-off on refund design