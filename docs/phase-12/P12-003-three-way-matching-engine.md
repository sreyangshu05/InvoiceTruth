# P12-003 — Three-Way Matching Engine

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-003  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Matching Engine Assessment

InvoiceTruth foundation layer supports:

- Organization model (tenant entity)
- Auth/authorization for reconciliation capabilities
- Background job infrastructure for matching workers
- Database foundation for tenant-scoped matching tables

**Gap:** No 3-way matching engine exists. Phase 12-003 must define the matching logic.

---

## 2. Three-Way Matching Overview

Three-way matching verifies that three documents agree before payment is released:

| Document | What It Confirms |
|----------|-----------------|
| Purchase Order (PO) | What was ordered, quantity, price, terms |
| Delivery Challan | What was actually delivered, quantity, condition |
| Supplier Invoice | What the supplier is billing for, quantity, price |

**Match Rule:** Payment is released only when PO, Delivery, and Invoice agree within tolerance thresholds.

---

## 3. Matching Logic

### 3.1 Match Dimensions

| Dimension | PO Field | Delivery Field | Invoice Field | Tolerance |
|-----------|----------|----------------|---------------|-----------|
| Vendor | vendor_name | vendor_name | vendor_name | Exact match |
| PO Number | po_number | po_reference | po_reference | Exact match |
| Quantity | line_quantity | delivered_quantity | billed_quantity | ±0% or configurable |
| Unit Price | unit_price | N/A | unit_price | ±2% or configurable |
| Total Amount | total_amount | N/A | total_amount | ±2% or configurable |
| Delivery Date | expected_delivery | delivery_date | N/A | Within tolerance days |
| Invoice Date | N/A | N/A | invoice_date | After delivery date |

### 3.2 Match Outcomes

| Outcome | Description | Action |
|---------|-------------|--------|
| Full Match | All dimensions match within tolerance | Auto-approve payment |
| Partial Match | Some dimensions match, others within tolerance | Flag for review |
| No Match | Critical dimensions don't match | Reject, require investigation |
| Duplicate | Same invoice matched before | Flag as potential duplicate |

---

## 4. Match Confidence Scoring

| Score Range | Confidence Level | Auto-Action |
|-------------|-----------------|-------------|
| 95–100% | High confidence | Auto-match, no review |
| 80–94% | Medium confidence | Flag for review, suggest match |
| 50–79% | Low confidence | Manual review required |
| 0–49% | Very low confidence | Reject, create exception |

### 4.1 Confidence Score Calculation

| Factor | Weight | Description |
|--------|--------|-------------|
| Vendor match | 25% | Exact vendor name match |
| PO number match | 20% | PO referenced in all documents |
| Quantity match | 20% | Quantities within tolerance |
| Price match | 20% | Prices within tolerance |
| Date match | 10% | Dates within tolerance |
| Document completeness | 5% | All 3 documents present |

---

## 5. Tolerance Configuration

| Tolerance Type | Default Value | Configurable |
|----------------|---------------|--------------|
| Quantity tolerance | 0% | Yes |
| Price tolerance | 2% | Yes |
| Amount tolerance | 2% | Yes |
| Date tolerance | 3 days | Yes |
| Duplicate detection window | 90 days | Yes |

**Rule:** All tolerances are configurable per organization — never hardcoded.

---

## 6. Matching States

| State | Description | Transition |
|-------|-------------|------------|
| `pending` | Match queued for processing | → `matched` or `exception` |
| `matched` | All documents matched | Terminal (payment eligible) |
| `partial` | Partial match within tolerance | → `matched` or `exception` (review) |
| `exception` | Match failed, requires investigation | → `matched` (after resolution) or `rejected` |
| `rejected` | Match rejected permanently | Terminal |
| `duplicate` | Duplicate document detected | Terminal |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_matches` | Core match records |
| `reconciliation_match_lines` | Line-item level matches |
| `reconciliation_match_rules` | Matching rules per organization |

### 7.2 Match Record Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `po_id` | UUID | FK to purchase_orders.id |
| `invoice_id` | UUID | FK to supplier_invoices.id |
| `delivery_id` | UUID | FK to delivery_challans.id |
| `bank_transaction_id` | UUID | FK to bank_transactions.id |
| `confidence_score` | Numeric(5,2) | 0–100 |
| `match_status` | String(20) | pending, matched, partial, exception, rejected, duplicate |
| `tolerance_used` | JSONB | Tolerance values applied |
| `match_reason` | String(500) | Reason for match decision |
| `matched_at` | DateTime(timezone=True) | Match timestamp |
| `matched_by` | UUID | FK to users.id (who confirmed) |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 7.3 Indexes / Constraints

- Index on `(organization_id, match_status)` for status queries
- Index on `confidence_score` for score-based queries
- Index on `po_id`, `invoice_id`, `delivery_id` for lookups
- Foreign keys with RESTRICT/CASCADE
- Check constraint on confidence_score (0–100)
- Unique constraint on `(organization_id, po_id, invoice_id)` to prevent duplicate matches

---

## 8. API Implementation Plan

### 8.1 Endpoint Groups

- `POST /api/v1/reconciliation/matches/run` — Run matching engine
- `GET /api/v1/reconciliation/matches` — List matches
- `GET /api/v1/reconciliation/matches/{id}` — Match detail
- `POST /api/v1/reconciliation/matches/{id}/confirm` — Confirm match
- `POST /api/v1/reconciliation/matches/{id}/reject` — Reject match
- `POST /api/v1/reconciliation/matches/{id}/override` — Override match
- `GET /api/v1/reconciliation/matches/by-po/{po_id}` — Matches by PO
- `GET /api/v1/reconciliation/matches/by-invoice/{invoice_id}` — Matches by invoice

### 8.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| **P12-003** | 3-way matching engine | Matching logic implemented; confidence scoring |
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
2. All confidence scores use `Numeric(5,2)` (0–100)
3. All monetary amounts use `Numeric(19,4)`
4. Matching is server-side only — frontend cannot override server decisions
5. Reconciliation and PayMatch records must never be conflated
6. All match decisions must be auditable with actor, timestamp, reason
7. Tenant isolation on all matching queries

---

## 9. Immediate Next Steps

1. Review matching logic and tolerance configuration
2. Implement matching engine service
3. Add confidence scoring algorithm
4. Create match state machine
5. Implement match confirmation/rejection workflow
6. Add matching audit logging
7. Obtain sign-off on matching engine design