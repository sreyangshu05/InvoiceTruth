# EntityLink DocumentHub Integration

## Overview

EntityLink integrates with DocumentHub to provide seamless OCR processing workflows. This document describes the integration points, API contracts, and data flows between DocumentHub and EntityLink.

## Integration Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   DocumentHub   │────►│    EntityLink   │────►│   Downstream    │
│                 │     │                 │     │   Modules       │
│  • Upload UI    │     │  • Ingestion    │     │  • PurchaseVerify
│  • Library UI   │     │  • Matching     │     │  • DeliveryProof
│  • Search       │     │  • Review       │     │  • PayMatch
│  • Document     │     │  • Audit        │     │  • Reconciliation
│    Details      │     │                 │     │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

## Integration Points

### 1. OCR Trigger from DocumentHub

**Endpoint**: `POST /api/v1/entitylink/documents/{document_id}/process`

**Trigger**: User clicks "Process with TruthOCR" in DocumentHub document detail view

**Request**:
```json
{
  "idempotency_key": "dh-trigger-001",
  "correlation_id": "corr-dh-001",
  "force_reprocess": false
}
```

**Response**:
```json
{
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "action": "trigger_ocr",
  "success": true,
  "message": "Document queued for TruthOCR processing"
}
```

### 2. OCR Status Polling

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/status`

**Response**:
```json
{
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "ocr_status": "ocr_running",
  "current_stage": "ocr",
  "started_at": "2026-12-08T10:00:00Z",
  "estimated_completion": "2026-12-08T10:05:00Z"
}
```

**Status Values**:
- `not_started` - No OCR job created
- `queued` - Job queued, waiting for worker
- `preparing` - Eligibility checks, setup
- `ocr_running` - OCR extraction in progress
- `text_ready` - Text extracted, classifying
- `classifying` - Document classification
- `extracting` - Structured extraction
- `validating` - Validation rules running
- `review_required` - Human review needed
- `completed` - Fully processed
- `failed` - Processing failed

### 3. Extraction Results Retrieval

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/extraction`

**Response**:
```json
{
  "extraction_id": "uuid",
  "schema_name": "invoice_v1",
  "schema_version": "1.0.0",
  "extraction_data": {
    "invoice_number": "INV-2026-0042",
    "invoice_date": "2026-01-15",
    "supplier_name": "Acme Industrial Supplies LLC",
    "customer_name": "InvoiceTruth Operations Inc",
    "currency": "USD",
    "line_items": [
      {"description": "Widget Alpha", "quantity": "2", "unit_price": "50.00", "line_total": "100.00"}
    ],
    "subtotal": "125.00",
    "tax_amount": "12.50",
    "total": "137.50"
  },
  "extraction_method": "deterministic",
  "provider": "rule_based",
  "status": "review_required",
  "validation_summary": {"error": 1, "warning": 0, "info": 0},
  "created_at": "2026-12-08T10:00:00Z"
}
```

### 4. Classification Results

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/classification`

**Response**:
```json
{
  "classification_id": "uuid",
  "document_id": "uuid",
  "ocr_job_id": "uuid",
  "predicted_type": "purchase_invoice",
  "predicted_confidence": 0.92,
  "predicted_signals": {
    "matched_signals": ["purchase_invoice_header", "po_number_label"],
    "candidate_scores": {"purchase_invoice": 0.92, "sales_invoice": 0.45}
  },
  "corrected_type": null,
  "review_status": "unreviewed",
  "provider": "rule_based",
  "created_at": "2026-12-08T10:00:00Z"
}
```

### 5. Validation Findings

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/validation`

**Response**:
```json
{
  "items": [
    {
      "rule_code": "invoice.total_matches_subtotal_plus_tax",
      "severity": "error",
      "message": "Total (150.00) != subtotal (125.00) + tax (12.50) = 137.50",
      "expected": "137.50",
      "actual": "150.00",
      "field_references": ["subtotal", "tax_amount", "total"]
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### 6. OCR Text Viewer

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/text?limit=50&offset=0`

**Response**:
```json
{
  "items": [
    {
      "page_number": 1,
      "text_content": "INVOICE INV-2026-0042\nSupplier: Acme Industrial Supplies LLC\nCustomer: InvoiceTruth Operations Inc\n...",
      "extraction_method": "embedded",
      "provider": "pdf_text",
      "confidence": null,
      "bbox_data": null,
      "language": "en",
      "character_count": 1250,
      "created_at": "2026-12-08T10:00:00Z"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### 7. OCR Job Detail

**Endpoint**: `GET /api/v1/entitylink/documents/{document_id}/ocr/job/{job_id}`

**Response**:
```json
{
  "job": {
    "id": "uuid",
    "document_id": "uuid",
    "status": "completed",
    "current_stage": null,
    "schema_version": "1",
    "correlation_id": "corr-dh-001",
    "error_class": null,
    "error_detail": null,
    "started_at": "2026-12-08T10:00:00Z",
    "completed_at": "2026-12-08T10:02:30Z",
    "created_at": "2026-12-08T10:00:00Z",
    "updated_at": "2026-12-08T10:02:30Z"
  },
  "attempts": [
    {
      "id": "uuid",
      "ocr_job_id": "uuid",
      "attempt_number": 1,
      "stage": "preparing",
      "provider": "rule_based",
      "status": "completed",
      "started_at": "2026-12-08T10:00:00Z",
      "completed_at": "2026-12-08T10:00:05Z",
      "error_class": null,
      "error_detail": null,
      "provider_metadata": {},
      "created_at": "2026-12-08T10:00:00Z"
    }
  ],
  "extracted_text": {...},
  "classification": {...},
  "extraction": {...},
  "validation_findings": {...}
}
```

### 8. Reprocessing
```
POST /api/v1/entitylink/documents/{document_id}/ocr/reprocess
```
```json
{
  "idempotency_key": "reprocess-001",
  "correlation_id": "corr-reprocess-001",
  "reason": "correction_made"
}
```

### 9. Cancel Processing
```
POST /api/v1/entitylink/documents/{document_id}/ocr/cancel
```

---

## DocumentHub UI Integration

### Document Detail Page Integration

```tsx
// DocumentHubPage.tsx - Document detail view
interface DocumentRecord {
  id: string;
  original_filename: string;
  security_scan_status: "quarantined" | "clean" | "rejected" | "unavailable";
  content_type: string;
  file_size_bytes: number;
  category: string | null;
  lifecycle_status: string;
  processing_status: string | null;
  created_at: string;
}

// In DocumentDetailPage.tsx
const DocumentDetailPage = () => {
  const { documentId, orgSlug } = useParams();
  const [document, setDocument] = useState<DocumentRecord | null>(null);
  const [processing, setProcessing] = useState(false);
  
  const handleProcessOCR = async () => {
    setProcessing(true);
    try {
      const response = await fetch(`/api/v1/entitylink/documents/${documentId}/ocr/process`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": readCsrfToken(),
          "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify({ force_reprocess: false }),
      });
      
      if (!response.ok) {
        throw new Error("Failed to start OCR processing");
      }
      
      const result = await response.json();
      // Navigate to OCR processing page
      navigate(`/t/${orgSlug}/documents/${documentId}/ocr`);
    } catch (error) {
      setError(error.message);
    } finally {
      setProcessing(false);
    }
  };
  
  return (
    <PageFrame>
      <div className="grid gap-6 lg:grid-cols-2">
        <section>
          <h2>Original file</h2>
          <dl>
            <dt>Security scan</dt>
            <dd className="capitalize">{document.security_scan_status}</dd>
            <dt>Processing</dt>
            <dd>{document.processing_status ?? "Not started"}</dd>
          </dl>
          
          {document.security_scan_status === "clean" && document.processing_status !== "completed" && (
            <div className="mt-5 flex gap-3">
              <button
                disabled={processing}
                onClick={handleProcessOCR}
                className="bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
              >
                {processing ? "Starting…" : "Process with TruthOCR"}
              </button>
              <a
                href={`/t/${orgSlug}/documents/${document.id}/ocr`}
                className="rounded border border-[var(--color-border)] px-4 py-2 text-sm"
              >
                View OCR Status
              </a>
            </div>
          )}
        </section>
    );
  };
```

### OCR Processing Page (`OCRProcessingPage.tsx`)

**Features**:
- Real-time status polling (2s interval)
- Stage progression visualization
- Timing information
- Attempt history with provider details
- Error details with retry/cancel actions
- Navigation to results (Text, Classification, Extraction, Validation)

### Extraction Review Page (`ExtractionReviewPage.tsx`)

**Features**:
- Validation summary (errors/warnings/info counts)
- Field-by-field review with inline correction
- Line items table
- Validation findings with severity
- Navigation to related views

### Classification Review Page (`ClassificationReviewPage.tsx`)

**Features**:
- System prediction with confidence
- Supporting signals display
- Human correction with dropdown
- Confirm/Reject/Correct actions
- Correction history

---

## Data Flow

### Document Upload → EntityLink Processing

```
1. User uploads document in DocumentHub
       │
       ▼
2. Document stored with security_scan_status = "quarantined"
       │
       ▼
3. ClamAV scans (async) → status = "clean" or "rejected"
       │
       ▼
4. User clicks "Process with TruthOCR" (only if clean)
       │
       ▼
3. POST /api/v1/entitylink/documents/{id}/process
       │
       ▼
4. Eligibility checks (tenant, permissions, scan status)
       │
       ▼
4. OCRJob created, status = "queued"
       │
       ▼
5. Worker picks up job → status = "preparing"
       │
       ▼
6. Eligibility re-check + job creation
       │
       ▼
6. Stage: "ocr_running" → OCR provider extracts text
       │
       ▼
7. Stage: "text_ready" → Classification
       │
       ▼
8. Stage: "classifying" → Document type prediction
       │
       ▼
9. Stage: "extracting" → Structured extraction
       │
       ▼
10. Stage: "validating" → Deterministic validation
       │
       ▼
11. Status: "review_required" or "completed"
       │
       ▼
12. DocumentHub UI reflects status
```

---

## Error Handling

### OCR Trigger Errors
| Error Code | HTTP | Description |
|------------|------|-------------|
| `document_unavailable` | 404 | Document not found or deleted |
| `permission_denied` | 403 | No `document.ocr` capability |
| `identity_provider_not_configured` | 503 | OCR not configured |
| `identity_provider_unavailable` | 503 | OCR service down |
| `scanner_unavailable` | 503 | ClamAV not available |
| `malware_detected` | 422 | Document rejected by scanner |
| `job_already_exists` | 409 | Idempotency key conflict |

### Processing Errors
| Stage | Error Handling |
|-------|----------------|
| Preparing | Retry with backoff |
| OCR | Retry with fallback provider |
| Classification | Retry, fallback to rule_based |
| Extraction | Retry, fallback to deterministic |
| Validation | Deterministic, no retry |

### Retry Policy
```python
RETRY_CONFIG = {
    "max_attempts": 3,
    "base_delay": 2,      # seconds
    "max_delay": 60,
    "exponential_base": 2,
    "retryable_errors": ["provider_timeout", "provider_unavailable", "rate_limit"]
}
```

---

## Event Publishing

### Downstream Events
```python
@dataclass(frozen=True)
class DownstreamEvent:
    event_type: str
    document_id: UUID
    organization_id: UUID
    payload: dict[str, Any]
    correlation_id: str
    timestamp: datetime
```

### Event Types
| Event | Trigger | Payload |
|-------|---------|---------|
| `entity.created` | New entity from match | `{entity_id, document_id}` |
| `extraction.completed` | Extraction done | `{extraction_id, status}` |
| `classification.confirmed` | Human confirms | `{classification_id, type}` |
| `extraction.field.corrected` | Field corrected | `{field_id, old, new}` |
| `entity.match.confirmed` | Match confirmed | `{candidate_id, entity_id}` |

### Outbox Pattern
Events written to `outbox_messages` table, published by background worker.

---

## Security

### Authorization
- All endpoints require authenticated session
- `document.ocr` capability for processing
- `extraction.correct` for review actions
- `document.read` for status/results

### Tenant Isolation
- All queries scoped by `organization_id`
- RLS policies enforce tenant isolation
- Cross-tenant access returns 403

### Data Protection
- No PII in logs
- Correlation IDs for tracing
- Audit events for all operations

---

## Performance

### Response Time Targets
| Endpoint | Target (p95) |
|----------|--------------|
| Trigger OCR | < 500ms |
| Status poll | < 100ms |
| Extraction retrieval | < 200ms |
| Classification | < 100ms |
| Validation | < 200ms |

### Polling Strategy
```typescript
// Recommended polling interval
const POLL_INTERVAL = 2000; // 2 seconds
const MAX_POLL_DURATION = 300000; // 5 minutes
```

---

## Testing

### Integration Tests
```python
def test_ocr_trigger_from_documenthub():
    integrator = create_documenthub_integrator(session, storage)
    result = integrator.trigger_ocr_from_documenthub(
        document_id=doc.id,
        organization_id=org_id,
        actor_user_id=user_id,
        idempotency_key="dh-trigger-001",
        correlation_id="corr-dh-001"
    )
    assert result.success is True
    assert result.ocr_job_id is not None
```

### Load Testing
```bash
# Simulate 100 concurrent OCR triggers
hey -n 100 -c 10 -m POST \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"idempotency_key":"load-test-{{.Count}}"}' \
  http://localhost:8000/api/v1/documents/{doc_id}/ocr/process
```

---

## Monitoring

### Key Metrics
| Metric | Alert Threshold |
|--------|-----------------|
| OCR trigger latency | > 1s |
| Job queue depth | > 100 |
| Worker utilization | > 90% |
| Processing failure rate | > 5% |
| Review queue size | > 50 |

### Dashboards
- **OCR Processing**: Job throughput, latency, success rate
- **Review Queue**: Size, age, reviewer workload
- **Quality**: Match accuracy, correction rate
- **Infrastructure**: DB connections, storage, worker health

---

## Rollback Procedure

### Failed OCR Job
```bash
# 1. Mark job as cancelled
UPDATE ocr_jobs SET status = 'cancelled' WHERE id = 'job-id';

# 2. If document was marked processing, revert
UPDATE documents SET processing_status = NULL WHERE id = 'doc-id';

# 3. Clean up partial extraction data
DELETE FROM extracted_texts WHERE ocr_job_id = 'job-id';
DELETE FROM structured_extractions WHERE ocr_job_id = 'job-id';
```

### Corrupted Extraction
```bash
# 1. Mark extraction as failed
UPDATE structured_extractions SET status = 'failed' WHERE id = 'extraction-id';

# 2. Trigger reprocessing
POST /api/v1/entitylink/documents/{doc_id}/ocr/reprocess
  {"idempotency_key": "reprocess-{uuid}", "reason": "corrupted_extraction"}
```

---

## Migration Notes

### Adding New Document Types
1. Add schema to `truthocr/extraction/schemas.py`
2. Add mapping in `DOCUMENT_TYPE_TO_SCHEMA`
3. Add validation rules in `validation.py`
4. Add classification patterns in `classification/engine.py`
5. Add extraction patterns in `extraction/engine.py`
6. Update DocumentHub UI document type dropdown

### Changing Extraction Schema
1. Create new schema version (e.g., `invoice_v2`)
2. Update `DOCUMENT_TYPE_TO_SCHEMA` mapping
3. Update extraction engine to use new schema
4. Add migration for existing extractions (if needed)
5. Update frontend field components
6. Update validation rules