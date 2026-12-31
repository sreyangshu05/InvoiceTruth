# EntityLink Human Review Workflow

## Overview

EntityLink implements a comprehensive human-in-the-loop review system for entity resolution. The review workflow ensures that automated matching decisions are validated by human operators before being committed, while providing efficient tools for high-volume processing.

## Review Workflow Overview

```
┌─────────────────┐
│ Match Candidate │
│   Generated     │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────┐
│        Match Category               │
├─────────────────────────────────────┤
│ HIGH_CONFIDENCE  (auto_match)       │
│ MEDIUM_CONFIDENCE (review)          │
│ LOW_CONFIDENCE (review)             │
│ CONFLICTING (review)                │
│ NO_MATCH (create_new)               │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│     Human Review Workspace          │
│                                     │
│  ┌───────────────────────────────┐  │
│  │  Candidate Overview           │  │
│  │  • Role, extraction rev       │  │
│  │  • Document preview           │  │
│  └───────────────────────────────┘  │
│                                     │
│  ┌───────────────────────────────┐  │
│  │  Side-by-Side Comparison      │  │
│  │  [Candidate] ↔ [Proposed]     │  │
│  │  • Name similarity            │  │
│  │  • Identifier match           │  │
│  │  • Address similarity         │  │
│  │  • Contact similarity         │  │
│  └───────────────────────────────┘  │
│                                     │
│  ┌───────────────────────────────┐  │
│  │  Evidence & Provenance        │  │
│  │  • Source document            │  │
│  │  • Extraction revision        │  │
│  │  • Page/snippet references    │  │
│  │  • OCR confidence             │  │
│  └───────────────────────────────┘  │
│                                     │
│  ┌───────────────────────────────┐  │
│  │  Actions                       │  │
│  │  [Confirm] [Reject] [Uncertain]│  │
│  │  [Link Existing] [Create New]  │  │
│  │  [View OCR Text] [View Class.] │  │
│  └───────────────────────────────┘  │
└─────────────────────────────────────┘
```

## Review Types

### 1. Match Review (Primary)
Review proposed matches between identity candidates and existing entities.

**Access**: `/t/{orgSlug}/documents/{documentId}/ocr/extraction`

**Actions**:
| Action | When | Effect |
|--------|------|--------|
| **Confirm** | Match is correct | Link candidate → entity, mark reviewed |
| **Reject** | Match is wrong | Mark candidate `no_match`, available for re-match |
| **Mark Uncertain** | Unsure | Mark candidate `uncertain`, flag for senior review |
| **Link Existing** | Different entity | Link to reviewer-selected entity |
| **Create New** | No match | Create new entity from candidate |

### 2. Classification Review
Review/correct document type classification.

**Access**: `/t/{orgSlug}/documents/{documentId}/ocr/classification`

**Actions**:
| Action | When |
|--------|------|
| **Correct** | Wrong type predicted |
| **Confirm** | Prediction correct |
| **Reject** | Unclassifiable |

### 3. Field Extraction Review
Review/correct individual extracted fields.

**Access**: `/t/{orgSlug}/documents/{documentId}/ocr/extraction`

**Actions per Field**:
| Action | When |
|--------|------|
| **Correct** | Value wrong, enter correct value |
| **Confirm** | Value correct |
| **Mark Unreadable** | OCR unreadable |
| **Reject** | Field shouldn't exist |

### 4. Document-Level Review
Assign reviewer, approve/reject document.

**Actions**:
| Action | Effect |
|--------|--------|
| **Start Review** | Assign to reviewer |
| **Approve** | Document ready for downstream |
| **Reject** | Document has issues |

---

## Review Workspace UI

### Match Review Page (`ExtractionReviewPage.tsx`)

**Sections**:
1. **Header**: Extraction schema, method, provider, status badge
2. **Validation Summary**: Error/Warning/Info/Critical counts
3. **Fields Table**: All extracted fields with inline actions
4. **Line Items**: Expandable table with all line items
5. **Validation Findings**: Rule-based validation results
6. **Navigation**: Links to OCR Text, Classification, Validation

**Field Actions**:
```tsx
// Correct field
<button onClick={() => handleCorrectField(field.id, correctedValue)}>
  Correct
</button>

// Confirm field
<button onClick={() => handleConfirmField(field.id)}>
  Confirm
</button>

// Visual status badges
<StatusBadge status={field.validation_status} />
// pending | valid | warning | invalid | requires_review
```

### Classification Review Page (`ClassificationReviewPage.tsx`)

**Sections**:
1. **System Prediction**: Type, confidence, provider, signals
2. **Human Correction**: Dropdown with all 22 document types, note field
3. **Correction History**: Previous corrections with auditor/timestamp
4. **Metadata**: Provider, timestamps, review status

**Actions**:
- **Correct Classification**: Change type + optional note
- **Confirm Prediction**: Accept system prediction
- **Reject/Flag**: Mark for re-classification
- **Reset**: Revert to original prediction

### Classification Review Page (`OCRProcessingPage.tsx`)

**Monitoring**:
- Real-time status polling (2s interval)
- Stage progression: Preparing → OCR Running → Text Ready → Classifying → Extracting → Validating → Review Required/Completed
- Attempt history with provider, timing, errors
- Actions: Reprocess, Cancel, Navigate to results

---

## Review Decision API

### Record Match Decision
```
POST /api/v1/entitylink/match-decisions
```
```json
{
  "match_candidate_id": "uuid",
  "action": "confirm|reject|mark_uncertain|link_existing|create_new",
  "target_entity_id": "uuid",  // for link_existing
  "new_entity_data": {...},    // for create_new
  "note": "Verified with accounting team"
}
```

**Response**:
```json
{
  "id": "uuid",
  "action": "confirm",
  "previous_value": "Acme Corp",
  "corrected_value": "Acme Corporation",
  "reviewer_user_id": "uuid",
  "note": "Verified with accounting team",
  "created_at": "2026-12-08T10:00:00Z"
}
```

### Field Correction
```
PATCH /api/v1/entitylink/entities/{document_id}/ocr/extraction/fields/{field_id}/correct
```
```json
{
  "corrected_value": "150.00",
  "note": "Decimal point missing in OCR"
}
```

### Field Confirmation
```
POST /api/v1/entitylink/entities/{document_id}/ocr/extraction/fields/{field_id}/confirm
```
```json
{
  "note": "Value matches source document"
}
```

### Field Rejection / Mark Unreadable
```
POST /api/v1/entitylink/entities/{document_id}/ocr/extraction/fields/{field_id}/reject
POST /api/v1/entitylink/entities/{document_id}/ocr/extraction/fields/{field_id}/unreadable
```

### Classification Correction
```
POST /api/v1/entitylink/documents/{document_id}/ocr/classification/correct
```
```json
{
  "classification_id": "uuid",
  "corrected_type": "purchase_invoice",
  "note": "PO number present in document"
}
```

### Classification Confirm/Reject
```
POST /api/v1/entitylink/documents/{document_id}/ocr/classification/confirm
POST /api/v1/entitylink/documents/{document_id}/ocr/classification/reject
```

### Classification Rejection
```
POST /api/v1/entitylink/documents/{document_id}/ocr/classification/reject
```

---

## Review Queue Management

### Unresolved Identity Queue
Filter/sort options:
- **Status**: pending, matched, no_match, conflict, resolved
- **Role**: supplier, customer, sender, receiver, etc.
- **Confidence**: high, medium, low
- **Date range**: extraction date
- **Document type**: invoice, PO, receipt, etc.

### Priority Scoring
Candidates sorted by:
1. **Conflict** → highest priority
2. **Low confidence** → needs human judgment
3. **Medium confidence** → review needed
3. **High confidence** → auto-match (but reviewable)
4. **No match** → create new entity

### Bulk Operations
- **Select all** → Bulk confirm/reject
- **Filter by role** → Batch process supplier matches
- **Export queue** → CSV for offline review

---

## Reviewer Assignment

### Assignment Rules
| Review Type | Assignment |
|-------------|------------|
| Match review | Any user with `extraction.correct` capability |
| Classification | Any user with `extraction.correct` capability |
| Field correction | Any user with `extraction.correct` capability |
| Document review | Assigned reviewer or `document.manage` |

### Assignment API
```
POST /api/v1/entitylink/documents/{id}/review/start
```
```json
{
  "assigned_reviewer_id": "uuid",  // optional
  "note": "Priority review requested"
}
```

### Completion
```
POST /api/v1/entitylink/documents/{id}/review/complete
```
```json
{
  "approved": true,
  "note": "All extractions verified"
}
```

---

## Revision History & Audit

### Field Revision Tracking
Every field correction creates a new revision:
```python
field.revision += 1
field.corrected_value = new_value
field.corrected_by_user_id = reviewer_id
field.corrected_at = now()
field.correction_note = note
field.validation_status = "pending"  # Re-validate
```

### Review Decision Audit
Every decision creates immutable `ReviewDecision`:
```python
ReviewDecision(
    field_extraction_id=field_id,  # or document_classification_id
    action="correct",              # confirm, reject, mark_unreadable
    previous_value="100.00",
    corrected_value="150.00",
    reviewer_user_id=reviewer_id,
    note="Decimal point missing",
    correlation_id="corr-123"
)
```

### Audit Event
```python
DocumentAuditEvent(
    document_id=doc_id,
    event_type="extraction.field.corrected",
    outcome="success",
    actor_user_id=reviewer_id,
    reason_code="field_corrected",
    correlation_id="corr-123"
)
```

---

## Revision History & Comparison

### Field Revision History
```
GET /api/v1/entitylink/entities/{document_id}/ocr/extraction/fields/{field_id}/history
```
```json
{
  "field_extraction_id": "uuid",
  "total_revisions": 3,
  "current_revision": 3,
  "history": [
    {"revision": 1, "value": "100.00", "by": "OCR", "at": "2026-12-08T10:00:00Z"},
    {"revision": 2, "value": "1000.00", "by": "user@company.com", "note": "Missing zero", "at": "2026-12-08T10:05:00Z"},
    {"revision": 3, "value": "150.00", "by": "user@company.com", "note": "Corrected decimal", "at": "2026-12-08T10:10:00Z"}
  ]
}
```

### Extraction Revision Summary
```
GET /api/v1/entitylink/entities/{document_id}/ocr/extraction/revision-summary
```
```json
{
  "extraction_id": "uuid",
  "schema_name": "invoice_v1",
  "total_fields": 25,
  "total_revisions": 7,
  "corrected_fields": 3,
  "confirmed_fields": 15,
  "pending_fields": 7,
  "extraction_status": "review_required"
}
```

---

## Review Metrics & Reporting

### Reviewer Dashboard Metrics
| Metric | Description |
|--------|-------------|
| Queue size | Pending reviews by role |
| Avg review time | Time from queue to decision |
| Agreement rate | % auto_match confirmed |
| Correction rate | % fields corrected |
| Rejection rate | % matches rejected |

### Quality Metrics
| Metric | Target |
|--------|--------|
| Reviewer agreement | > 95% |
| False positive rate | < 1% |
| False negative rate | < 5% |
| Avg review time | < 2 min |

---

## Keyboard Shortcuts (Review Workspace)

| Key | Action |
|-----|--------|
| `C` | Correct field |
| `Enter` | Confirm field |
| `R` | Reject field |
| `U` | Mark unreadable |
| `N` | Next field |
| `P` | Previous field |
| `Esc` | Close modal |
| `Ctrl+S` | Save all |

---

## Reviewer Guidelines

### When to Confirm
- All fields match source document
- Classification matches document intent
- No validation warnings

### When to Correct
- OCR misread (e.g., "100.00" → "1000.00")
- Wrong classification (invoice → credit_note)
- Missing extracted field

### When to Reject
- Field doesn't exist in document
- Classification clearly wrong
- Extraction hallucinated data

### When to Mark Uncertain
- Poor OCR quality
- Ambiguous document type
- Conflicting evidence

### Escalation Path
1. **Reviewer** → Makes decision
2. **Senior Reviewer** → Uncertain/complex cases
3. **Team Lead** → Policy conflicts, new document types

---

## Training Materials

### Quick Reference Card
```
MATCH REVIEW CHEAT SHEET

GREEN (Auto-match) → Verify quickly → Confirm
YELLOW (Review)    → Check evidence → Decide
RED (Conflict)     → Investigate → Escalate if needed

FIELD ACTIONS:
  C = Correct    |  Enter = Confirm
  R = Reject     |  U = Unreadable

NAVIGATION:
  N = Next    |  P = Previous
  Ctrl+S = Save
```

### Common OCR Errors to Watch
| OCR Reads | Likely Actual | Field |
|-----------|---------------|-------|
| "100.00"  | "1000.00"     | totals |
| "INV-2026" | "INV-2026-001" | invoice_number |
| "Acme Cor" | "Acme Corp" | supplier_name |
| "01/02/26" | "2026-01-02" | invoice_date |
| "Net 30"  | "Net 60"      | payment_terms |

### Escalation Contacts
| Issue | Contact |
|-------|---------|
| New document type | Team Lead |
| System error | Platform Team |
| Policy question | Compliance |
| High-volume queue | Manager |