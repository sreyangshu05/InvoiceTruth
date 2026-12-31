# P12-016 — Credit Note Matching

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-016  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Credit Note Assessment

InvoiceTruth foundation layer supports:

- Invoice model with credit note support (from Phase 01 billing)
- Credit note applications model
- Reconciliation matching engine (from P12-003)
- Payment allocation model (from P12-014)

**Gap:** No credit note matching exists. Phase 12-016 must define how credit notes are matched to invoices and payments.

---

## 2. Credit Note Overview

A credit note is a document issued by a supplier to reduce the amount owed on an invoice, typically due to returns, overcharging, or damaged goods.

---

## 3. Credit Note Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `credit_note_number` | String(100) | Unique per organization |
| `original_invoice_id` | UUID | FK to invoices.id |
| `vendor_id` | UUID | FK to vendors table |
| `credit_date` | DateTime(timezone=True) | Credit note date |
| `credit_amount` | Numeric(19,4) | Credit amount |
| `currency` | String(3) | ISO 4217 |
| `reason` | String(255) | Reason for credit |
| `reason_category` | String(50) | return, overcharge, damaged, discount, other |
| `status` | String(20) | draft, issued, applied, expired, void |
| `applied_amount` | Numeric(19,4) | Amount applied to invoices |
| `remaining_amount` | Numeric(19,4) | Remaining credit balance |
| `expiry_date` | DateTime(timezone=True) | Credit expiry date |
| `meta_data` | JSONB | Extensible metadata |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |

---

## 4. Credit Note to Invoice Matching

| Scenario | Match Logic |
|----------|-------------|
| Full credit | Credit amount ≥ invoice outstanding → Invoice marked paid, excess as credit |
| Partial credit | Credit amount < invoice outstanding → Invoice status = partial, credit applied |
| Multiple credits | Multiple credits applied to one invoice cumulatively |
| Credit to future invoice | Credit applied to future invoice from same vendor |

---

## 5. Credit Note Application Model

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `credit_note_id` | UUID | FK to credit_notes.id |
| `invoice_id` | UUID | FK to invoices.id |
| `applied_amount` | Numeric(19,4) | Amount applied |
| `applied_at` | DateTime(timezone=True) | Default now |
| `application_type` | String(50) | full, partial, advance |
| `meta_data` | JSONB | Extensible metadata |

---

## 6. Credit Note Status Lifecycle

| State | Condition | Transition |
|-------|-----------|------------|
| `draft` | Credit note created, not issued | → `issued` |
| `issued` | Credit note sent to customer | → `applied`, `expired`, `void` |
| `applied` | Credit fully or partially applied | → `void` (if reversed) |
| `expired` | Past expiry date, not fully applied | Terminal |
| `void` | Credit note cancelled | Terminal |

---

## 7. Credit Note Matching Rules

| Rule | Description |
|------|-------------|
| Vendor match | Credit note vendor must match invoice vendor |
| Amount limit | Applied amount cannot exceed credit remaining |
| Invoice limit | Applied amount cannot exceed invoice outstanding |
| Currency match | Credit note currency must match invoice currency |
| Date validity | Credit note must not be expired |
| Reference match | Credit note should reference original invoice |

---

## 8. Database Implementation Plan

### 8.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_credit_notes` | Credit note records |
| `reconciliation_credit_applications` | Credit-to-invoice applications |

### 8.2 Indexes / Constraints

- Index on `(organization_id, status)` for credit note queries
- Index on `vendor_id` for vendor lookups
- Index on `original_invoice_id` for invoice lookups
- Index on `expiry_date` for expiry queries
- Index on `credit_note_id` for application lookups
- Index on `invoice_id` for invoice lookups
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `vendor_id` → `vendors.id`
- Foreign key: `original_invoice_id` → `invoices.id`
- Foreign key: `credit_note_id` → `reconciliation_credit_notes.id`
- Foreign key: `invoice_id` → `invoices.id`
- Check constraint on credit_amount (>= 0)
- Check constraint on applied_amount (>= 0)
- Check constraint on remaining_amount (>= 0)

---

## 9. API Implementation Plan

### 9.1 Endpoint Groups

- `GET/POST /api/v1/reconciliation/credit-notes` — Credit note CRUD
- `GET/PUT/DELETE /api/v1/reconciliation/credit-notes/{id}` — Credit note detail
- `POST /api/v1/reconciliation/credit-notes/{id}/issue` — Issue credit note
- `POST /api/v1/reconciliation/credit-notes/{id}/apply` — Apply credit to invoice
- `POST /api/v1/reconciliation/credit-notes/{id}/void` — Void credit note
- `GET /api/v1/reconciliation/credit-notes/{id}/applications` — List applications
- `POST /api/v1/reconciliation/credit-applications/{id}/adjust` — Adjust application
- `GET /api/v1/reconciliation/credit-notes/by-vendor/{vendor_id}` — Credit notes by vendor
- `GET /api/v1/reconciliation/credit-notes/expiring` — Expiring credits

### 9.2 Authorization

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
| P12-015 | Installments | Installment support |
| **P12-016** | Credit note matching | Credit notes implemented; matching to invoices |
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
2. Credit note applied amounts cannot exceed credit remaining
3. Credit note applied amounts cannot exceed invoice outstanding
4. Credit note matching is server-side only
5. Reconciliation and PayMatch records must never be conflated
6. All credit note applications must be auditable
7. Tenant isolation on all credit note queries
8. Credit notes must have expiry dates for compliance

---

## 9. Immediate Next Steps

1. Review credit note model with stakeholders
2. Implement credit note CRUD
3. Create credit note application tracking
4. Add credit note matching logic
5. Implement credit expiry monitoring
6. Create credit note dashboard
7. Obtain sign-off on credit note design