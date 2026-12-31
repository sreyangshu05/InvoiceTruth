# TruthOCR Secure Document Retrieval for OCR Workers

**Prompt:** P07-006 — Secure Document Retrieval for OCR Workers  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the secure document retrieval implementation for TruthOCR OCR workers. The retrieval service ensures that private documents are accessed securely through the approved storage adapter with proper authorization, validation, and cleanup.

---

## 2. Security Requirements Addressed

| Requirement | Implementation |
|-------------|----------------|
| Retrieve private files through approved storage adapter | Uses `StorageAdapter` (MinIO/S3) exclusively |
| Validate document ownership and processing authorization | Calls `check_document_eligibility()` before retrieval |
| Use temporary access only when necessary | Context managers with automatic cleanup |
| Avoid public permanent URLs | Never generates presigned URLs; uses direct storage access |
| Restrict worker access to required files | Eligibility checks enforce tenant + document ownership |
| Clean temporary files after processing | `RetrievedDocument.cleanup()` and context managers |
| Prevent path traversal and unsafe file handling | Sanitized temp filenames, no user input in paths |
| Protect against malicious/malformed documents | File signature validation, size limits, checksum verification |

---

## 3. Implementation Files

### 3.1 Retrieval Service
- `backend/src/invoicetruth/truthocr/pipeline/retrieval.py`
  - `SecureDocumentRetriever` — Main service class
  - `RetrievedDocument` — Container for document data with cleanup
  - `create_retriever()` — Factory function
  - `retrieve_document_for_ocr()` — Convenience context manager

### 3.2 Pipeline Integration
- `backend/src/invoicetruth/truthocr/pipeline/stages.py` — Updated `handle_ocr_stage()` to use `SecureDocumentRetriever`
- `backend/src/invoicetruth/truthocr/pipeline/__init__.py` — Exports retrieval components

---

## 4. Retrieval Flow

```
OCR Worker (handle_ocr_stage)
    │
    ▼
SecureDocumentRetriever.retrieve_document()
    │
    ├── check_document_eligibility()  ──▶ Validates:
    │    ├── Document exists & owned by tenant
    │    ├── Not deleted
    │    ├── Lifecycle status allows processing
    │    ├── Security scan = clean
    │    ├── Format supported, size within limits
    │    ├── Storage object exists
    │    ├── No duplicate job (idempotency)
    │    └── Actor has document.ocr capability
    │
    ├── Retrieve from StorageAdapter (MinIO/S3)
    │
    ├── Verify SHA-256 checksum (stored + optional expected)
    │
    ├── Validate file size (≤ 10 MB)
    │
    ├── Validate file signature (magic bytes)
    │
    ├── Store in temp file if > 1 MB (otherwise memory)
    │
    └── Return RetrievedDocument
          │
          ├── .data property (bytes)
          ├── .temp_path property (Path | None)
          └── .cleanup() method
```

---

## 5. Key Classes

### `SecureDocumentRetriever`
```python
retriever = SecureDocumentRetriever(session, storage)

# Single retrieval
doc = retriever.retrieve_document(
    document_id=UUID,
    organization_id=UUID,
    actor_user_id=UUID,
    validate_content=True,
    expected_checksum="sha256...",  # Optional
    current_job_id=UUID,  # Optional: exclude current job from active job check
)
data = doc.data
doc.cleanup()

# Context manager (auto-cleanup)
with retriever.retrieve_as_file(doc_id, org_id, user_id) as temp_path:
    # Process temp_path
    pass  # Auto-cleaned

# Cleanup all temp files
retriever.cleanup_temp_files()
```

### `RetrievedDocument`
```python
@dataclass(frozen=True)
class RetrievedDocument:
    document_id: UUID
    content_type: str
    file_size_bytes: int
    checksum_sha256: str
    _temp_path: Path | None
    _data: bytes | None

    @property
    def data(self) -> bytes:  # Loads from temp file if needed
        ...

    @property
    def temp_path(self) -> Path | None:
        ...

    def cleanup(self) -> None:  # Removes temp file
        ...
```

---

## 6. Validation Performed

| Validation | When | Error Type |
|------------|------|------------|
| Document exists | Eligibility check | `DocumentNotEligibleError` (code: `document_not_found`) |
| Tenant ownership | Eligibility check | `DocumentNotEligibleError` (code: `document_not_accessible`) |
| Not deleted | Eligibility check | `DocumentNotEligibleError` (code: `document_deleted`) |
| Lifecycle status | Eligibility check | `DocumentNotEligibleError` (code: `invalid_lifecycle_status`) |
| Security scan = clean | Eligibility check | `DocumentNotEligibleError` (code: `document_quarantined`/`document_rejected`) |
| Format supported | Eligibility + signature | `UnsupportedFormatError` |
| Size ≤ 10 MB | Eligibility + retrieval | `DocumentTooLargeError` |
| Storage accessible | Eligibility check | `StorageError` |
| Checksum matches | After retrieval | `PreprocessingError` (code: `checksum_mismatch`) |
| File signature valid | After retrieval | `UnsupportedFormatError` |

---

## 7. Temporary File Management

- **Threshold**: Files > 1 MB written to temp file (configurable)
- **Location**: `tempfile.mkdtemp(prefix="truthocr_")`
- **Naming**: `{document_id_hex[:16]}.tmp` (sanitized, no user input)
- **Cleanup**: 
  - Automatic via `RetrievedDocument.cleanup()`
  - Context manager `retrieve_as_file()` 
  - `SecureDocumentRetriever.cleanup_temp_files()` on exit
  - `__enter__`/`__exit__` support for `with` statement

---

## 8. OCR Stage Integration

The `handle_ocr_stage()` function now uses:

```python
retriever = SecureDocumentRetriever(session, storage)
try:
    retrieved = retriever.retrieve_document(
        job.document_id,
        job.organization_id,
        job.initiated_by_user_id,
        validate_content=True,
        expected_checksum=document.checksum_sha256,
    )
    document_bytes = retrieved.data
finally:
    retriever.cleanup_temp_files()
```

This replaces the previous direct `MinIOStorageAdapter` usage with full security checks.

---

## 9. Testing

### Unit Tests
- No database required for retriever logic
- Mock StorageAdapter for isolation
- Test eligibility integration, checksum validation, temp file cleanup

### Integration Tests
- Require PostgreSQL + MinIO
- Marked `@pytest.mark.integration`

---

## 10. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Retrieve private files through approved storage adapter | ✅ | Uses `StorageAdapter` (MinIO/S3) exclusively |
| Validate document ownership and processing authorization | ✅ | `check_document_eligibility()` called before retrieval |
| Use temporary access only when necessary | ✅ | Temp files only for > 1 MB; context managers |
| Avoid public permanent URLs | ✅ | Never generates presigned URLs |
| Restrict worker access to required files | ✅ | Eligibility enforces tenant + document ownership |
| Clean temporary files after processing | ✅ | `cleanup()` on `RetrievedDocument`, context managers |
| Prevent path traversal and unsafe file handling | ✅ | Sanitized temp names, no user input in paths |
| Protect against malicious/malformed documents | ✅ | Signature validation, size limits, checksums |

---

## 11. Next Steps

Proceed to:
- **P07-007** — Document Preprocessing & Format Normalization Engine
- **P07-008** — OCR Text Extraction Engine (already partially implemented)
- **P07-009** — Embedded PDF Text Extraction & OCR Fallback
- **P07-010** — OCR Page, Layout & Source Coordinate Preservation
- **P07-011** — OCR Quality Assessment & Extraction Confidence
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.