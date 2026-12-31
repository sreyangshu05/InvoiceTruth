# TruthOCR Processing API & Frontend Integration Contract

**Prompt:** P07-021 — TruthOCR Processing API & Frontend Integration Contract  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the API contracts for TruthOCR processing, enabling frontend integration for document intelligence workflows.

All endpoints are under `/api/v1/documents/{document_id}/ocr/*` and require authentication with appropriate capabilities.

---

## 2. Authentication & Authorization

| Endpoint Category | Required Capability |
|-------------------|---------------------|
| Start processing, reprocess, cancel | `document.ocr` |
| Read status, text, classification, extraction, validation | `document.read` |
| Correct classification, confirm/reject classification | `extraction.correct` |
| Correct field, confirm field | `extraction.correct` |
| Review history | `extraction.correct` |

All endpoints require valid session with CSRF token for mutating operations.

---

## 3. API Endpoints

### 3.1 Start OCR Processing

```
POST /api/v1/documents/{document_id}/ocr/process
```

**Request:**
```json
{
  "idempotency_key": "client-generated-uuid",
  "correlation_id": "optional-correlation-id",
  "force_reprocess": false
}
```

**Response (202 Accepted):**
```json
{
  "job_id": "uuid",
  "status": "queued",
  "message": "Document queued for TruthOCR processing"
}
```

**Error Responses:**
- `409` - Document not eligible, job already exists
- `403` - Missing `document.ocr` capability
- `404` - Document not found

---

### 3.2 Get Processing Status

```
GET /api/v1/documents/{document_id}/ocr/status
```

**Response:**
```json
{
  "id": "uuid",
  "document_id": "uuid",
  "status": "queued|preparing|ocr_running|text_ready|classifying|extracting|validating|review_required|completed|failed|cancelled",
  "current_stage": "preparing|ocr|classification|extraction|validation|review",
  "schema_version": "1",
  "correlation_id": "string",
  "error_class": "string|null",
  "error_detail": "string|null",
  "started_at": "ISO8601|null",
  "completed_at": "ISO8601|null",
  "created_at": "ISO8601",
  "updated_at": "ISO8601"
}
```

---

### 3.3 Get Complete Job Detail

```
GET /api/v1/documents/{document_id}/ocr/job/{job_id}
```

**Response:** Complete job with attempts, extracted text, classification, extraction, and validation findings.

---

### 3.4 Get Extracted OCR Text

```
GET /api/v1/documents/{document_id}/ocr/text?limit=50&offset=0
```

**Response:**
```json
{
  "items": [
    {
      "page_number": 1,
      "text_content": "INVOICE\nTotal: $100.00",
      "extraction_method": "ocr|embedded|hybrid",
      "provider": "mock_ocr",
      "confidence": 0.95,
      "bbox_data": {"blocks": [...]},
      "language": "en",
      "character_count": 20,
      "created_at": "ISO8601"
    }
  ],
  "total": 3,
  "limit": 50,
  "offset": 0
}
```

---

### 3.5 Get Document Classification

```
GET /api/v1/documents/{document_id}/ocr/classification
```

**Response:**
```json
{
  "id": "uuid",
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "predicted_type": "sales_invoice",
  "predicted_confidence": 0.92,
  "predicted_signals": {"keywords": ["invoice", "total"]},
  "corrected_type": "purchase_invoice|null",
  "corrected_by_user_id": "uuid|null",
  "corrected_at": "ISO8601|null",
  "correction_note": "string|null",
  "review_status": "unreviewed|in_review|reviewed|review_required",
  "provider": "mock_classification",
  "provider_metadata": {},
  "created_at": "ISO8601",
  "updated_at": "ISO8601"
}
```

---

### 3.6 Correct Classification

```
POST /api/v1/documents/{document_id}/ocr/classification/correct
```

**Request:**
```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "note": "Corrected based on vendor name"
}
```

**Response:**
```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "review_status": "reviewed",
  "corrected_at": "ISO8601"
}
```

---

### 3.7 Confirm Classification

```
POST /api/v1/documents/{document_id}/ocr/classification/confirm
```

**Request:**
```json
{
  "classification_id": "uuid",
  "note": "Confirmed - vendor matches"
}
```

---

### 3.8 Reject Classification

```
POST /api/v1/documents/{document_id}/ocr/classification/reject
```

**Request:**
```json
{
  "classification_id": "uuid",
  "note": "Document is actually a receipt"
}
```

---

### 3.9 Get Structured Extraction

```
GET /api/v1/documents/{document_id}/ocr/extraction
```

**Response:**
```json
{
  "id": "uuid",
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "schema_name": "invoice_v1",
  "schema_version": "1",
  "extraction_data": {
    "invoice_number": "INV-123",
    "invoice_date": "2026-01-15",
    "total": "3792.08",
    "line_items": [...]
  },
  "extraction_method": "llm",
  "provider": "mock_extraction",
  "status": "valid|review_required|invalid",
  "validation_summary": {"error": 0, "warning": 0, "info": 0, "critical": 0},
  "created_at": "ISO8601",
  "updated_at": "ISO8601"
}
```

---

### 3.10 Get Extraction Fields

```
GET /api/v1/documents/{document_id}/ocr/extraction/fields?validation_status=pending
```

**Response:** Array of field extractions with provenance.

---

### 3.11 Get Validation Findings

```
GET /api/v1/documents/{document_id}/ocr/validation?limit=50&offset=0&severity=error
```

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "structured_extraction_id": "uuid",
      "rule_code": "invoice.total_matches_subtotal_plus_tax",
      "severity": "error",
      "message": "Total (3792.08) does not match subtotal (3495.00) + tax (297.08) = 3792.08",
      "expected": "3792.08",
      "actual": "3792.08",
      "field_references": ["subtotal", "tax_amount", "total"],
      "rule_metadata": {},
      "created_at": "ISO8601"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

---

### 3.12 Correct Field Value

```
PATCH /api/v1/documents/{document_id}/ocr/extraction/fields/{field_id}/correct
```

**Request:**
```json
{
  "corrected_value": "3792.08",
  "note": "Corrected to match subtotal + tax"
}
```

**Response:**
```json
{
  "field_extraction_id": "uuid",
  "corrected_value": "3792.08",
  "validation_status": "pending",
  "revision": 2,
  "corrected_at": "ISO8601"
}
```

---

### 3.13 Confirm Field Value

```
POST /api/v1/documents/{document_id}/ocr/extraction/fields/{field_id}/confirm
```

**Request:**
```json
{
  "note": "Confirmed - matches source"
}
```

**Response:**
```json
{
  "field_extraction_id": "uuid",
  "validation_status": "valid",
  "confirmed_at": "ISO8601"
}
```

---

### 3.14 Reprocess Document

```
POST /api/v1/documents/{document_id}/ocr/reprocess
```

**Request:**
```json
{
  "idempotency_key": "client-generated-uuid",
  "correlation_id": "optional"
}
```

**Response:** Same as start processing.

---

### 3.15 Cancel Processing

```
POST /api/v1/documents/{document_id}/ocr/cancel
```

**Response:** 204 No Content

---

### 3.16 Get Review History

```
GET /api/v1/documents/{document_id}/ocr/review/history?limit=50&offset=0
```

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "document_classification_id": "uuid|null",
      "field_extraction_id": "uuid|null",
      "action": "correct|confirm|reject|start_review",
      "previous_value": "string|null",
      "corrected_value": "string|null",
      "reviewer_user_id": "uuid",
      "note": "string|null",
      "created_at": "ISO8601"
    }
  ],
  "total": 5,
  "limit": 50,
  "offset": 0
}
```

---

## 4. Error Response Format

All errors follow RFC 9457 `application/problem+json`:

```json
{
  "type": "about:blank",
  "title": "Error title",
  "status": 409,
  "detail": "Human-readable explanation",
  "instance": "/api/v1/documents/.../ocr/process",
  "code": "machine_readable_code",
  "traceId": "correlation-id"
}
```

**Common Error Codes:**
| Code | Status | Description |
|------|--------|-------------|
| `document_not_eligible` | 409 | Document fails preflight checks |
| `job_already_exists` | 409 | Job exists for idempotency key |
| `job_not_found` | 404 | No OCR job for document |
| `invalid_job_state` | 409 | Operation invalid for current state |
| `permission_denied` | 403 | Missing capability |
| `document_unavailable` | 404 | Document not found/accessible |

---

## 5. Idempotency

All mutating endpoints require `Idempotency-Key` header:
- Format: alphanumeric + `_` `-`, 8-128 chars
- Scoped to organization + document
- Prevents duplicate processing on retry

---

## 6. Frontend Integration Notes

### 6.1 Polling for Status
```javascript
async function pollJobStatus(documentId, jobId) {
  while (true) {
    const response = await fetch(`/api/v1/documents/${documentId}/ocr/job/${jobId}`);
    const job = await response.json();
    if (['completed', 'failed', 'cancelled', 'review_required'].includes(job.job.status)) {
      return job;
    }
    await new Promise(r => setTimeout(r, 2000)); // 2s polling
  }
}
```

### 6.2 Starting Processing
```javascript
async function startOCR(documentId) {
  const idempotencyKey = crypto.randomUUID();
  const response = await fetch(`/api/v1/documents/${documentId}/ocr/process`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Idempotency-Key': idempotencyKey,
      'X-CSRF-Token': getCsrfToken(),
    },
    credentials: 'include',
    body: JSON.stringify({ idempotency_key: idempotencyKey }),
  });
  return response.json();
}
```

### 6.3 Review Workflow
```javascript
// Correct a field
await fetch(`/api/v1/documents/${docId}/ocr/extraction/fields/${fieldId}/correct`, {
  method: 'PATCH',
  headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': getCsrfToken() },
  credentials: 'include',
  body: JSON.stringify({ corrected_value: '3792.08', note: 'Fixed total' }),
});

// Confirm a field
await fetch(`/api/v1/documents/${docId}/ocr/extraction/fields/${fieldId}/confirm`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': getCsrfToken() },
  credentials: 'include',
  body: JSON.stringify({ note: 'Confirmed' }),
});
```

---

## 7. Document Type Catalog

Available at `GET /api/v1/documents/types` (future) or via schema:

```json
[
  {"type": "sales_invoice", "label": "Sales Invoice", "schema": "invoice_v1"},
  {"type": "purchase_invoice", "label": "Purchase Invoice", "schema": "invoice_v1"},
  {"type": "credit_note", "label": "Credit Note", "schema": "credit_note_v1"},
  // ... 17 types total
]
```

---

## 8. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/api/routes.py` | All 16 endpoints |
| `backend/src/invoicetruth/truthocr/api/__init__.py` | Router export |
| `backend/src/invoicetruth/api/app.py` | Router registration |

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.