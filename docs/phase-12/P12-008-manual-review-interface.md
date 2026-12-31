# P12-008 — Manual Review Interface

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-008  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal UX Architect  
**Date:** December 2026

---

## 1. Current Manual Review Assessment

InvoiceTruth foundation layer supports:

- Reconciliation matching engine (from P12-003)
- Confidence scoring system (from P12-006)
- Auto-matching rules engine (from P12-007)
- Role-based access control (from Phase 01)
- Design system components (from Phase 02)

**Gap:** No manual review interface exists. Phase 12-008 must define the UI for reviewing and acting on reconciliation matches.

---

## 2. Manual Review Overview

The manual review interface allows users to review, confirm, reject, or override reconciliation matches that were not auto-matched by the system.

---

## 3. Review Queue Layout

| Section | Position | Size | Description |
|---------|----------|------|-------------|
| Filter bar | Top | Full width | Filter by status, confidence, vendor, date |
| Match list | Left | 60% width | List of matches requiring review |
| Match detail | Right | 40% width | Side-by-side document comparison |
| Action bar | Bottom right | Full width | Approve, reject, override actions |

---

## 4. Match List Columns

| Column | Format | Example | Sortable |
|--------|--------|---------|-----------|
| Match ID | Text | MATCH-2026-001 | ✅ |
| Confidence | Badge (color-coded) | 87% | ✅ |
| Vendor | Text | Acme Corp | ✅ |
| PO Number | Text | PO-2026-045 | ✅ |
| Invoice Number | Text | INV-2026-001 | ✅ |
| Amount | Currency | $1,250.00 | ✅ |
| Status | Badge | pending / partial / exception | ✅ |
| Suggested Action | Badge | Approve / Review / Reject | ❌ |
| Date | DateTime | Dec 15, 2026, 2:30 PM | ✅ |

---

## 5. Match Detail View

### 5.1 Side-by-Side Comparison

| Field | Purchase Order | Delivery Challan | Supplier Invoice | Match Status |
|-------|---------------|------------------|------------------|--------------|
| Document # | PO-2026-045 | DEL-2026-012 | INV-2026-001 | — |
| Vendor | Acme Corp | Acme Corp | Acme Corp | ✅ Match |
| Date | Dec 1, 2026 | Dec 12, 2026 | Dec 10, 2026 | ✅ Match |
| Quantity | 100 units | 100 units | 100 units | ✅ Match |
| Unit Price | $12.50 | N/A | $12.75 | ⚠️ 2% diff |
| Total | $1,250.00 | N/A | $1,275.00 | ⚠️ 2% diff |
| Status | Match within tolerance | | | Partial match |

**Highlighting:** Matching values in green, mismatches in red, tolerances in yellow.

### 5.2 Confidence Breakdown

| Component | Score | Weight | Weighted |
|-----------|-------|--------|----------|
| Vendor match | 100 | 25% | 25.0 |
| PO reference | 100 | 20% | 20.0 |
| Quantity | 100 | 20% | 20.0 |
| Price | 90 | 20% | 18.0 |
| Date | 100 | 10% | 10.0 |
| Completeness | 100 | 5% | 5.0 |
| **Total** | | | **98.0** |

---

## 6. Review Actions

| Action | Icon | Color | Description | Capability |
|--------|------|-------|-------------|------------|
| Approve | Check-2 | Green | Confirm the match | reconciliation.manage |
| Reject | X | Red | Reject the match | reconciliation.manage |
| Override | Edit-2 | Yellow | Manually adjust match | reconciliation.adjust |
| Flag for review | Alert-circle | Blue | Flag for second review | reconciliation.manage |
| Skip | Skip | Gray | Skip to next match | reconciliation.read |
| View details | Eye | Blue | View full document details | reconciliation.read |

---

## 7. Override Workflow

| Step | Screen | Action |
|------|--------|--------|
| 1 | Match detail | Click "Override" button |
| 2 | Override modal | Select fields to adjust |
| 3 | Adjust values | Edit quantity, price, amount |
| 4 | Provide reason | Select override reason |
| 5 | Confirm | Submit override |
| 6 | Confirmation | Show success message |

---

## 8. Review Queue Filters

| Filter | Type | Options |
|--------|------|---------|
| Confidence range | Slider | 0–100% |
| Match status | Multi-select | pending, partial, exception, duplicate |
| Vendor | Search | Vendor name |
| Date range | Date picker | Custom range |
| Amount range | Number range | Min, max |
| Suggested action | Multi-select | Approve, Reject, Override |
| Document type | Multi-select | Invoice, Payment, Bank transaction |

---

## 9. Bulk Actions

| Action | Description | Selection Required |
|--------|-------------|-------------------|
| Bulk approve | Approve all selected matches | 1+ matches |
| Bulk reject | Reject all selected matches | 1+ matches |
| Bulk flag | Flag all selected for review | 1+ matches |
| Bulk override | Apply same override to all | 1+ matches |

---

## 10. Database Implementation Plan

### 10.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_review_sessions` | Review session tracking |
| `reconciliation_review_actions` | Individual review actions |

### 10.2 Review Session Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `reviewer_id` | UUID | FK to users.id |
| `started_at` | DateTime(timezone=True) | Default now |
| `completed_at` | DateTime(timezone=True) | Completion timestamp |
| `matches_reviewed` | Integer | Count of matches reviewed |
| `matches_approved` | Integer | Count approved |
| `matches_rejected` | Integer | Count rejected |
| `matches_overridden` | Integer | Count overridden |
| `meta_data` | JSONB | Extensible metadata |

### 10.3 Indexes / Constraints

- Index on `(organization_id, started_at)` for session queries
- Index on `reviewer_id` for reviewer queries
- Foreign keys with RESTRICT/CASCADE

---

## 11. API Implementation Plan

### 11.1 Endpoint Groups

- `GET /api/v1/reconciliation/review/queue` — Get review queue
- `GET /api/v1/reconciliation/review/match/{id}` — Get match for review
- `POST /api/v1/reconciliation/review/match/{id}/approve` — Approve match
- `POST /api/v1/reconciliation/review/match/{id}/reject` — Reject match
- `POST /api/v1/reconciliation/review/match/{id}/override` — Override match
- `POST /api/v1/reconciliation/review/match/{id}/flag` — Flag for review
- `POST /api/v1/reconciliation/review/session/start` — Start review session
- `POST /api/v1/reconciliation/review/session/end` — End review session
- `POST /api/v1/reconciliation/review/bulk-action` — Bulk review action

### 11.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.manage` capability.

---

## 12. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| P12-006 | Confidence scoring | Confidence scores calculated |
| P12-007 | Auto-matching rules | Rules engine implemented |
| **P12-008** | Manual review interface | Review UI implemented; actions working |
| P12-009 | Match override | Override functionality |
| P12-010 | State machine | State machine tested |
| P12-011 | Audit trail | Audit logging |
| P12-012 | Multi-entity | Cross-org support |
| P12-013 | Cross-currency | Multi-currency support |
| P12-014 | Partial payments | Partial payments |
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

1. Never use floating-point for authoritative financial calculations
2. All override actions must be auditable with actor, timestamp, reason
3. Manual review is server-side enforced — frontend cannot bypass server validation
4. Reconciliation and PayMatch records must never be conflated
5. Tenant isolation on all review queries
6. All review actions require appropriate RBAC capabilities

---

## 9. Immediate Next Steps

1. Review manual review UI design with stakeholders
2. Implement review queue component
3. Create side-by-side document comparison view
4. Add review action buttons (approve, reject, override)
5. Implement bulk actions
6. Add review session tracking
7. Obtain design sign-off on manual review interface