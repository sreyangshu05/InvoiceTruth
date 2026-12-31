# TruthOCR Processing Lifecycle

**Version:** 1.0  
**Date:** 2026-12-04  
**Status:** Partial; lifecycle and worker scaffolding exist, but providers and live infrastructure remain unverified.

---

## 1. Overview

This document describes the complete document processing lifecycle in TruthOCR, from document upload through OCR, classification, extraction, validation, and human review.

---

## 2. Document Processing States

### 2.1 OCR Job Lifecycle

```
┌─────────┐     ┌─────────────┐     ┌────────────┐     ┌───────────┐
│ QUEUED  │────▶│  PREPARING  │────▶│ OCR_RUNNING │────▶│ TEXT_READY │
└─────────┘     └─────────────┘     └────────────┘     └───────────┘
                                                                    │
                                                                    ▼
┌────────────┐     ┌───────────────┐     ┌────────────┐     ┌──────────────┐
│  REVIEW_   │◀───│  VALIDATING   │◀───│  EXTRACTING  │◀───│  CLASSIFYING │
│  REQUIRED  │    │               │    │              │    │              │
└────────────┘     └───────────────┘     └────────────┘     └──────────────┘
      │                                                                 │
      ▼                                                                 ▼
┌─────────────┐     ┌───────────────┐     ┌────────────┐     ┌──────────────┐
│   CANCELLED │     │   COMPLETED   │     │   FAILED   │     │  REVIEW_REQ  │
└─────────────┘     └───────────────┘     └────────────┘     └──────────────┘
```

### 2.2 State Definitions

| State | Description | Next Valid States |
|-------|-------------|-------------------|
| `QUEUED` | Job created, waiting for worker | `PREPARING`, `CANCELLED` |
| `PREPARING` | Eligibility checks, document retrieval | `OCR_RUNNING`, `FAILED`, `CANCELLED` |
| `OCR_RUNNING` | OCR provider executing | `TEXT_READY`, `FAILED`, `CANCELLED` |
| `TEXT_READY` | OCR complete, text extracted | `CLASSIFYING`, `FAILED`, `CANCELLED` |
| `CLASSIFYING` | Document type classification | `EXTRACTING`, `FAILED`, `CANCELLED` |
| `EXTRACTING` | Structured field extraction | `VALIDATING`, `FAILED`, `CANCELLED` |
| `VALIDATING` | Deterministic validation rules | `REVIEW_REQUIRED`, `COMPLETED`, `FAILED`, `CANCELLED` |
| `REVIEW_REQUIRED` | Human review needed | `COMPLETED`, `FAILED`, `CANCELLED` |
| `COMPLETED` | All stages successful | *(terminal)* |
| `FAILED` | Unrecoverable error | `PREPARING` (retry) |
| `CANCELLED` | User/system cancelled | *(terminal)* |

### 2.3 Terminal States
- **COMPLETED**: All stages successful, extraction valid
- **FAILED**: Unrecoverable error (retries exhausted)
- **CANCELLED**: User or system cancelled

---

## 2.4 OCR Attempt Lifecycle

```
PENDING ──▶ RUNNING ──▶ COMPLETED
                │
                ▼
             FAILED ──▶ (retry) ──▶ PENDING
                │
                ▼
            CANCELLED
```

| State | Description |
|-------|-------------|
| `PENDING` | Attempt queued, waiting for worker |
| `RUNNING` | Provider API call in progress |
| `COMPLETED` | Provider returned successfully |
| `FAILED` | Provider error (may retry) |
| `CANCELLED` | Job cancelled during attempt |

---

## 3. Stage Details

### 3.1 Stage 1: Preparing

**Input:** OCRJob (QUEUED)  
**Output:** OCRJob (PREPARING → OCR_RUNNING)

**Operations:**
1. Document eligibility verification
2. Document retrieval from storage
2. Checksum verification
3. Security scan status check
4. Job transition: QUEUED → PREPARING → OCR_RUNNING

**Failure Modes:**
- Document not found / deleted → FAILED
- Security scan failed/quarantined → FAILED
- Document deleted/archived → FAILED
- Storage unavailable → FAILED (retryable)

---

### 3.2 Stage 2: OCR Running

**Input:** OCRJob (OCR_RUNNING) + Document bytes  
**Output:** ExtractedText records + OCRJob (TEXT_READY)

**Operations:**
1. Document preprocessing (PDF analysis, image preprocessing)
2. Hybrid extraction strategy selection
3. Page-by-page processing:
   - Embedded text extraction (if available)
   - OCR provider invocation (if needed)
4. Page-level text storage with provenance
4. Provider metadata recording

**Outputs:**
- `ExtractedText` records per page
- `ProviderMetadata` (latency, cost, pages)
- Job status: `OCR_RUNNING` → `TEXT_READY`

**Failure Modes:**
- Provider timeout → retry (max 3)
- Provider rate limit → backoff + retry
- Provider error → FAILED (retry up to max_attempts)
- All retries exhausted → FAILED

---

### 3.3 Stage 3: Classification

**Input:** ExtractedText records  
**Output:** DocumentClassification + OCRJob (EXTRACTING)

**Operations:**
1. Concatenate page texts
2. Provider classification call
3. Store prediction + confidence + signals
4. Initial review status: `unreviewed`

**Output:** `DocumentClassification` record

---

### 3.4 Stage 4: Extraction

**Input:** Classification + ExtractedText  
**Output:** StructuredExtraction + FieldExtractions + OCRJob (VALIDATING)

**Operations:**
1. Schema selection based on classification
2. Provider extraction call with schema
3. Field-level provenance recording
3. Schema validation (JSON Schema)
4. Status: `pending_validation`

---

### 3.5 Stage 5: Validation

**Input:** StructuredExtraction + FieldExtractions  
**Output:** ValidationFindings + Job status (COMPLETED/REVIEW_REQUIRED)

**Operations:**
1. Schema-specific validation rules (11 rules for invoices)
2. Generic validations (required fields, empty values)
3. Validation summary computation
4. Status determination:
   - No errors/warnings → `COMPLETED`
   - Warnings only → `REVIEW_REQUIRED`
   - Errors/critical → `REVIEW_REQUIRED`

---

## 3.6 Document Lifecycle (DocumentHub)

### 3.6.1 Document Lifecycle States

```
PENDING_UPLOAD ──▶ UPLOADING ──▶ UPLOADED ──▶ SECURITY_SCAN
                                                    │
                                                    ▼
                                              ┌─────────────┐
                                              │   CLEAN     │──▶ UPLOADED
                                              │  QUARANTINED│     (retry)
                                              │  REJECTED   │
                                              └─────────────┘
                                                    │
                                                    ▼
                                               UPLOADED ──▶ PROCESSING ──▶ COMPLETED
                                                                     │
                                                                     ▼
                                                              ┌────────────────┐
                                                              │ REVIEW_REQUIRED│
                                                              │   ARCHIVED     │
                                                              │   DELETED      │
                                                              └────────────────┘
```

### 3.6.2 Document Processing Status

| Status | Meaning |
|--------|---------|
| `PENDING_UPLOAD` | Upload initiated |
| `UPLOADING` | File transfer in progress |
| `UPLOADED` | Stored, awaiting scan |
| `SECURITY_SCAN` | Virus/malware scan |
| `QUARANTINED` | Failed security scan |
| `REJECTED` | Failed security scan permanently |
| `PROCESSING` | TruthOCR processing |
| `COMPLETED` | All stages successful |
| `REVIEW_REQUIRED` | Human review needed |
| `ARCHIVED` | Archived (read-only) |
| `DELETED` | Soft deleted |

---

## 3. State Transitions Summary

### 3.1 Valid Job Transitions

| From | Valid Targets |
|------|---------------|
| QUEUED | PREPARING, CANCELLED |
| PREPARING | OCR_RUNNING, FAILED, CANCELLED |
| OCR_RUNNING | TEXT_READY, FAILED, CANCELLED |
| TEXT_READY | CLASSIFYING, FAILED, CANCELLED |
| CLASSIFYING | EXTRACTING, FAILED, CANCELLED |
| EXTRACTING | VALIDATING, FAILED, CANCELLED |
| VALIDATING | REVIEW_REQUIRED, COMPLETED, FAILED, CANCELLED |
| REVIEW_REQUIRED | COMPLETED, FAILED, CANCELLED |
| COMPLETED | (terminal) |
| FAILED | PREPARING (retry) |
| CANCELLED | (terminal) |

### 3.2 Valid Attempt Transitions

| From | Valid Targets |
|------|---------------|
| PENDING | RUNNING, CANCELLED |
| RUNNING | COMPLETED, FAILED, CANCELLED |
| COMPLETED | (terminal) |
| FAILED | (terminal - new attempt created) |
| CANCELLED | (terminal) |

### 3.3 Valid Classification Review Transitions

| From | Valid Targets |
|------|---------------|
| UNREVIEWED | IN_REVIEW, REVIEW_REQUIRED |
| IN_REVIEW | REVIEWED, UNREVIEWED |
| REVIEW_REQUIRED | IN_REVIEW, REVIEWED |
| REVIEWED | UNREVIEWED |

### 3.4 Valid Field Validation Transitions

| From | Valid Targets |
|------|---------------|
| PENDING | VALID, WARNING, INVALID, REQUIRES_REVIEW |
| VALID | WARNING, INVALID, REQUIRES_REVIEW |
| WARNING | VALID, INVALID, REQUIRES_REVIEW |
| INVALID | VALID, WARNING, REQUIRES_REVIEW |
| REQUIRES_REVIEW | VALID, WARNING, INVALID |

---

## 4. Retry Logic

### 4.1 Retry Policy by Stage

| Stage | Max Attempts | Base Delay | Max Delay | Backoff |
|-------|--------------|------------|-----------|---------|
| Preparing | 2 | 1s | 5s | Exponential |
| OCR | 3 | 5s | 60s | Exponential + Jitter |
| Classification | 3 | 2s | 30s | Exponential |
| Extraction | 3 | 3s | 30s | Exponential |
| Validation | 2 | 1s | 10s | Exponential |

### 4.2 Retry Conditions

| Error Type | Retryable |
|------------|-----------|
| Network timeout | ✅ |
| Provider 5xx | ✅ |
| Rate limit (429) | ✅ (with backoff) |
| Provider 4xx (except 429) | ❌ |
| Invalid document format | ❌ |
| Auth failure (401/403) | ❌ |
| Validation error | ❌ |

---

## 5. Idempotency

### 4.1 Idempotency Keys

- Client-provided `Idempotency-Key` header (8-128 chars, alphanumeric + `_` `-`)
- Scoped to `organization_id` + `document_id`
- Prevents duplicate job creation on retry
- Stored in `OCRJob.idempotency_key` with unique constraint

### 4.2 Idempotency Behavior

| Scenario | Behavior |
|----------|----------|
| Same key, same content | Return existing job |
| Same key, different content | 409 Conflict |
| Different key | New job |

---

## 5. Cancellation

### 5.1 Cancellation Rules

| Job Status | Cancellable? |
|------------|--------------|
| QUEUED | ✅ |
| PREPARING | ✅ |
| OCR_RUNNING | ✅ |
| TEXT_READY | ✅ |
| CLASSIFYING | ✅ |
| EXTRACTING | ✅ |
| VALIDATING | ✅ |
| REVIEW_REQUIRED | ✅ |
| COMPLETED | ❌ |
| FAILED | ❌ |
| CANCELLED | ❌ (already terminal) |

### 5.2 Cancellation Effects

1. Running attempts → CANCELLED
2. Pending attempts → CANCELLED
3. Job status → CANCELLED
4. Audit event recorded

---

*Lifecycle document version 1.0 — TruthOCR Phase 07 Complete*
