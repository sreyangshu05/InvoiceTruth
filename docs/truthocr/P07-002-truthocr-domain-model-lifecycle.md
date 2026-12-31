# TruthOCR Domain Model & Processing Lifecycle

**Prompt:** P07-002 — TruthOCR Domain Model & Processing Lifecycle  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the TruthOCR domain model and processing lifecycle implementation. The domain model defines distinct concepts for document intelligence processing, separate from DocumentHub's document lifecycle. The processing lifecycle provides explicit state transitions with validation.

---

## 2. Domain Concepts

### 2.1 Core Entities

| Entity | Table | Purpose |
|--------|-------|---------|
| **OCRJob** | `ocr_jobs` | Orchestration job coordinating the full pipeline |
| **OCRAttempt** | `ocr_attempts` | Individual provider execution attempt (supports retries) |
| **ExtractedText** | `extracted_texts` | Page-level OCR text artifacts with provenance |
| **DocumentClassification** | `document_classifications` | Predicted + human-corrected document type |
| **StructuredExtraction** | `structured_extractions` | Schema-validated complete extraction result |
| **FieldExtraction** | `field_extractions` | Field-level values with source evidence |
| **ValidationFinding** | `validation_findings` | Deterministic validation rule results |
| **ReviewDecision** | `review_decisions` | Human corrections/confirmations audit trail |
| **ProviderMetadata** | `provider_metadata` | Provider execution details for observability |

### 2.2 Key Design Principles

1. **Separation from DocumentHub** — TruthOCR tables reference `documents.id` but maintain independent lifecycle
2. **Tenant Isolation** — All tables include `organization_id` FK to `organizations.id`
3. **Provenance Preservation** — Every extracted value traces to source page/region/provider
4. **Immutable History** — Corrections create new revisions; originals never overwritten
5. **Versioned Schemas** — Extraction schemas are versioned; results reference schema version

---

## 3. Processing Lifecycle

### 3.1 Job Status States

```
QUEUED → PREPARING → OCR_RUNNING → TEXT_READY → CLASSIFYING → EXTRACTING → VALIDATING → REVIEW_REQUIRED / COMPLETED
                ↘ FAILED → PREPARING (retry)
                ↘ CANCELLED (terminal)
```

### 3.2 Valid Job Transitions

| Current Status | Valid Targets |
|----------------|---------------|
| `queued` | `preparing`, `cancelled` |
| `preparing` | `ocr_running`, `failed`, `cancelled` |
| `ocr_running` | `text_ready`, `failed`, `cancelled` |
| `text_ready` | `classifying`, `failed`, `cancelled` |
| `classifying` | `extracting`, `failed`, `cancelled` |
| `extracting` | `validating`, `failed`, `cancelled` |
| `validating` | `review_required`, `completed`, `failed`, `cancelled` |
| `review_required` | `completed`, `failed`, `cancelled` |
| `completed` | *(terminal)* |
| `failed` | `preparing` (retry) |
| `cancelled` | *(terminal)* |

### 3.3 Pipeline Stages

| Stage | Status Values | Description |
|-------|---------------|-------------|
| `preparing` | `preparing` | Eligibility checks, document retrieval |
| `ocr` | `ocr_running`, `text_ready` | OCR text extraction |
| `classification` | `classifying` | Document type classification |
| `extraction` | `extracting` | Structured field extraction |
| `validation` | `validating` | Deterministic validation rules |
| `review` | `review_required` | Human review needed |

### 3.4 Attempt Status States

```
PENDING → RUNNING → COMPLETED
                ↘ FAILED
                ↘ CANCELLED
```

### 3.5 Classification Review States

```
UNREVIEWED → IN_REVIEW → REVIEWED
     ↘ REVIEW_REQUIRED → IN_REVIEW → REVIEWED
     ↘ (can reopen) REVIEWED → UNREVIEWED
```

### 3.6 Field Validation States

```
PENDING → VALID / WARNING / INVALID / REQUIRES_REVIEW
     (can re-validate from any state)
```

---

## 4. Implementation Files

### 4.1 Domain Models
- `backend/src/invoicetruth/truthocr/domain/models.py` — SQLAlchemy models for all entities

### 4.2 Lifecycle Validation
- `backend/src/invoicetruth/truthocr/domain/lifecycle.py` — State machine validation, transition functions

### 4.3 API Schemas
- `backend/src/invoicetruth/truthocr/domain/schemas.py` — Pydantic request/response schemas

### 4.4 Domain Errors
- `backend/src/invoicetruth/truthocr/domain/errors.py` — TruthOCR-specific error classes

### 4.5 Package Exports
- `backend/src/invoicetruth/truthocr/domain/__init__.py` — Public API exports

---

## 5. API Contracts

### 5.1 Job Management
- `OCRJobStartRequest` — Start processing with idempotency key
- `OCRJobStartResponse` — Created job ID and initial status
- `OCRJobStatus` — Current job status with stage info
- `OCRJobDetailResponse` — Complete job with attempts and results

### 5.2 Results
- `ExtractedTextResponse` — Paginated page-level OCR text
- `DocumentClassificationResponse` — Classification with review status
- `StructuredExtractionResponse` — Schema-validated extraction
- `FieldExtractionResponse` — Field-level values with provenance
- `ValidationFindingsResponse` — Deterministic validation results

### 5.3 Review
- `ClassificationCorrectionRequest/Response` — Correct document type
- `FieldCorrectionRequest/Response` — Correct field value
- `FieldConfirmationRequest/Response` — Confirm field value
- `ReviewHistoryResponse` — Audit trail of review decisions

### 5.4 Document Type Catalog
- `DOCUMENT_TYPE_CATALOG` — 17 supported document types with schema mappings

---

## 6. Error Classes

| Error | HTTP Status | Use Case |
|-------|-------------|----------|
| `DocumentNotEligibleError` | 409 | Document fails preflight checks |
| `ProviderError` | 502 | Provider operation failed |
| `ProviderRateLimitError` | 429 | Provider rate limit exceeded |
| `ProviderTimeoutError` | 504 | Provider request timed out |
| `ProviderConfigurationError` | 503 | Missing/invalid provider credentials |
| `ExtractionError` | 500 | Structured extraction failed |
| `ValidationError` | 422 | Validation detected inconsistencies |
| `ReviewError` | 400 | Review operation failed |
| `SchemaError` | 404 | Extraction schema not found |
| `PreprocessingError` | 500 | Document preprocessing failed |
| `UnsupportedFormatError` | 415 | Format not supported for OCR |
| `DocumentTooLargeError` | 413 | Document exceeds size limits |
| `JobNotFoundError` | 404 | OCR job not found |
| `JobAlreadyExistsError` | 409 | Duplicate job for document |
| `InvalidJobStateError` | 409 | Operation invalid for current state |
| `ProviderNotAvailableError` | 503 | No provider configured for stage |
| `CostLimitExceededError` | 402 | Processing would exceed cost limit |

---

## 7. Testing

### 7.1 Unit Tests (No Database)
- `tests/test_truthocr_domain.py` — Lifecycle logic, validation rules, state transitions
- 19 tests passing covering all state machines

### 7.2 Integration Tests (Require PostgreSQL)
- Marked with `@pytest.mark.integration`
- Skipped by default; run with `INVOICETRUTH_RUN_DB_TESTS=true`
- Test full CRUD operations with database

---

## 8. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Document storage status and OCR processing status are separate | ✅ | Separate tables: `documents` vs `ocr_jobs` |
| State transitions are explicit and validated | ✅ | `validate_job_transition()`, `transition_ocr_job()` |
| Invalid transitions are rejected | ✅ | `OCRJobLifecycleError` raised with code `ocr_job_transition_not_allowed` |
| Processing history can be inspected | ✅ | `OCRAttempt` records per stage, `ReviewDecision` audit trail |
| Reprocessing does not destroy previous results | ✅ | Retry creates new `OCRAttempt` with incremented `attempt_number` |

---

## 9. Next Steps

Proceed to **P07-003 — TruthOCR Database Schema & Migration Implementation** to create the Alembic migrations for the new tables.

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.