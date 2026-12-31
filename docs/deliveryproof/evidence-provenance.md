# Evidence Provenance & Authenticity

## Overview

Evidence provenance tracks the complete chain of custody from original document through OCR extraction to evidence mapping and verification. Authenticity indicators provide metadata about evidence integrity — but do NOT prove real-world truth.

**Key Principle**: A checksum proves bytes match a recorded version; it does NOT prove the document's claims are true.

---

## Provenance Chain

```
DocumentHub (original bytes)
    ↓ [SHA-256 checksum]
Document record (storage_key, checksum_sha256)
    ↓ [OCR Job]
TruthOCR (extraction)
    ↓ [OCR Attempt]
Extracted text + Structured extraction
    ↓ [Classification]
DeliveryEvidence (classified, fields extracted)
    ↓ [Mapping]
EvidenceMapping (linked to delivery records)
    ↓ [Verification]
DeliveryVerification (findings, decisions)
```

---

## EvidenceProvenance Entity

### Core Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `delivery_evidence_id` | UUID | FK → delivery_evidence (unique) |
| `original_document_id` | UUID | FK → documents |
| `document_version` | Integer | Document version |
| `document_checksum_sha256` | String(64) | SHA-256 of original bytes |
| `document_uploaded_by_user_id` | UUID | Uploader (FK → users) |
| `document_uploaded_at` | DateTime | Upload timestamp |
| `ocr_job_id` | UUID | FK → ocr_jobs |
| `ocr_attempt_id` | UUID | FK → ocr_attempts |
| `ocr_provider` | String(64) | OCR provider name |
| `ocr_provider_version` | String(64) | Provider version |
| `extraction_timestamp` | DateTime | When extracted |
| `extraction_schema_version` | String(16) | Schema version |
| `evidence_checksum_sha256` | String(64) | Checksum of evidence JSON |
| `evidence_modified` | Boolean | Modified after extraction |
| `last_integrity_check_at` | DateTime | Last integrity check |
| `integrity_check_result` | String(32) | verified \| modified \| corrupted \| unavailable |
| `authenticity_indicators` | JSONB | Indicators object |
| `authenticity_score` | Numeric(3,2) | 0.0-1.0 indicator score |

### Document Provenance

```json
{
  "original_document_id": "uuid",
  "document_version": 1,
  "document_checksum_sha256": "a1b2c3d4...",
  "document_uploaded_by_user_id": "uuid",
  "document_uploaded_at": "2026-01-15T10:00:00Z",
  "storage_key": "org-123/documents/abc123.pdf",
  "storage_bucket": "invoicetruth-documents"
}
```

### OCR Provenance

```json
{
  "ocr_job_id": "uuid",
  "ocr_attempt_id": "uuid",
  "ocr_provider": "tesseract",
  "ocr_provider_version": "5.3.0",
  "extraction_timestamp": "2026-01-15T10:05:00Z",
  "extraction_schema_version": "1.2",
  "extraction_confidence": 0.92,
  "extraction_method": "tesseract",
  "extraction_revision": 1
}
```

### Evidence Integrity

```json
{
  "evidence_checksum_sha256": "e5f6g7h8...",
  "evidence_modified": false,
  "last_integrity_check_at": "2026-01-20T10:00:00Z",
  "integrity_check_result": "verified"
}
```

---

## Authenticity Indicators

### What They Are

Authenticity indicators are **metadata signals** that suggest evidence is genuine — NOT proof of truth.

```json
{
  "has_original_document": true,
  "checksum_verified": true,
  "signature_detected": false,
  "known_supplier_template": false,
  "source_system_verified": false,
  "extraction_consistent": true,
  "no_tampering_detected": true,
  "timestamp_consistent": true
}
```

### What They Are NOT

| Indicator | Does NOT Prove |
|-----------|----------------|
| `checksum_verified` | Document content is factually true |
| `signature_detected` | Signer identity or authorization |
| `known_supplier_template` | Supplier actually sent this document |
| `source_system_verified` | Carrier actually delivered |
| `gps_coordinates` | Physical location of delivery |
| `timestamp_consistent` | Event happened at that time |

### Authenticity Score

```python
def calculate_authenticity_score(indicators: dict) -> float:
    weights = {
        "has_original_document": 0.20,
        "checksum_verified": 0.20,
        "signature_detected": 0.10,
        "known_supplier_template": 0.15,
        "source_system_verified": 0.15,
        "extraction_consistent": 0.10,
        "no_tampering_detected": 0.10,
    }
    
    score = sum(
        weights.get(k, 0) * (1.0 if v else 0.0)
        for k, v in indicators.items()
        if k in weights
    )
    
    return round(score, 2)
```

---

## Integrity Verification

### Checksum Verification

```python
def verify_evidence_integrity(evidence_id: UUID) -> IntegrityResult:
    provenance = get_evidence_provenance(evidence_id)
    evidence = get_delivery_evidence(evidence_id)
    
    # 1. Verify document checksum
    document = document_repository.get(provenance.original_document_id)
    current_doc_checksum = calculate_sha256(document.get_bytes())
    doc_verified = current_doc_checksum == provenance.document_checksum_sha256
    
    # 2. Verify evidence checksum
    evidence_json = serialize_evidence(evidence)
    current_evidence_checksum = calculate_sha256(evidence_json.encode())
    evidence_verified = current_evidence_checksum == provenance.evidence_checksum_sha256
    
    # 3. Check for modifications
    modified = provenance.evidence_modified or not (doc_verified and evidence_verified)
    
    # 4. Determine result
    if not doc_verified:
        result = "corrupted"
    elif not evidence_verified:
        result = "modified"
    else:
        result = "verified"
    
    # 5. Update provenance
    provenance.last_integrity_check_at = datetime.now(timezone.utc)
    provenance.integrity_check_result = result
    provenance.evidence_modified = modified
    
    return IntegrityResult(
        document_verified=doc_verified,
        evidence_verified=evidence_verified,
        result=result,
        checked_at=datetime.now(timezone.utc)
    )
```

### Scheduled Integrity Checks

```python
# Daily integrity check for recent evidence
def scheduled_integrity_check():
    recent_evidence = get_evidence_since(days=30)
    for evidence in recent_evidence:
        verify_evidence_integrity(evidence.id)

# Weekly full integrity check
def weekly_full_integrity_check():
    all_evidence = get_all_evidence()
    for evidence in all_evidence:
        verify_evidence_integrity(evidence.id)
```

---

## Evidence Modification Tracking

### When Evidence is Modified

```python
def update_evidence(evidence_id: UUID, updates: dict, user_id: UUID) -> DeliveryEvidence:
    evidence = get_delivery_evidence(evidence_id)
    
    # Apply updates
    for key, value in updates.items():
        setattr(evidence, key, value)
    
    # Mark as modified
    evidence.updated_at = datetime.now(timezone.utc)
    evidence.evidence_modified = True
    
    # Recalculate evidence checksum
    evidence_json = serialize_evidence(evidence)
    provenance = get_evidence_provenance(evidence_id)
    provenance.evidence_checksum_sha256 = calculate_sha256(evidence_json.encode())
    provenance.evidence_modified = True
    provenance.last_integrity_check_at = datetime.now(timezone.utc)
    provenance.integrity_check_result = "modified"
    
    # Audit trail
    audit = DeliveryAuditEvent(
        event_type="evidence_modified",
        actor_user_id=user_id,
        organization_id=evidence.organization_id,
        entity_type="delivery_evidence",
        entity_id=evidence_id,
        previous_values={"status": "unmodified"},
        new_values={"status": "modified", "updates": updates},
        outcome="success",
    )
    
    return evidence
```

### Modification Reasons

| Reason | Description | Requires Re-verification |
|--------|-------------|--------------------------|
| `classification_corrected` | Type changed after review | Yes |
| `field_corrected` | Extracted field value corrected | Yes |
| `mapping_added` | New evidence mapping | No |
| `mapping_removed` | Incorrect mapping removed | No |
| `status_changed` | Evidence status updated | No |
| `re_extraction` | Re-extracted from document | Yes (new revision) |

---

## Document Versioning

### DocumentHub Versioning

```python
class DocumentVersion:
    document_id: UUID
    version: int
    checksum_sha256: str
    uploaded_by: UUID
    uploaded_at: DateTime
    changes: str  # Description of changes
    
    # Immutable - new version = new record
```

### Evidence Versioning

```python
# Evidence tracks extraction_revision
extraction_revision: int = 1

# On re-extraction:
def re_extract_evidence(evidence_id: UUID) -> DeliveryEvidence:
    evidence = get_delivery_evidence(evidence_id)
    
    # Trigger new OCR
    ocr_job = trigger_ocr(evidence.document_id)
    extraction = wait_for_extraction(ocr_job.id)
    
    # Create new evidence revision
    new_evidence = DeliveryEvidence(
        ...copy from evidence...,
        extraction_revision=evidence.extraction_revision + 1,
        extraction_method=extraction.method,
        extraction_confidence=extraction.confidence,
        ocr_job_id=ocr_job.id,
        status="extracted",
        created_at=datetime.now(timezone.utc),
    )
    
    # Link old revision
    provenance = get_evidence_provenance(evidence_id)
    provenance.evidence_modified = True
    
    return new_evidence
```

---

## Authenticity Limitations Documentation

### Required UI Disclosures

Every evidence display MUST include:

```
⚠️ AUTHENTICITY NOTICE
This evidence has an authenticity score of 0.75/1.00 based on:
✅ Original document verified
✅ Checksum verified
⚠️ Signature NOT detected
⚠️ Supplier template NOT recognized
⚠️ Source system NOT verified

This score indicates evidence integrity, NOT factual truth.
A high score means the document hasn't been tampered with;
it does NOT prove the delivery actually occurred.
```

### Audit Trail for Authenticity

```python
def record_authenticity_assessment(evidence_id: UUID, assessment: dict, user_id: UUID):
    audit = DeliveryAuditEvent(
        event_type="authenticity_assessed",
        actor_user_id=user_id,
        organization_id=get_evidence(evidence_id).organization_id,
        entity_type="delivery_evidence",
        entity_id=evidence_id,
        new_values={
            "authenticity_score": assessment["score"],
            "indicators": assessment["indicators"],
            "assessor_notes": assessment.get("notes"),
        },
        outcome="success",
    )
```

---

## Retention & Archival

### Retention Policy

| Data Type | Retention | Archival |
|-----------|-----------|----------|
| Original documents | 10 years | Cold storage after 2 years |
| OCR extractions | 7 years | Compressed after 1 year |
| Evidence records | 7 years | Compressed after 1 year |
| Provenance records | 10 years | Never delete |
| Integrity check logs | 3 years | Compressed |

### Archival Process

```python
def archive_old_evidence():
    # Move to cold storage
    old_evidence = get_evidence_older_than(years=2)
    for evidence in old_evidence:
        # Compress original document
        document = document_repository.get(evidence.document_id)
        compressed = compress_document(document)
        move_to_cold_storage(compressed)
        
        # Update provenance
        provenance = get_evidence_provenance(evidence.id)
        provenance.authenticity_indicators["archived"] = True
        provenance.authenticity_indicators["archive_date"] = datetime.now(timezone.utc).isoformat()
```

---

## API Contracts

### Get Evidence Provenance

```http
GET /api/v1/delivery/evidence/{id}/provenance
```

**Response:**
```json
{
  "data": {
    "delivery_evidence_id": "uuid",
    "document_provenance": {
      "original_document_id": "uuid",
      "document_version": 1,
      "document_checksum_sha256": "a1b2c3d4...",
      "document_uploaded_by_user_id": "uuid",
      "document_uploaded_at": "2026-01-15T10:00:00Z"
    },
    "ocr_provenance": {
      "ocr_job_id": "uuid",
      "ocr_attempt_id": "uuid",
      "ocr_provider": "tesseract",
      "ocr_provider_version": "5.3.0",
      "extraction_timestamp": "2026-01-15T10:05:00Z",
      "extraction_schema_version": "1.2",
      "extraction_confidence": 0.92,
      "extraction_method": "tesseract"
    },
    "integrity": {
      "evidence_checksum_sha256": "e5f6g7h8...",
      "evidence_modified": false,
      "last_integrity_check_at": "2026-01-20T10:00:00Z",
      "integrity_check_result": "verified"
    },
    "authenticity": {
      "indicators": {
        "has_original_document": true,
        "checksum_verified": true,
        "signature_detected": false,
        "known_supplier_template": false,
        "source_system_verified": false
      },
      "authenticity_score": 0.65
    }
  }
}
```

### Verify Integrity

```http
POST /api/v1/delivery/evidence/{id}/verify-integrity
```

### Get Integrity History

```http
GET /api/v1/delivery/evidence/{id}/integrity-history
```

---

## UI: Provenance Viewer

### Provenance Panel
- Document chain: Upload → OCR → Classification → Mapping
- Integrity status with last check timestamp
- Authenticity score with indicator breakdown
- Modification history
- Integrity check schedule

### Authenticity Badge
```
Authenticity: 0.65/1.00 ⚠️
├── ✅ Original document verified
├── ✅ Checksum verified
├── ❌ Signature NOT detected
├── ❌ Supplier template NOT recognized
├── ❌ Source system NOT verified
└── ℹ️ This indicates integrity, NOT factual truth
```

---

## Testing Scenarios

1. **Fresh evidence**: All checksums match → verified
2. **Modified evidence**: Field corrected → modified flag, new checksum
3. **Re-extracted evidence**: New revision, old preserved → new integrity chain
3. **Corrupted document**: Document checksum mismatch → corrupted
4. **Tampered evidence**: Evidence checksum mismatch → modified
5. **Archived evidence**: Moved to cold storage → authenticity indicator updated
6. **Integrity check schedule**: Daily for recent, weekly for all
7. **Authenticity UI**: Score displayed with clear disclaimer
8. **Audit trail**: All modifications and assessments logged
9. **Re-verification**: Manual trigger re-checks integrity
10. **Cross-reference**: Provenance linked to audit events