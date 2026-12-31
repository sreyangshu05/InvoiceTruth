# TruthOCR API Contracts

**Version:** 1.0  
**Date:** 2026-12-04  
**Status:** Partial; API contracts exist in the development scaffold; live database and security integration checks remain outstanding.

---

## 1. Overview

This document defines the API contracts for TruthOCR endpoints. All endpoints are under `/api/v1/documents/{document_id}/ocr/`.

---

## 2. Authentication & Authorization

### 2.1 Authentication
- Session-based authentication via cookies
- CSRF protection required for mutating endpoints
- `X-CSRF-Token` header required for POST/PATCH/DELETE

### 2.2 Authorization
All endpoints require authenticated session with organization context.

| Capability | Endpoints |
|------------|-----------|
| `document.read` | GET status, text, classification, extraction, validation, review history |
| `document.ocr` | POST process, reprocess, cancel |
| `extraction.read` | GET extraction, fields, validation |
| `extraction.correct` | PATCH field correct, POST field confirm |

### 2.3 Headers

| Header | Required | Description |
|--------|----------|-------------|
| `Idempotency-Key` | POST/PATCH | 8-128 chars, alphanumeric + `_` `-` |
| `X-CSRF-Token` | Mutating | CSRF token from session |
| `Content-Type` | POST/PATCH | `application/json` |

---

## 3. Endpoints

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

**Errors:**
| Code | Status | Cause |
|------|--------|-------|
| `document_not_eligible` | 409 | Failed eligibility checks |
| `job_already_exists` | 409 | Duplicate idempotency key |
| `permission_denied` | 403 | Missing `document.ocr` capability |

---

### 3.2 Get Processing Status

```
GET /api/v1/documents/{document_id}/ocr/status
```

**Response (200 OK):**
```json
{
  "id": "uuid",
  "document_id": "uuid",
  "status": "queued|preparing|ocr_running|text_ready|classifying|extracting|validating|review_required|completed|failed|cancelled",
  "current_stage": "preparing|ocr|classification|extraction|validation|review|null",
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

**Response (200 OK):**
```json
{
  "job": { /* OCRJobStatusResponse */ },
  "attempts": [ /* OCRAttemptResponse[] */ ],
  "extracted_text": { "items": [...], "total": 3, "limit": 50, "offset": 0 },
  "classification": { /* DocumentClassificationResponse */ },
  "extraction": { /* StructuredExtractionResponse */ },
  "validation_findings": { "items": [...], "total": 5, "limit": 50, "offset": 0 }
}
```

---

### 3.4 Get Extracted OCR Text

```
GET /api/v1/documents/{document_id}/ocr/text?limit=50&offset=0
```

**Response (200 OK):**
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
      "character_count": 20
    }
  ],
  "total": 3,
  "limit": 50,
  "offset": 0
}
```

---

### 3.5 Get Classification

```
GET /api/v1/documents/{document_id}/ocr/classification
```

**Response (200 OK):**
```json
{
  "id": "uuid",
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "predicted_type": "sales_invoice",
  "predicted_confidence": 0.92,
  "predicted_signals": {"keywords": ["invoice", "total"]},
  "corrected_type": "purchase_invoice",
  "corrected_by_user_id": "uuid",
  "corrected_at": "2026-12-04T10:30:00Z",
  "correction_note": "Corrected based on vendor name",
  "review_status": "reviewed",
  "provider": "mock_classification",
  "provider_metadata": {},
  "created_at": "2026-12-04T10:00:00Z",
  "updated_at": "2026-12-04T10:00:00Z"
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

**Response (200 OK):**
```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "review_status": "reviewed",
  "corrected_at": "2026-12-04T10:30:00Z"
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

**Response (200 OK):**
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
  "status": "valid|review_required|invalid|pending_validation",
  "validation_summary": {"error": 0, "warning": 1, "info": 2},
  "created_at": "2026-12-04T10:00:00Z",
  "updated_at": "2026-12-04T10:00:00Z"
}
```

---

### 3.10 Get Field Extractions

```
GET /api/v1/documents/{document_id}/ocr/extraction/fields?validation_status=pending
```

**Response (200 OK):**
```json
[
  {
    "id": "uuid",
    "structured_extraction_id": "uuid",
    "field_name": "total",
    "raw_value": "3792.08",
    "normalized_value": "3792.08",
    "source_page": 1,
    "source_bbox": {"x": 0.8, "y": 0.9, "width": 0.1, "height": 0.05},
    "source_snippet": "Total: $3,792.08",
    "extraction_method": "llm",
    "provider": "mock_extraction",
    "confidence": 0.95,
    "validation_status": "pending|valid|warning|invalid|requires_review",
    "revision": 1,
    "corrected_value": "3792.08",
    "corrected_by_user_id": "uuid",
    "corrected_at": "2026-12-04T10:30:00Z",
    "correction_note": "Corrected to match subtotal + tax",
    "created_at": "2026-12-04T10:00:00Z",
    "updated_at": "2026-12-04T10:30:00Z"
  }
]
```

---

### 3.12 Get Validation Findings

```
GET /api/v1/documents/{document_id}/ocr/validation?limit=50&offset=0&severity=error
```

**Response (200 OK):**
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
      "created_at": "2026-12-04T10:00:00Z"
    }
  ],
  "total": 5,
  "limit": 50,
  "offset": 0
}
```

---

### 3.13 Correct Field Value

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

**Response (200 OK):**
```json
{
  "field_extraction_id": "uuid",
  "corrected_value": "3792.08",
  "validation_status": "pending",
  "revision": 2,
  "corrected_at": "2026-12-04T10:30:00Z"
}
```

---

### 3.14 Confirm Field Value

```
POST /api/v1/documents/{document_id}/ocr/extraction/fields/{field_id}/confirm
```

**Request:**
```json
{
  "note": "Confirmed - matches source"
}
```

**Response (200 OK):**
```json
{
  "field_extraction_id": "uuid",
  "validation_status": "valid",
  "confirmed_at": "2026-12-04T10:30:00Z"
}
```

---

### 3.15 Reprocess Document

```
POST /api/v1/documents/{document_id}/ocr/reprocess
```

**Request:**
```json
{
  "idempotency_key": "client-generated-uuid",
  "correlation_id": "optional",
  "reason": "correction_made"
}
```

**Response (202 Accepted):**
```json
{
  "job_id": "uuid",
  "status": "queued",
  "message": "Document queued for TruthOCR reprocessing"
}
```

---

### 3.15 Cancel Processing

```
POST /api/v1/documents/{document_id}/ocr/cancel
```

**Response (204 No Content)**

---

### 3.16 Get Review History

```
GET /api/v1/documents/{document_id}/ocr/review/history?limit=50&offset=0
```

**Response (200 OK):**
```json
{
  "items": [
    {
      "id": "uuid",
      "document_classification_id": "uuid",
      "field_extraction_id": "uuid",
      "action": "correct|confirm|reject|start_review",
      "previous_value": "3792.08",
      "corrected_value": "3792.08",
      "reviewer_user_id": "uuid",
      "note": "Corrected to match subtotal + tax",
      "created_at": "2026-12-04T10:30:00Z"
    }
  ],
  "total": 5,
  "limit": 50,
  "offset": 0
}
```

---

## 4. Error Responses

### 4.1 Standard Error Format (RFC 9457)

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

### 4.2 Common Error Codes

| Code | Status | Description |
|------|--------|-------------|
| `document_not_eligible` | 409 | Failed eligibility checks |
| `job_already_exists` | 409 | Duplicate idempotency key |
| `job_not_found` | 404 | No OCR job for document |
| `invalid_job_state` | 409 | Operation invalid for current state |
| `permission_denied` | 403 | Missing capability |
| `document_unavailable` | 404 | Document not found/accessible |
| `provider_error` | 502 | Provider operation failed |
| `provider_rate_limit` | 429 | Rate limit exceeded |
| `provider_timeout` | 504 | Provider timeout |
| `provider_configuration` | 503 | Missing/invalid credentials |

---

## 5. Idempotency

### 5.1 Idempotency Key

- Header: `Idempotency-Key`
- Format: 8-128 chars, alphanumeric + `_` `-`
- Scoped to: `organization_id` + `document_id`
- Stored in `OCRJob.idempotency_key` with unique constraint

### 5.2 Behavior

| Scenario | Behavior |
|----------|----------|
| Same key, same content | Return existing job (200) |
| Same key, different content | 409 Conflict |
| Different key | New job created |

---

## 6. Pagination

### 6.1 Standard Parameters

| Parameter | Default | Max |
|-----------|---------|-----|
| `limit` | 50 | 200 |
| `offset` | 0 | - |

### 6.2 Response Format

```json
{
  "items": [...],
  "total": 100,
  "limit": 50,
  "offset": 0
}
```

---

## 6. Field Correction/Confirmation Payloads

### 6.1 Field Correction

```
PATCH /{doc_id}/ocr/extraction/fields/{field_id}/correct
```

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
  "corrected_at": "2026-12-04T10:30:00Z"
}
```

### 6.2 Field Confirmation

```
POST /{doc_id}/ocr/extraction/fields/{field_id}/confirm
```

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
  "confirmed_at": "2026-12-04T10:30:00Z"
}
```

---

## 6. Classification Correction/Confirmation

### 6.1 Correct Classification

```
POST /{doc_id}/ocr/classification/correct
```

```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "note": "Corrected based on vendor name"
}
```

### 6.2 Confirm Classification

```json
{
  "classification_id": "uuid",
  "note": "Confirmed - vendor matches"
}
```

### 6.3 Reject Classification

```json
{
  "classification_id": "uuid",
  "note": "Document is actually a receipt"
}
```

---

## 6. Reprocess & Cancel

### 6.1 Reprocess

```
POST /{doc_id}/ocr/reprocess
```

```json
{
  "idempotency_key": "client-uuid",
  "correlation_id": "optional",
  "reason": "correction_made"
}
```

### 6.2 Cancel

```
POST /{doc_id}/ocr/cancel
```
- Only works for non-terminal states
- Transitions job to `cancelled`
- Marks running/pending attempts as cancelled

---

## 7. Review History

```
GET /{doc_id}/ocr/review/history?limit=50&offset=0
```

Returns combined classification + field review decisions.

---

## 7. Error Response Format

All errors follow RFC 9457:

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

---

*API Contracts document version 1.0 — TruthOCR Phase 07 Complete*
