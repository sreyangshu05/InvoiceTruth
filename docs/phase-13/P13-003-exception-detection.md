# P13-003 — Exception Detection from Reconciliation

**Product:** InvoiceTruth  
**Phase:** 13 — Dispute & Exception Management  
**Prompt:** P13-003  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Exception Detection Assessment

InvoiceTruth foundation layer supports:

- Reconciliation matching engine (from Phase 12)
- Duplicate detection (from Phase 12)
- Confidence scoring (from Phase 12)
- Audit logging for all matching decisions

**Gap:** No exception detection system exists. Phase 13-003 must define exception detection logic from reconciliation results.

---

## 2. Exception Detection Overview

Exception detection automatically identifies reconciliation results that require human attention — mismatches, duplicates, missing documents, and other anomalies.

---

## 3. Exception Types

| Exception Type | Description | Severity | Detection Source |
|---------------|-------------|----------|------------------|
| amount_mismatch | PO amount ≠ Invoice amount | High | 3-way matching |
| missing_delivery | No delivery proof for invoice | High | 3-way matching |
| duplicate_invoice | Same invoice submitted twice | Critical | Duplicate detection |
| price_mismatch | Unit price differs between PO and invoice | Medium | 3-way matching |
| quantity_mismatch | Delivered quantity ≠ Ordered quantity | Medium | 3-way matching |
| bank_amount_mismatch | Bank amount ≠ Invoice amount | High | Bank reconciliation |
| missing_invoice | No invoice for bank credit | Medium | Bank reconciliation |
| unmatched_payment | Payment with no matching invoice | Medium | Bank reconciliation |
| overpayment | Payment exceeds invoice amount | High | Payment allocation |
| underpayment | Payment less than invoice amount | Medium | Payment allocation |
| credit_note_mismatch | Credit note doesn't match invoice | Medium | Credit note matching |
| refund_mismatch | Refund doesn't match original payment | High | Refund matching |
| installment_missed | Installment not paid on time | Medium | Installment tracking |
| duplicate_payment | Same payment processed twice | Critical | Duplicate detection |

---

## 4. Exception Detection Rules

| Rule | Condition | Severity | Auto-create Dispute |
|------|-----------|----------|---------------------|
| Exact duplicate | Same document hash | Critical | Yes |
| Amount mismatch > tolerance | \|PO - Invoice\| > tolerance | High | Yes |
| Missing delivery | Invoice without delivery proof | High | Yes |
| Price mismatch > tolerance | \|PO price - Invoice price\| > tolerance | Medium | Yes |
| Quantity mismatch > tolerance | \|PO qty - Delivered qty\| > tolerance | Medium | Yes |
| Bank amount mismatch | \|Bank - Invoice\| > tolerance | High | Yes |
| Missing invoice | Bank credit without invoice | Medium | No |
| Unmatched payment | Payment without invoice | Medium | No |
| Overpayment | Payment > Invoice amount | High | Yes |
| Underpayment | Payment < Invoice amount | Medium | Yes |

---

## 5. Exception Detection Flow

```
1. Reconciliation match completed
2. Evaluate match against exception rules
3. If exception detected:
   a. Create exception record
   b. Assign severity
   c. Check if auto-create dispute threshold met
   d. If yes, create dispute case
   e. If no, flag for manual review
4. Notify stakeholders if critical severity
5. Log exception in audit trail
```

---

## 6. Exception Severity Levels

| Level | Description | Response Time | Auto-escalate |
|-------|-------------|---------------|---------------|
| Critical | Financial loss possible, duplicate detected | 1 hour | Yes |
| High | Significant amount mismatch | 4 hours | Yes |
| Medium | Moderate mismatch, review needed | 24 hours | No |
| Low | Minor discrepancy | 72 hours | No |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `dispute_exceptions` | Exception records from reconciliation |

### 7.2 Exception Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `exception_type` | String(50) | Not nullable |
| `severity` | String(20) | Not nullable |
| `source_document_id` | UUID | Reference to source document |
| `related_match_id` | UUID | FK to reconciliation_matches.id |
| `description` | Text | Not nullable |
| `status` | String(20) | open, investigating, resolved, dismissed |
| `detected_at` | DateTime(timezone=True) | Default now |
| `detected_by` | String(50) | system, user, audit |
| `resolved_at` | DateTime(timezone=True) | — |
| `resolution` | String(500) | — |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

### 7.3 Indexes / Constraints

- Index on `(organization_id, status)` for exception queries
- Index on `exception_type` for type-based queries
- Index on `severity` for severity-based queries
- Index on `detected_at` for time-based queries
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `related_match_id` → `reconciliation_matches.id`
- Check constraints on severity, status enums

---

## 10. API Implementation Plan

### 10.1 Endpoint Groups

- `GET/POST /api/v1/disputes/exceptions` — Exception CRUD
- `GET/PUT/DELETE /api/v1/disputes/exceptions/{id}` — Exception detail
- `POST /api/v1/disputes/exceptions/{id}/investigate` — Start investigation
- `POST /api/v1/disputes/exceptions/{id}/resolve` — Resolve exception
- `POST /api/v1/disputes/exceptions/{id}/dismiss` — Dismiss exception
- `GET /api/v1/disputes/exceptions/by-severity/{severity}` — Exceptions by severity
- `GET /api/v1/disputes/exceptions/by-type/{type}` — Exceptions by type
- `GET /api/v1/disputes/exceptions/overdue` — Overdue exceptions

### 10.2 Authorization

All endpoints require authenticated session + organization context + `dispute.read` or `dispute.manage` capability.

---

## 13. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P13-001 | Blueprint | Blueprint documented |
| P13-002 | Domain model | Domain models defined |
| **P13-003** | Exception detection | Exception detection from reconciliation implemented |
| P13-004 | Dispute creation | Dispute creation implemented |
| P13-005 | Investigation workflow | Investigation workflow implemented |
| P13-006 | Resolution management | Resolution implemented |
| P13-007 | Escalation management | Escalation implemented |
| P13-008 | SLA tracking | SLA tracking implemented |
| P13-009 | Evidence management | Evidence management implemented |
| P13-010 | Communication management | Communication implemented |
| P13-011 | Approval workflow | Approval workflow implemented |
| P13-012 | Dispute reporting | Reports generated |
| P13-013 | Dispute security | Security hardened |
| P13-014 | Dispute testing | Full test suite |
| P13-015 | Dispute API | APIs documented |
| P13-016 | Dispute schema | Schema migrated |
| P13-017 | Multi-tenant | Tenant isolation verified |
| P13-018 | Performance | Performance optimized |
| P13-019 | Integration | Integration with reconciliation verified |
| P13-020 | Production readiness | Production ready |

---

## 8. Non-negotiable Constraints

1. Never use floating-point for authoritative financial calculations
2. Exception detection is server-side only
3. Reconciliation and PayMatch exception records must never be conflated
4. All exception detections must be auditable
5. Tenant isolation on all exception queries
6. Exception severity levels are configurable per organization

---

## 9. Immediate Next Steps

1. Review exception types and rules with stakeholders
2. Implement exception detection service
3. Add exception rule evaluator
4. Create exception record storage
5. Implement auto-create dispute logic
6. Create exception notification system
7. Obtain sign-off on exception detection design