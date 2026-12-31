# P12-005 — Duplicate Detection Engine

**Product:** InvoiceTruth  
**Phase:** 12 — Reconciliation Engine Core  
**Prompt:** P12-005  
**Status:** Discovery & Blueprint (no implementation yet)  
**Author:** Principal SaaS Architect  
**Date:** December 2026

---

## 1. Current Duplicate Detection Assessment

InvoiceTruth foundation layer supports:

- Document storage and tracking (DocumentHub)
- Invoice and payment models
- Audit logging for all changes
- Tenant isolation on all data

**Gap:** No duplicate detection engine exists. Phase 12-005 must define duplicate identification logic across all document types.

---

## 2. Duplicate Detection Overview

Duplicate detection identifies when the same financial document or transaction appears multiple times across different channels, preventing double payment and ensuring financial accuracy.

---

## 3. Duplicate Types

| Type | Description | Detection Method |
|------|-------------|------------------|
| Exact duplicate | Same document submitted twice | Exact hash match |
| Near duplicate | Same invoice, slightly different data | Fuzzy matching on key fields |
| Cross-channel duplicate | Same bill received via email + WhatsApp + portal | Multi-channel correlation |
| Amount duplicate | Different invoices, same amount | Amount + vendor + date correlation |
| Vendor duplicate | Same vendor registered twice | Vendor name + tax ID correlation |

---

## 4. Detection Algorithms

### 4.1 Exact Match (Hash-Based)

| Field | Method | Weight |
|-------|--------|--------|
| Document content hash | SHA-256 of file content | 100% |
| Invoice number | Exact string match | 100% |
| Bank transaction ID | Exact string match | 100% |

### 4.2 Fuzzy Match (Similarity-Based)

| Field | Method | Weight | Threshold |
|-------|--------|--------|-----------|
| Vendor name | Levenshtein distance | 30% | ≥ 90% |
| Invoice amount | Numeric comparison | 25% | ±1% |
| Invoice date | Date comparison | 20% | ±3 days |
| PO number | String similarity | 15% | ≥ 85% |
| Reference number | String similarity | 10% | ≥ 90% |

**Combined Score:** Weighted average of all field scores. Threshold for duplicate flag: ≥ 85%.

### 4.3 Cross-Channel Detection

| Channel Pair | Detection Logic |
|--------------|-----------------|
| Email PDF + Portal upload | Same invoice number + vendor + amount |
| WhatsApp photo + Email PDF | OCR text match + amount match |
| Bank statement + Invoice | Amount + date + reference match |
| Portal upload + API submission | Same document hash |

---

## 5. Duplicate States

| State | Description | Action |
|-------|-------------|--------|
| `potential` | Possible duplicate detected | Flag for review |
| `confirmed` | Duplicate verified | Block payment, notify user |
| `false_positive` | Flagged but not actually duplicate | Clear flag, allow processing |
| `merged` | Duplicates merged into single record | Keep one, mark others as merged |
| `ignored` | User chose to ignore | Allow processing with note |

---

## 6. Duplicate Prevention

| Prevention Method | Description |
|-------------------|-------------|
| Pre-upload check | Check for duplicates before document acceptance |
| Pre-payment check | Check for duplicate payments before release |
| Invoice number uniqueness | Enforce unique invoice numbers per vendor |
| Bank transaction ID uniqueness | Enforce unique bank transaction IDs |
| Document hash storage | Store SHA-256 of all documents for comparison |

---

## 7. Database Implementation Plan

### 7.1 New Tables Needed

| Table | Purpose |
|-------|---------|
| `duplicate_records` | Duplicate detection records |
| `duplicate_rule_configs` | Duplicate detection rules per org |
| `document_hashes` | Stored document hashes for comparison |

### 7.2 Duplicate Record Schema

| Field | Type | Constraints |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | FK to organizations.id |
| `primary_document_id` | UUID | Reference to primary document |
| `duplicate_document_id` | UUID | Reference to duplicate document |
| `document_type` | String(50) | invoice, payment, bank_transaction, etc. |
| `duplicate_type` | String(50) | exact, near, cross_channel, amount, vendor |
| `confidence_score` | Numeric(5,2) | 0–100 |
| `match_reason` | String(500) | Reason for duplicate flag |
| `status` | String(20) | potential, confirmed, false_positive, merged, ignored |
| `detected_at` | DateTime(timezone=True) | Detection timestamp |
| `reviewed_by` | UUID | FK to users.id |
| `reviewed_at` | DateTime(timezone=True) | Review timestamp |
| `created_at` | DateTime(timezone=True) | Default now |
| `updated_at` | DateTime(timezone=True) | Default now, onupdate now |
| `meta_data` | JSONB | Extensible metadata |

### 7.3 Indexes / Constraints

- Index on `(organization_id, status)` for review queues
- Index on `confidence_score` for score-based queries
- Index on `document_type` for type-based queries
- Index on `detected_at` for time-based queries
- Foreign keys with RESTRICT/CASCADE
- Check constraint on confidence_score (0–100)
- Unique constraint on `(primary_document_id, duplicate_document_id)`

---

## 8. API Implementation Plan

### 8.1 Endpoint Groups

- `GET /api/v1/reconciliation/duplicates` — List potential duplicates
- `GET /api/v1/reconciliation/duplicates/{id}` — Duplicate detail
- `POST /api/v1/reconciliation/duplicates/{id}/confirm` — Confirm duplicate
- `POST /api/v1/reconciliation/duplicates/{id}/dismiss` — Mark as false positive
- `POST /api/v1/reconciliation/duplicates/{id}/merge` — Merge duplicates
- `POST /api/v1/reconciliation/duplicates/check` — Pre-upload duplicate check
- `GET /api/v1/reconciliation/duplicates/rules` — List duplicate rules
- `POST /api/v1/reconciliation/duplicates/rules` — Create duplicate rule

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
| **P12-005** | Duplicate detection | Duplicate detection engine implemented |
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
3. Duplicate detection is server-side only
4. Reconciliation and PayMatch records must never be conflated
5. All duplicate decisions must be auditable with actor, timestamp, reason
6. Tenant isolation on all duplicate detection queries
7. Duplicate prevention must not block legitimate documents

---

## 9. Immediate Next Steps

1. Review duplicate detection algorithms with stakeholders
2. Implement document hash storage and comparison
3. Create duplicate detection service
4. Add duplicate rules configuration
5. Implement pre-upload and pre-payment duplicate checks
6. Create duplicate review workflow
7. Obtain sign-off on duplicate detection design