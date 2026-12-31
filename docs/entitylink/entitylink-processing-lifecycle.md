# EntityLink Processing Lifecycle

## Overview

This document describes the complete processing lifecycle of a document through the EntityLink entity resolution system, from document upload to final entity resolution.

## Lifecycle Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    ENTITYLINK PROCESSING LIFECYCLE                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  UPLOAD          ELIGIBILITY         INGESTION        NORMALIZATION        │
│  ┌─────────┐    ┌─────────────┐    ┌─────────────┐    ┌───────────────┐   │
│  │ Document│───►│  Checks:    │───►│  Create     │───►│  Normalize:   │   │
│  │ Upload  │    │ • Scan OK   │    │ Candidates  │    │ • Name        │   │
│  │         │    │ • Permissions│   │ • Supplier  │    │ • Address     │   │
│  └─────────┘    │ • Idempotency│    │ • Customer  │    │ • Phone/Email │   │
│                 │ • Format OK  │    │ • Other     │    │ • Tax ID      │   │
│                 └──────────────┘    └─────────────┘    └───────┬───────┘   │
│                                                                   │          │
│                                              MATCHING            ▼          │
│                                              ┌───────────────────────────┐   │
│                                              │      MATCHING ENGINE      │   │
│                                              │                           │   │
│                                              │  1. Exact ID Match        │   │
│                                              │  2. Name Similarity       │   │
│                                              │  3. Address/Contact Match │   │
│                                              │  4. Composite Scoring     │   │
│                                              │  5. Categorization        │   │
│                                              └──────────────┬────────────┘   │
│                                                             │               │
│                                          REVIEW          ▼               │
│                                              ┌───────────────────────────┐   │
│                                              │    REVIEW WORKSPACE       │   │
│                                              │                           │   │
│                                              │  • Match Explanation      │   │
│                                              │  • Side-by-Side Compare   │   │
│                                              │  • Actions:               │   │
│                                              │    Confirm / Reject       │   │
│                                              │    Link Existing          │   │
│                                              │    Create New             │   │
│                                              └──────────────┬────────────┘   │
│                                                             │               │
│                                              RESOLUTION        ▼            │
│                                              ┌───────────────────────────┐   │
│                                              │      RESOLUTION           │   │
│                                              │                           │   │
│                                              │  • Entity Created/Linked  │   │
│                                              │  • Audit Events           │   │
│                                              │  • Downstream Events      │   │
│                                              │  • EntityLink Job Complete│   │
│                                              └───────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Stage 1: Document Upload & Security Scan

### Document Upload Flow
```
User Upload
     │
     ▼
Document Created (status: pending_upload)
     │
     ▼
File Written to Object Storage
     │
     ▼
Security Scan (ClamAV) - Async
     │
     ├─ Clean ──────────► security_scan_status = "clean"
     │
     ├─ Infected ───────► security_scan_status = "rejected"
     │                      │
     │                      ▼
     │               Document quarantined
     │                      │
     │                      ▼
     │               Download/Processing blocked
     │
     ├─ Timeout/Error ───► security_scan_status = "unavailable"
     │                      │
     │                      ▼
     │               Document quarantined
     │
     ▼
Document Ready for Processing (if clean)
```

### Document States
| State | Description | Next Action |
|-------|-------------|-------------|
| `pending_upload` | Upload initiated | Wait for upload complete |
| `uploading` | File being written | Wait for completion |
| `uploaded` | File stored, awaiting scan | Scan triggered |
| `processing` | OCR/Extraction in progress | Wait for completion |
| `ready` | Processing complete, clean scan | Available for use |
| `archived` | Document archived | Restore if needed |
| `deleted` | Soft deleted | Purge per retention policy |

### Security Scan Status
| Status | Meaning | Processing Allowed |
|--------|---------|-------------------|
| `quarantined` | Awaiting scan / scan failed | No |
| `clean` | Scan passed, no threats | Yes |
| `rejected` | Malware/threat detected | No (quarantined) |
| `unavailable` | Scanner down/timeout | No (retry later) |

---

## Stage 2: Eligibility & Preflight

### Eligibility Checks (Before Processing)

```python
def check_document_eligibility(document, actor_user_id, organization_id):
    checks = [
        # 1. Document exists and accessible
        ("document_exists", document is not None),
        
        # 2. Document not deleted
        ("not_deleted", not document.is_deleted),
        
        # 3. Tenant ownership
        ("tenant_match", document.organization_id == organization_id),
        
        # 4. User authorization
        ("user_authorized", auth.has_capability(actor_user_id, organization_id, "document.ocr")),
        
        # 5. Lifecycle status allows processing
        ("lifecycle_ok", document.lifecycle_status in ("uploaded", "ready")),
        
        # 6. Security scan clean
        ("scan_clean", document.security_scan_status == "clean"),
        
        # 6. File type supported
        ("format_supported", document.content_type in SUPPORTED_TYPES),
        
        # 7. File size within limits
        ("size_ok", document.file_size_bytes <= MAX_FILE_SIZE),
        
        # 8. Storage accessible
        ("storage_ok", storage.head_object(document.storage_bucket, document.storage_key)),
        
        # 9. No duplicate processing (idempotency)
        ("no_active_job", not has_active_ocr_job(document.id)),
    ]
    
    return all(check[1] for check in checks)
```

### Idempotency Handling
```python
def check_idempotency(idempotency_key, organization_id, document_id):
    existing_job = db.execute(
        select(OCRJob).where(
            OCRJob.organization_id == organization_id,
            OCRJob.document_id == document_id,
            OCRJob.idempotency_key == idempotency_key,
        ).order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()
    
    if existing_job:
        if force_reprocess:
            # Reset existing job for reprocessing
            existing_job.status = "queued"
            existing_job.current_stage = None
            existing_job.error_class = None
            existing_job.error_detail = None
            return existing_job, False  # Not new
        else:
            raise JobAlreadyExistsError(document_id, existing_job.id)
    
    return None, True  # New job needed
```

---

## Stage 3: Job Creation & Queue

### OCR Job Creation
```python
job = OCRJob(
    id=new_id(),
    document_id=document_id,
    organization_id=organization_id,
    idempotency_key=idempotency_key,
    status="queued",
    schema_version="1",
    correlation_id=correlation_id,
    initiated_by_user_id=actor_user_id,
)
db.add(job)
db.flush()

# Enqueue first stage
enqueue_job(
    session=db,
    job_type="entitylink.prepare",
    payload={
        "ocr_job_id": str(job.id),
        "document_id": str(document_id),
        "organization_id": str(organization_id),
        "stage": "prepare",
    },
    correlation_id=correlation_id,
    idempotency_key=f"prepare-{job.id}",
)
```

### Job Lifecycle States
| Status | Description | Transitions To |
|--------|-------------|----------------|
| `queued` | Job created, awaiting worker | `preparing`, `failed` |
| `preparing` | Eligibility checks, setup | `ocr_running`, `failed` |
| `ocr_running` | OCR extraction in progress | `text_ready`, `failed` |
| `text_ready` | OCR complete, text extracted | `classifying`, `failed` |
| `classifying` | Document classification | `extracting`, `failed` |
| `extracting` | Structured extraction | `validating`, `failed` |
| `validating` | Validation rules running | `review_required`, `completed`, `failed` |
| `review_required` | Awaiting human review | `completed` (after review) |
| `completed` | Successfully processed | (terminal) |
| `failed` | Processing failed | `cancelled` (if retried) |
| `cancelled` | User cancelled | (terminal) |

### Job Retry Logic
```python
def can_retry_job(status: str) -> bool:
    return status in ("failed", "completed")  # Allow reprocessing completed

def get_retry_delay(attempt: int) -> int:
    return min(2 ** attempt * 30, 300)  # 30s, 60s, 120s, max 300s
```

---

## Stage 4: Document Ingestion

### Identity Candidate Creation
```python
def ingest_identity_candidates(extraction, document_id, organization_id):
    candidates = []
    
    # Define role fields per schema
    role_fields = {
        "invoice_v1": [
            ("supplier", "supplier_name", "supplier_address", "supplier_tax_id"),
            ("customer", "customer_name", "customer_address", "customer_tax_id"),
        ],
        "purchase_order_v1": [
            ("supplier", "supplier_name", "supplier_address", "supplier_tax_id"),
            ("customer", "buyer_name", "buyer_address", "buyer_tax_id"),
        ],
        # ... other schemas
    }
    
    for role_name, name_field, addr_field, tax_field, reg_field in role_fields.get(schema_name, []):
        raw_name = extraction_data.get(name_field)
        if not raw_name:
            continue
        
        # Normalize all identity data
        normalized = normalize_entity_data(
            legal_name=raw_name,
            addresses=[extraction_data.get(addr_field)],
            tax_ids=[{"type": "tax_id", "value": extraction_data.get(tax_field)}],
            identifiers=[{"type": "registration", "value": extraction_data.get(reg_field)}],
        )
        
        candidate = IdentityCandidate(
            organization_id=organization_id,
            document_id=document_id,
            structured_extraction_id=extraction.id,
            extraction_revision=extraction.revision,
            candidate_role=role_name,
            raw_name=raw_name,
            normalized_name=normalized.legal_name.normalized,
            raw_address=extraction_data.get(addr_field),
            normalized_address=normalized.addresses[0].normalized_full if normalized.addresses else None,
            raw_tax_id=extraction_data.get(tax_field),
            normalized_tax_id=normalized.tax_ids[0].normalized if normalized.tax_ids else None,
            # Provenance
            source_page=field_provenance.get(name_field, {}).get("source_page"),
            source_bbox=field_provenance.get(name_field, {}).get("source_bbox"),
            source_snippet=field_provenance.get(name_field, {}).get("source_snippet"),
            extraction_confidence=field_provenance.get(name_field, {}).get("confidence"),
        )
        candidates.append(candidate)
    
    db.add_all(candidates)
    return candidates
```

---

## Stage 5: Normalization Pipeline

### Normalization Flow
```
Raw Candidate Data
       │
       ▼
┌─────────────────────────────────────┐
│        NORMALIZATION ENGINE         │
├─────────────────────────────────────┤
│  1. Business Name Normalization     │
│     • Case normalization            │
│     • Legal suffix extraction       │
│     • Abbreviation expansion        │
│     • Punctuation removal           │
├─────────────────────────────────────┤
│  2. Address Normalization           │
│     • Component parsing             │
│     • State/province normalization  │
│     • Postal code formatting        │
│     • Country code standardization  │
├─────────────────────────────────────┤
│  3. Phone Normalization             │
│     • E.164 format (E.164)          │
│     • Extension extraction          │
│     • Country code detection        │
├─────────────────────────────────────┤
│  4. Email Normalization             │
│     • Lowercase, trim               │
│     • Domain validation             │
│     • Local part normalization      │
├─────────────────────────────────────┤
│  5. Tax ID Normalization            │
│     • Jurisdiction-specific format  │
│     • Separator removal             │
│     • Checksum validation           │
├─────────────────────────────────────┤
│  6. Identifier Normalization        │
│     • DUNS, LEI, GLN, etc.          │
│     • Format validation             │
└─────────────────────────────────────┘
       │
       ▼
Normalized Candidate (ready for matching)
```

### Normalization Output
```python
@dataclass
class NormalizationResult:
    legal_name: BusinessNameNormalizationResult | None
    aliases: list[BusinessNameNormalizationResult]
    addresses: list[AddressNormalizationResult]
    phones: list[PhoneNormalizationResult]
    emails: list[EmailNormalizationResult]
    tax_ids: list[TaxIdNormalizationResult]
    identifiers: list[IdentifierNormalizationResult]
    overall_confidence: float
    warnings: list[str]
```

---

## Stage 6: Matching Engine

### Matching Pipeline
```
Identity Candidate
        │
        ▼
┌─────────────────────────────────────┐
│       CANDIDATE GENERATION          │
│  (Tenant-scoped search index)       │
│  • Exact ID match                   │
│  • Name prefix match                │
│  • Alias match                      │
│  • Address match                    │
│  • Contact match                    │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│       EXACT IDENTIFIER MATCH        │
│  • Validated tax IDs (score: 1.0)   │
│  • Unvalidated tax IDs (0.9)        │
│  • Registration numbers             │
│  • External system IDs              │
│  • Conflicts → CONFLICT category    │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│       NAME SIMILARITY               │
│  • Token Jaccard (0.3)              │
│  • Token Overlap (0.2)              │
│  • Jaro-Winkler (0.3)               │
│  • Token Set Ratio (0.2)            │
│  • Legal suffix matching            │
│  • Abbreviation expansion           │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│       ADDRESS/CONTACT MATCH         │
│  • Address components               │
│  • Phone/E-mail matching            │
│  • Shared building detection        │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│       COMPOSITE SCORING             │
│  Score = 0.40×ID + 0.25×Name +      │
│          0.20×Address + 0.15×Contact│
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│         CATEGORIZATION              │
│  HIGH (≥0.85)   → AUTO_MATCH        │
│  MEDIUM (0.65-0.84) → REVIEW        │
│  LOW (0.40-0.64) → REVIEW           │
│  CONFLICT       → REVIEW            │
│  NO_MATCH (<0.40) → CREATE_NEW      │
└─────────────────────────────────────┘
```

### Match Categories
| Category | Score Range | Action |
|----------|-------------|--------|
| `high_confidence` | ≥ 0.85 | Auto-match (configurable) |
| `medium_confidence` | 0.65-0.84 | Human review required |
| `low_confidence` | 0.40-0.64 | Human review required |
| `conflicting` | Any conflict | Manual resolution required |
| `no_match` | < 0.40 | Create new entity |

---

## Stage 7: Human Review

### Review Queue
```python
# Candidate status determines queue placement
match_status_priority = {
    "conflict": 1,           # Highest priority
    "low_confidence": 2,
    "medium_confidence": 3,
    "high_confidence": 4,    # Auto-match but reviewable
    "no_match": 5,           # Create new entity
}
```

### Review Actions
| Action | API Endpoint | Effect |
|--------|--------------|--------|
| **Confirm** | `POST /match-decisions` action=confirm | Link candidate → entity, mark reviewed |
| **Reject** | `POST /match-decisions` action=reject | Mark candidate `no_match` |
| **Mark Uncertain** | `POST /match-decisions` action=mark_uncertain | Flag for senior review |
| **Link Existing** | `POST /match-decisions` action=link_existing | Link to reviewer-chosen entity |
| **Create New** | `POST /match-decisions` action=create_new | Create new entity from candidate |

### Field-Level Review
```python
# Field correction
PATCH /entities/{doc_id}/ocr/extraction/fields/{field_id}/correct
{"corrected_value": "150.00", "note": "Decimal point missing"}

# Field confirmation
POST /fields/{field_id}/confirm {"note": "Verified against source"}

# Field rejection
POST /fields/{field_id}/reject {"note": "Field not in document"}

# Mark unreadable
POST /fields/{field_id}/unreadable {"note": "OCR unreadable"}
```

### Classification Review
```python
# Correct classification
POST /classification/correct {"corrected_type": "purchase_invoice", "note": "PO number present"}

# Confirm classification
POST /classification/confirm {"note": "Prediction correct"}

# Reject classification
POST /classification/reject {"note": "Document type unclear"}
```

---

## Stage 8: Resolution & Completion

### Auto-Match Resolution
```python
def resolve_auto_match(candidate, entity):
    # Link candidate to entity
    candidate.match_status = "matched"
    candidate.matched_entity_id = entity.id
    
    # Update entity with new data
    entity.aliases = merge_aliases(entity.aliases, candidate.normalized_name)
    entity.identifiers = merge_identifiers(entity.identifiers, candidate.normalized_tax_id)
    
    # Create audit event
    create_audit_event(
        entity_id=entity.id,
        event_type="entity.match.confirmed",
        outcome="success",
        actor_user_id=system_user_id,
        correlation_id=correlation_id,
    )
```

### Manual Resolution
```python
# Confirm match
def confirm_match(candidate_id, reviewer_id, note):
    candidate.match_status = "matched"
    candidate.matched_entity_id = proposed_entity_id
    create_review_decision(candidate_id, "confirm", reviewer_id, note)

# Reject match
def reject_match(candidate_id, reviewer_id, note):
    candidate.match_status = "no_match"
    create_review_decision(candidate_id, "reject", reviewer_id, note)

# Link to existing entity
def link_existing(candidate_id, target_entity_id, reviewer_id, note):
    candidate.match_status = "matched"
    candidate.matched_entity_id = target_entity_id
    create_review_decision(candidate_id, "link_existing", reviewer_id, note)

# Create new entity
def create_new_entity(candidate_id, reviewer_id, entity_data, note):
    new_entity = create_entity_from_candidate(candidate, entity_data)
    candidate.match_status = "matched"
    candidate.matched_entity_id = new_entity.id
    create_review_decision(candidate_id, "create_new", reviewer_id, note)
```

### Completion
```python
def complete_job(job):
    job.status = "completed"
    job.completed_at = datetime.now(UTC)
    job.current_stage = None
    
    # Update document status
    document = get_document(job.document_id)
    document.processing_status = "completed"
    document.lifecycle_status = "ready"
    
    # Emit downstream events
    emit_downstream_events(document, job)
```

---

## Error Handling & Retry

### Error Classification
| Error Class | Retryable | Action |
|-------------|-----------|--------|
| `ProviderTimeout` | Yes | Retry with backoff |
| `ProviderRateLimit` | Yes | Wait, retry |
| `ProviderUnavailable` | Yes | Retry with backoff |
| `ProviderConfiguration` | No | Alert ops, manual fix |
| `DocumentNotEligible` | No | Fix eligibility, reprocess |
| `InvalidJobState` | No | Fix job state, reprocess |
| `StorageError` | Yes | Retry |
| `ValidationError` | No | Human review required |

### Dead Letter Handling
```python
def move_to_dead_letter(job, error):
    dead_letter = DeadLetterJob(
        job_id=job.id,
        job_type=job.job_type,
        payload=job.payload,
        error_class=type(error).__name__,
        reason=str(error),
    )
    db.add(dead_letter)
    job.status = "failed"
    db.commit()
```

### Reprocessing
```python
def trigger_reprocessing(document_id, reason, idempotency_key):
    job = get_latest_job(document_id)
    
    if not can_retry_job(job.status):
        raise InvalidJobStateError(job.id, job.status, ["failed", "completed"])
    
    # Reset job
    job.status = "queued"
    job.current_stage = None
    job.error_class = None
    job.error_detail = None
    job.started_at = None
    job.completed_at = None
    job.correlation_id = new_correlation_id()
    job.idempotency_key = idempotency_key
    
    # Enqueue preparation stage
    enqueue_job("entitylink.prepare", payload={...}, idempotency_key=f"prepare-{job.id}")
```

---

## Monitoring & Observability

### Key Metrics
| Metric | Type | Description |
|--------|------|-------------|
| `entitylink_jobs_total` | Counter | Jobs by status |
| `entitylink_job_duration_seconds` | Histogram | End-to-end latency |
| `entitylink_match_decisions_total` | Counter | Decisions by action |
| `entitylink_match_score` | Histogram | Composite scores |
| `entitylink_candidate_generation_duration` | Histogram | Candidate gen latency |
| `entitylink_provider_errors_total` | Counter | Provider errors |

### Health Checks
```python
# /readyz checks
async def readiness_check():
    checks = {
        "database": await check_db(),
        "storage": await check_storage(),
        "queue": await check_queue(),
        "providers": await check_providers(),
    }
    return all(checks.values())
```

### Alerting Rules
| Alert | Condition | Severity |
|-------|-----------|----------|
| Job queue depth > 100 | > 5 min | Warning |
| Job failure rate > 10% | 5 min | Critical |
| Worker count = 0 | 1 min | Critical |
| Review queue > 50 | 15 min | Warning |
| OCR provider unavailable | 1 min | Critical |

---

## Data Retention

| Data Type | Retention | Disposal |
|-----------|-----------|----------|
| OCR Jobs | 2 years | Archive |
| Identity Candidates | 1 year | Hard delete |
| Match Candidates | 2 years | Archive |
| Match Decisions | 7 years | Archive (compliance) |
| Review Decisions | 7 years | Archive (compliance) |
| Merge/Split History | Indefinite | Never |
| Audit Events | 7 years | Archive (compliance) |
| OCR Artifacts | 30 days | Auto-delete |
| Extracted Text | 1 year | Archive |

---

## Disaster Recovery

### Backup Strategy
| Component | Frequency | Retention |
|-----------|-----------|-----------|
| PostgreSQL | Daily + WAL | 30 days |
| Object Storage | Cross-region replication | 90 days |
| Audit Events | Continuous | 7 years |

### Recovery Procedures
| Scenario | RTO | RPO | Procedure |
|----------|-----|-----|-----------|
| DB failure | 4 hours | 1 hour | Restore from backup + WAL replay |
| Storage failure | 2 hours | 0 | Cross-region replica |
| Worker failure | 5 min | 0 | Auto-restart + queue replay |
| Provider outage | N/A | 0 | Fallback provider / queue |

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-12-08 | Initial lifecycle documentation |