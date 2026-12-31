# P12-006 — Confidence Scoring & Match Quality

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-006  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Confidence Scoring Assessment

InvoiceTruth foundation layer supports:

- Matching entity models (from P12-002)
- Three-way matching engine (from P12-003)
- Duplicate detection engine (from P12-005)
- Audit logging for all matching decisions

**Gap:** No confidence scoring system exists. Phase 12-006 must define confidence calculation and match quality assessment.

---

## 2. Confidence Scoring Overview

Confidence scoring quantifies the probability that a reconciliation match is correct. Scores range from 0 to 100 and determine whether a match is auto-approved, flagged for review, or rejected.

---

## 3. Confidence Score Components

### 3.1 Three-Way Match Components

| Component | Weight | Description | Score Range |
|-----------|--------|-------------|-------------|
| Vendor match | 25% | Vendor name matches across all documents | 0–100 |
| PO reference match | 20% | PO number referenced consistently | 0–100 |
| Quantity match | 20% | Quantities match within tolerance | 0–100 |
| Price match | 20% | Prices match within tolerance | 0–100 |
| Date match | 10% | Dates are logically consistent | 0–100 |
| Document completeness | 5% | All three documents present | 0 or 100 |

**Formula:** `confidence = Σ(weight_i × score_i)`

### 3.2 Bank Reconciliation Components

| Component | Weight | Description | Score Range |
|-----------|--------|-------------|-------------|
| Amount match | 40% | Bank amount matches invoice/payment | 0–100 |
| Date proximity | 25% | Transaction date near invoice date | 0–100 |
| Reference match | 20% | Bank reference matches invoice number | 0–100 |
| Counterparty match | 10% | Counterparty name matches vendor | 0–100 |
| Description similarity | 5% | Bank description contains relevant keywords | 0–100 |

### 3.3 Duplicate Detection Components

| Component | Weight | Description | Score Range |
|-----------|--------|-------------|-------------|
| Document hash match | 40% | SHA-256 hash identical | 0 or 100 |
| Vendor name similarity | 20% | Vendor names similar | 0–100 |
| Amount similarity | 20% | Amounts within threshold | 0–100 |
| Date proximity | 10% | Dates close together | 0–100 |
| Reference similarity | 10% | Invoice numbers similar | 0–100 |

---

## 4. Confidence Score Tiers

| Score Range | Tier | Action | Human Review |
|-------------|------|--------|--------------|
| 95–100 | High | Auto-match, auto-approve | Not required |
| 80–94 | Medium | Flag for review, suggest match | Required (quick) |
| 50–79 | Low | Manual review required | Required (detailed) |
| 0–49 | Very Low | Reject, create exception | Required (investigation) |

---

## 5. Score Calculation Examples

### 5.1 Example: Perfect Match

| Component | Raw Score | Weight | Weighted Score |
|-----------|-----------|--------|----------------|
| Vendor match | 100 | 25% | 25.0 |
| PO reference | 100 | 20% | 20.0 |
| Quantity | 100 | 20% | 20.0 |
| Price | 100 | 20% | 20.0 |
| Date | 100 | 10% | 10.0 |
| Completeness | 100 | 5% | 5.0 |
| **Total** | | | **100.0** |

**Result:** High confidence — auto-match

### 5.2 Example: Partial Match

| Component | Raw Score | Weight | Weighted Score |
|-----------|-----------|--------|----------------|
| Vendor match | 100 | 25% | 25.0 |
| PO reference | 100 | 20% | 20.0 |
| Quantity | 80 | 20% | 16.0 |
| Price | 90 | 20% | 18.0 |
| Date | 100 | 10% | 10.0 |
| Completeness | 100 | 5% | 5.0 |
| **Total** | | | **94.0** |

**Result:** Medium confidence — flag for review

### 5.3 Example: Low Confidence Match

| Component | Raw Score | Weight | Weighted Score |
|-----------|-----------|--------|----------------|
| Vendor match | 70 | 25% | 17.5 |
| PO reference | 50 | 20% | 10.0 |
| Quantity | 60 | 20% | 12.0 |
| Price | 70 | 20% | 14.0 |
| Date | 50 | 10% | 5.0 |
| Completeness | 0 | 5% | 0.0 |
| **Total** | | | **58.5** |

**Result:** Low confidence — manual review required

---

## 6. Score Threshold Configuration

| Threshold | Default Value | Configurable Per Org |
|-----------|---------------|---------------------|
| Auto-approve minimum | 95 | Yes |
| Review minimum | 80 | Yes |
| Reject maximum | 50 | Yes |
| Duplicate flag minimum | 85 | Yes |

**Rule:** All thresholds are configurable — never hardcoded.

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `reconciliation_confidence_scores` | Stored confidence scores |
| `confidence_score_components` | Component-level score breakdown |

### 7.2 Confidence Score Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `match_id` | UUID | FK to reconciliation_matches.id |
| `overall_score` | Numeric(5,2) | 0–100 |
| `vendor_score` | Numeric(5,2) | Vendor match score |
| `po_score` | Numeric(5,2) | PO reference score |
| `quantity_score` | Numeric(5,2) | Quantity match score |
| `price_score` | Numeric(5,2) | Price match score |
| `date_score` | Numeric(5,2) | Date match score |
| `completeness_score` | Numeric(5,2) | Document completeness score |
| `tier` | String(20) | high, medium, low, very_low |
| `calculated_at` | DateTime(timezone=True) | Calculation timestamp |
| `meta_data` | JSONB | Extensible metadata |

### 7.3 Indexes / Constraints

- Index on `(organization_id, overall_score)` for score queries
- Index on `tier` for tier-based queries
- Index on `match_id` for match lookups
- Foreign key: `organization_id` → `organizations.id`
- Foreign key: `match_id` → `reconciliation_matches.id`
- Check constraint on all scores (0–100)

---

## 8. API Implementation Plan

### 8.1 Endpoint Groups

- `GET /api/v1/reconciliation/matches/{id}/confidence` — Get confidence score
- `GET /api/v1/reconciliation/confidence/config` — Get threshold configuration
- `PUT /api/v1/reconciliation/confidence/config` — Update threshold configuration
- `POST /api/v1/reconciliation/matches/{id}/recalculate` — Recalculate score

### 8.2 Authorization

All endpoints require authenticated session + organization context + `reconciliation.read` or `reconciliation.manage` capability.

---

## 9. Production-Readiness Roadmap

| Phase | Focus | Exit Criteria |
|-------|-------|---------------|
| P12-001 | Reconciliation blueprint | Blueprint documented |
| P12-002 | Domain model | Domain models defined |
| P12-003 | 3-way matching | Matching logic implemented |
| P12-004 | Bank reconciliation | Bank matching implemented |
| P12-005 | Duplicate detection | Duplicate detection working |
| **P12-006** | Confidence scoring | Confidence scores calculated; tiers defined |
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
3. All score thresholds are configurable — never hardcoded
4. Confidence scoring is server-side only
5. Reconciliation and PayMatch records must never be conflated
6. All score calculations must be auditable
7. Tenant isolation on all confidence score queries

---

## 9. Immediate Next Steps

1. Review confidence scoring weights and thresholds with stakeholders
2. Implement confidence scoring service
3. Create score component breakdown storage
4. Add threshold configuration API
5. Implement score recalculation on data changes
6. Create confidence-based routing (auto/review/reject)
7. Obtain sign-off on confidence scoring design