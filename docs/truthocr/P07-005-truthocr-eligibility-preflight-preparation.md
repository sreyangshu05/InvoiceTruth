# TruthOCR Document Eligibility, Preflight & Processing Preparation

**Prompt:** P07-005 — Document Eligibility, Preflight & Processing Preparation  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the TruthOCR preflight and preparation implementation. Before OCR processing begins, the system performs comprehensive eligibility checks and prepares the processing job.

---

## 2. Eligibility Checks

The `EligibilityService` validates the following before processing:

| Check | Description | Failure Code |
|-------|-------------|--------------|
| Document exists | Document record found in database | `document_not_found` |
| Tenant ownership | Document belongs to requesting organization | `document_not_accessible` |
| Not deleted | Document not soft-deleted | `document_deleted` |
| Lifecycle status | Status allows processing (uploaded, ready, processing, processing_failed) | `invalid_lifecycle_status` |
| Security scan | Status is `clean` (not `quarantined` or `rejected`) | `document_quarantined`, `document_rejected` |
| Supported format | MIME type in approved list (PDF, JPEG, PNG, TIFF) | `unsupported_file_type` |
| Size limit | File size ≤ 10 MB (configurable) | `file_too_large` |
| Storage accessible | Object exists in object storage | `storage_error` |
| No duplicate job | No active job for same document (unless `force_reprocess`) | `job_already_in_progress`, `job_already_completed` |
| Actor permission | User has `document.ocr` capability | `permission_denied` |

---

## 3. Implementation Files

### 3.1 Eligibility Service
- `backend/src/invoicetruth/truthocr/pipeline/eligibility.py`
  - `EligibilityResult` — Dataclass with `eligible`, `document_id`, `reason`, `details`
  - `EligibilityService` — Main service class with `check_eligibility()` method
  - `check_document_eligibility()` — Convenience function

### 3.2 Preparation Service
- `backend/src/invoicetruth/truthocr/pipeline/preparation.py`
  - `PreparationResult` — Dataclass with `job_id`, `document_id`, `status`, `message`, `idempotency_key`
  - `PreparationService` — Orchestrates eligibility check → job creation → stage enqueueing
  - `prepare_document_processing()` — Convenience function

### 3.3 Stage Handlers
- `backend/src/invoicetruth/truthocr/pipeline/stages.py`
  - `handle_preparing_stage()` — Re-validates eligibility, transitions to OCR, enqueues OCR stage
  - `handle_ocr_stage()` — Retrieves document, runs OCR provider, stores extracted text
  - `handle_classification_stage()` — Runs classification provider, stores classification
  - `handle_extraction_stage()` — Runs extraction provider with schema, stores fields with provenance
  - `handle_validation_stage()` — Runs deterministic validation rules, determines final status
  - `register_truthocr_handlers()` — Registers all handlers with job system

### 3.4 Validation Rules
- `backend/src/invoicetruth/truthocr/extraction/validation.py`
  - `run_validation_rules()` — Main entry point for validation
  - Invoice rules: total = subtotal + tax, line items sum, line calculations, dates, currency, tax consistency
  - Credit note rules: negative total, original invoice reference
  - Purchase order rules: line items sum, dates
  - Generic rules: required fields, empty values

---

## 4. Preparation Flow

```
Client Request (POST /api/v1/documents/{id}/ocr/process)
    │
    ▼
EligibilityService.check_eligibility()
    │
    ├── Document exists, owned by tenant, not deleted
    ├── Lifecycle status valid
    ├── Security scan = clean
    ├── Format supported, size within limits
    ├── Storage object exists
    ├── No active duplicate job (idempotency key)
    └── Actor has document.ocr capability
    │
    ▼
PreparationService.prepare_processing()
    │
    ├── Creates OCRJob record (status=queued)
    ├── Enqueues truthocr.prepare job (idempotency: prepare-{job_id})
    ├── Updates document.processing_status = "pending"
    │
    ▼
Returns PreparationResult { job_id, status="queued", message }
```

---

## 5. Pipeline Stage Flow

```
truthocr.prepare (preparing stage)
    ├── Re-check eligibility
    ├── Transition job: queued → preparing → ocr_running
    └── Enqueue truthocr.ocr

truthocr.ocr (OCR stage)
    ├── Get OCR provider for document format/size
    ├── Create OCRAttempt record
    ├── Retrieve document bytes from storage
    ├── Run provider.extract_text()
    ├── Store ExtractedText per page (with bbox, confidence, language)
    ├── Store ProviderMetadata (latency, cost, pages)
    ├── Transition job: ocr_running → text_ready
    └── Enqueue truthocr.classify

truthocr.classify (classification stage)
    ├── Get extracted text pages
    ├── Run classification provider
    ├── Store DocumentClassification (predicted_type, confidence, signals)
    ├── Transition job: text_ready → extracting
    └── Enqueue truthocr.extract

truthocr.extract (extraction stage)
    ├── Get classification → determine schema
    ├── Get extracted text pages
    ├── Run extraction provider with schema
    ├── Store StructuredExtraction + FieldExtraction (with provenance)
    ├── Transition job: extracting → validating
    └── Enqueue truthocr.validate

truthocr.validate (validation stage)
    ├── Get StructuredExtraction + FieldExtractions
    ├── Run deterministic validation rules (run_validation_rules)
    ├── Store ValidationFinding per rule
    ├── Determine extraction status (valid, review_required, invalid)
    ├── Transition job: validating → review_required / completed
    └── Done
```

---

## 6. Idempotency & Retry Handling

- **Client idempotency key** — Scoped to `organization_id + document_id`, prevents duplicate jobs
- **Stage idempotency keys** — `prepare-{job_id}`, `ocr-{job_id}`, `classify-{job_id}`, etc.
- **Attempt tracking** — Each stage creates `OCRAttempt` with incrementing `attempt_number`
- **Retry logic** — Failed jobs transition `failed → preparing` (handled by job worker)
- **Provider rate limits** — Caught as `ProviderRateLimitError`, marked retryable
- **Provider timeouts** — Caught as `ProviderTimeoutError`, marked retryable

---

## 7. Provider Integration

Uses provider registry from P07-004:
- `get_provider_for_stage(stage, content_type, file_size_bytes)` — Selects best provider
- Mock providers registered by default for development
- Real providers (AWS Textract, Azure DI, Google DAI) loaded when credentials configured

---

## 8. Error Handling

| Error | HTTP Status | Retryable | Description |
|-------|-------------|-----------|-------------|
| `DocumentNotEligibleError` | 409 | No | Document fails preflight |
| `JobAlreadyExistsError` | 409 | No | Duplicate idempotency key |
| `StageHandlerError` | 500/429/504 | Varies | Stage execution failure |
| `ProviderError` | 502 | Varies | Provider operation failed |
| `ProviderRateLimitError` | 429 | Yes | Rate limit exceeded |
| `ProviderTimeoutError` | 504 | Yes | Provider timeout |

---

## 9. Testing

### Unit Tests (No Database)
- `tests/test_truthocr_domain.py` — Lifecycle logic, validation rules
- All 19 unit tests passing

### Integration Tests (Require PostgreSQL)
- Marked `@pytest.mark.integration`
- Run with `INVOICETRUTH_RUN_DB_TESTS=true`

---

## 10. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Invalid documents rejected before provider execution | ✅ | `EligibilityService.check_eligibility()` runs first |
| User cannot process another tenant's document | ✅ | Ownership check: `document.organization_id == organization_id` |
| Repeated requests don't create uncontrolled duplicate jobs | ✅ | Idempotency key scoped to org+document; existing job check |
| Every rejection has understandable reason | ✅ | `EligibilityResult` includes `reason` and `details` with `code` |

---

## 11. Next Steps

Proceed to:
- **P07-006** — Secure Document Retrieval for OCR Workers (uses existing StorageAdapter)
- **P07-007** — Document Preprocessing & Format Normalization Engine
- **P07-008** — OCR Text Extraction Engine (implemented in `handle_ocr_stage`)
- **P07-009** — Embedded PDF Text Extraction & OCR Fallback
- **P07-010** — OCR Page, Layout & Source Coordinate Preservation
- **P07-011** — OCR Quality Assessment & Extraction Confidence
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.