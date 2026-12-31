# TruthOCR Document Classification Review & Correction Workflow

**Prompt:** P07-014 — Document Classification Review & Correction Workflow  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the human review workflow for document classification corrections. The system allows authorized users to view, correct, confirm, or reject automated classification predictions while preserving the original prediction and maintaining a complete audit trail.

---

## 2. Review Workflow States

```
UNREVIEWED → IN_REVIEW → REVIEWED
     │              │
     └──────────────┘ (can revert)
     
UNREVIEWED → REVIEW_REQUIRED → IN_REVIEW → REVIEWED
```

| State | Description |
|-------|-------------|
| `unreviewed` | New classification, no human interaction |
| `in_review` | Human reviewer actively examining |
| `reviewed` | Human has confirmed or corrected |
| `review_required` | System flags for mandatory review |

---

## 3. Review Actions

| Action | Description | Result |
|--------|-------------|--------|
| `start_review` | Begin review process | Status → `in_review` |
| `correct` | Change document type | `corrected_type` set, status → `reviewed` |
| `confirm` | Accept predicted type | Status → `reviewed` (no `corrected_type`) |
| `reject` | Flag for re-classification | Status → `review_required` |

---

## 3. Implementation Files

### 3.1 Review Service
- `backend/src/invoicetruth/truthocr/classification/review.py`
  - `ClassificationReviewService` — Main review workflow service
  - `ClassificationReviewResult` — Action result
  - Convenience functions: `review_classification_correction()`, `review_classification_confirm()`, `review_classification_reject()`

### 3.2 Review Schemas
- `backend/src/invoicetruth/truthocr/classification/schemas.py`
  - Request/Response models for all actions
  - `ClassificationReviewDecisionResponse` — Audit record
  - `ClassificationReviewHistoryResponse` — Paginated history

### 3.3 Package Exports
- `backend/src/invoicetruth/truthocr/classification/__init__.py`

---

## 4. Review Flow

### 4.1 Start Review
```python
service = ClassificationReviewService(session)
result = service.start_review(
    classification_id=cls_id,
    organization_id=org_id,
    actor_user_id=user_id,
    correlation_id=corr_id,
)
# classification.review_status = "in_review"
# ReviewDecision recorded with action="confirm"
```

### 4.2 Correct Classification
```python
result = service.correct_classification(
    classification_id=cls_id,
    organization_id=org_id,
    actor_user_id=user_id,
    corrected_type="purchase_invoice",  # Must be valid type
    note="Corrected based on vendor name",
    correlation_id=corr_id,
)
# classification.corrected_type = "purchase_invoice"
# classification.corrected_by_user_id = user_id
# classification.review_status = "reviewed"
# ReviewDecision recorded with action="correct"
```

### 4.3 Confirm Classification
```python
result = service.confirm_classification(
    classification_id=cls_id,
    organization_id=org_id,
    actor_user_id=user_id,
    note="Confirmed - vendor matches",
    correlation_id=corr_id,
)
# classification.review_status = "reviewed"
# ReviewDecision recorded with action="confirm"
```

### 4.4 Reject Classification
```python
result = service.reject_classification(
    classification_id=cls_id,
    organization_id=org_id,
    actor_user_id=user_id,
    note="Document is actually a receipt",
    correlation_id=corr_id,
)
# classification.review_status = "review_required"
# ReviewDecision recorded with action="reject"
```

---

## 5. Audit Trail

Every review action creates a `ReviewDecision` record:

```python
class ReviewDecision:
    id: UUID
    document_classification_id: UUID  # or field_extraction_id
    action: str                       # correct, confirm, reject, start_review
    previous_value: str | None        # Previous type/value
    corrected_value: str | None       # New value (for corrections)
    reviewer_user_id: UUID
    note: str | None
    created_at: datetime
```

**Immutability:** Review decisions are never modified or deleted — append-only audit trail.

---

## 6. Authorization

All review actions require:
1. **Document ownership** — Classification's document must belong to user's organization
2. **Capability** — `extraction.correct` permission
3. **Valid transition** — Current status must allow target action

```python
# Permission check
auth.has_capability(user_id, org_id, "extraction.correct")

# Status transition validation
validate_classification_review_transition(current_status, target_status)
```

---

## 6. API Schemas

### 6.1 Correction Request
```json
{
  "corrected_type": "purchase_invoice",
  "note": "Corrected based on vendor name"
}
```

### 6.2 Correction Response
```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "review_status": "reviewed",
  "corrected_at": "2026-12-03T10:30:00Z"
}
```

### 6.3 Review History Response
```json
{
  "items": [
    {
      "id": "uuid",
      "document_classification_id": "uuid",
      "action": "correct",
      "previous_value": "sales_invoice",
      "corrected_value": "purchase_invoice",
      "reviewer_user_id": "uuid",
      "note": "Corrected based on vendor name",
      "created_at": "2026-12-03T10:30:00Z"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

---

## 7. Key Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Original prediction preserved** | `predicted_type` never modified; `corrected_type` stores human value |
| **Full audit trail** | Every action → `ReviewDecision` + `DocumentAuditEvent` |
| **Explicit transitions** | `validate_classification_review_transition()` enforces valid moves |
| **Reviewer accountability** | `reviewer_user_id` + timestamp on every action |
| **Notes supported** | Optional `note` field for context |

---

## 8. Downstream Impact

When classification is corrected:
1. **Extraction schema changes** — New schema selected for re-extraction
2. **Re-processing triggered** — Job can be restarted with new schema
3. **Downstream modules notified** — Via audit events / outbox

---

## 9. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Human corrections auditable | ✅ | `ReviewDecision` + `DocumentAuditEvent` |
| Corrected classifications don't erase prior predictions | ✅ | `predicted_type` immutable; `corrected_type` separate |
| UI distinguishes system vs confirmed values | ✅ | `review_status` + `corrected_type` presence |
| Classification changes trigger defined downstream actions | ✅ | Audit events for `corrected`, `confirmed`, `rejected` |

---

## 10. Next Steps

Proceed to:
- **P07-015** — Financial Extraction Schema & Document-Type Contracts

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.