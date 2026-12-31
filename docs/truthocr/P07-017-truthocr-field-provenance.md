# TruthOCR Field-Level Provenance & Evidence Mapping

**Prompt:** P07-017 — Field-Level Provenance & Evidence Mapping  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the field-level provenance implementation for TruthOCR. Every extracted field maintains a complete chain of custody from source document to final value, enabling auditable traceability and human review.

---

## 2. Provenance Data Model

Each `FieldExtraction` record contains:

| Field | Purpose |
|-------|---------|
| `field_name` | Name from extraction schema |
| `raw_value` | Value as extracted (before normalization) |
| `normalized_value` | Normalized value (decimal string, ISO date, etc.) |
| `source_page` | Page number where field was found |
| `source_bbox` | Bounding box `{x, y, width, height}` in normalized coordinates |
| `source_snippet` | Surrounding text snippet for context |
| `extraction_method` | `llm`, `deterministic`, or `hybrid` |
| `provider` | Provider that extracted this field |
| `confidence` | Field-level confidence (0.0-1.0) |
| `validation_status` | `pending`, `valid`, `warning`, `invalid`, `requires_review` |
| `revision` | Revision number (increments on correction) |
| `corrected_value` | Human-corrected value (if any) |
| `corrected_by_user_id` | User who corrected |
| `corrected_at` | Correction timestamp |
| `correction_note` | Reviewer note |

---

## 3. Provenance Service

### 3.1 ProvenanceService

```python
from invoicetruth.truthocr.extraction import (
    ProvenanceService,
    get_field_provenance,
    get_extraction_provenance_summary,
    trace_field_to_source,
)

service = ProvenanceService(session)
```

### 3.2 Get Field Provenance

```python
provenance = service.get_field_provenance(
    field_extraction_id=field_id,
    organization_id=org_id,
    actor_user_id=user_id,
)

# Returns FieldProvenance with:
# - All field metadata
# - Source location (page, bbox, snippet)
# - Extraction details (method, provider, confidence)
# - Validation status
# - Full review decision history
```

### 3.3 Get Extraction Summary

```python
summary = service.get_extraction_provenance_summary(
    extraction_id=extraction_id,
    organization_id=org_id,
    actor_user_id=user_id,
)

# Returns ExtractionProvenanceSummary:
# - total_fields, fields_with_provenance, fields_with_bbox, fields_with_snippet
# - avg_confidence
# - validation_status_counts (valid/warning/invalid/requires_review)
```

### 3.4 Trace Field to Source

```python
trace = service.trace_field_to_source(
    field_extraction_id=field_id,
    organization_id=org_id,
    actor_user_id=user_id,
)

# Returns:
# {
#   "field_name": "total",
#   "raw_value": "3792.08",
#   "normalized_value": "3792.08",
#   "source": {"page": 1, "bounding_box": {...}, "text_snippet": "Total: $3,792.08"},
#   "extraction": {"method": "llm", "provider": "mock_extraction", "confidence": 0.95},
#   "validation": {"status": "valid", "revision": 1},
#   "corrections": [
#     {"action": "correct", "previous": "3792.08", "corrected": "3792.08", "by": "...", "at": "..."}
#   ]
# }
```

---

## 4. Review Decision Integration

Every correction creates a `ReviewDecision` record linked to the field:

```python
# When user corrects a field
decision = ReviewDecision(
    field_extraction_id=field_id,
    action="correct",
    previous_value="3792.08",
    corrected_value="3792.08",
    reviewer_user_id=user_id,
    note="Corrected to match subtotal + tax",
)
```

Provenance includes full decision history:
```python
provenance.review_decisions = [
    {
        "id": "uuid",
        "action": "correct",
        "previous_value": "3792.08",
        "corrected_value": "3792.08",
        "reviewer_user_id": "uuid",
        "note": "Corrected to match subtotal + tax",
        "created_at": "2026-12-03T10:30:00Z",
    },
    ...
]
```

---

## 5. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/extraction/provenance.py` | `ProvenanceService`, `FieldProvenance`, `ExtractionProvenanceSummary` |
| `backend/src/invoicetruth/truthocr/extraction/engine.py` | Stores provenance during extraction |
| `backend/src/invoicetruth/truthocr/extraction/__init__.py` | Exports provenance components |

---

## 6. Data Flow

```
Extraction Provider Result
         │
         ▼
ExtractionEngine.extract_fields()
         │
         ├── Creates StructuredExtraction
         │
         ├── For each field in result.extraction_data:
         │     ├── Gets provenance from result.field_provenance[field_name]
         │     ├── Creates FieldExtraction with:
         │     │     ├── raw_value, normalized_value
         │     │     ├── source_page, source_bbox, source_snippet
         │     │     ├── extraction_method, provider, confidence
         │     │     └── validation_status="pending", revision=1
         │     │
         │     └── Links to StructuredExtraction
         │
         └── Returns ExtractionOutput with field_provenance
```

---

## 7. Key Features

| Feature | Implementation |
|---------|----------------|
| **Immutable raw values** | `raw_value` never modified; corrections go to `corrected_value` |
| **Revision tracking** | `revision` increments on each correction |
| **Source evidence** | Page, bbox, snippet for every field |
| **Review audit trail** | `ReviewDecision` linked to field |
| **Tenant isolation** | All queries filter by organization_id |
| **Authorization** | Checks `extraction.correct` capability |

---

## 8. API Usage

### 8.1 Get Field Provenance
```python
from invoicetruth.truthocr.extraction import get_field_provenance

provenance = get_field_provenance(
    session=session,
    field_extraction_id=field_id,
    organization_id=org_id,
    actor_user_id=user_id,
)
```

### 8.2 Get Extraction Summary
```python
from invoicetruth.truthocr.extraction import get_extraction_provenance_summary

summary = get_extraction_provenance_summary(
    session=session,
    extraction_id=extraction_id,
    organization_id=org_id,
    actor_user_id=user_id,
)

# summary.total_fields = 25
# summary.fields_with_bbox = 23
# summary.avg_confidence = 0.92
# summary.validation_status_counts = {"valid": 20, "warning": 3, "requires_review": 2}
```

### 8.3 Trace Field to Source
```python
from invoicetruth.truthocr.extraction import trace_field_to_source

trace = trace_field_to_source(
    session=session,
    field_extraction_id=field_id,
    organization_id=org_id,
    actor_user_id=user_id,
)

# trace["source"]["bounding_box"] = {"x": 0.1, "y": 0.8, "width": 0.15, "height": 0.03}
# trace["corrections"] = [...]
```

---

## 9. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Every material extracted value has source reference | ✅ | `source_page`, `source_bbox`, `source_snippet` on every `FieldExtraction` |
| Original extracted value preserved | ✅ | `raw_value` immutable; `corrected_value` separate |
| Corrections don't overwrite source evidence | ✅ | `ReviewDecision` records corrections; `raw_value` unchanged |
| Provenance accessible via authorized APIs | ✅ | `ProvenanceService` with org-scoped queries |

---

## 10. Next Steps

Proceed to:
- **P07-018** — Financial Value Normalization & Deterministic Parsing
- **P07-019** — Line-Item Extraction & Table Reconstruction
- **P07-020** — Financial Consistency & Document-Level Validation Engine

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.