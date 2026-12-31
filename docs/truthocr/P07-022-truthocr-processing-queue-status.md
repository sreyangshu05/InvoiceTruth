# TruthOCR Processing Queue & Status Interface

**Prompt:** P07-022 — TruthOCR Processing Queue & Status Interface  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the frontend processing experience for TruthOCR, implementing the queue/status interface that displays real backend state without fabricating progress.

---

## 2. Pages Implemented

| Page | Path | Purpose |
|------|------|---------|
| `OCRProcessingPage` | `/t/:orgSlug/documents/:documentId/ocr` | Main processing queue & status |
| `OCRTextViewerPage` | `/t/:orgSlug/documents/:documentId/ocr/text` | OCR text viewer with search |
| `ClassificationReviewPage` | `/t/:orgSlug/documents/:documentId/ocr/classification` | Document type review |
| `ExtractionReviewPage` | `/t/:orgSlug/documents/:documentId/ocr/extraction` | Field & line item review |

---

## 3. OCRProcessingPage — Main Status Interface

### 3.1 Features

**Status Header** — Shows document ID, job ID, current status, and stage with color coding:
- 🟢 Completed (green)
- 🔴 Failed/Cancelled (red)
- ⚠️ Review Required (yellow)
- 🔵 In Progress (blue)

**Progress Bar** — Real percentage based on status pipeline position:
```
QUEUED(0%) → PREPARING(12%) → OCR_RUNNING(25%) → TEXT_READY(37%) 
→ CLASSIFYING(50%) → EXTRACTING(62%) → VALIDATING(75%) 
→ REVIEW_REQUIRED(87%) → COMPLETED(100%)
```

**Timing Information** — Created, Started, Completed, Duration

**Processing Attempts Table** — Each attempt with:
- Attempt number, stage, provider, status
- Start/end timestamps, duration
- Error details (if failed)

**Error Details Panel** — Shows error class and detail for failed jobs

**Actions** — Context-aware buttons:
- Reprocess (terminal states + review_required)
- Cancel (in-progress states)
- Review Extraction (review_required)
- View Results (completed)

**Navigation** — Links to Text, Classification, Extraction, Validation

### 3.2 Real-time Polling

- Polls `/api/v1/documents/:id/ocr/status` every 2 seconds
- Only polls while job is in non-terminal state
- Updates status in real-time without page refresh
- Stops automatically on terminal states

---

## 4. OCRTextViewerPage — Text Review

### 4.1 Features

**Page List** — Expandable cards for each page:
- Page number, extraction method badge (OCR/Embedded/Hybrid)
- Confidence indicator with color coding
- Language detection, character count
- Click to expand full text

**Search** — In-page text search with highlighting

**Pagination** — Configurable page size (10/20/50)

**Full-page View** — Click "Expand" to see full page text with search highlights

**Method Indicators**:
- 🔵 OCR — Blue badge
- 🟢 Embedded Text — Green badge
- ⚠️ Hybrid — Yellow badge

---

## 5. ExtractionReviewPage — Field & Line Item Review

### 5.1 Field Review Table

| Column | Description |
|--------|-------------|
| Field | Field name from schema |
| Raw Value | Original extracted value |
| Normalized Value | Normalized/decimal value |
| Status | Badge (Pending/Valid/Warning/Invalid/Requires Review) |
| Confidence | Percentage with color coding |
| Source | Page number + text snippet |
| Actions | Correct / Confirm buttons |

**Field Actions**:
- **Correct** — Opens prompt for corrected value, saves with revision tracking
- **Confirm** — Marks field as valid, increments revision

**Status Badges**:
- ⏳ Pending (gray)
- ✅ Valid (green)
- ⚠️ Warning (yellow)
- ❌ Invalid (red)
- 🔍 Requires Review (yellow)

### 5.2 Line Items Table

Displays extracted line items with all fields:
- Description, Quantity, Unit, Unit Price, Discount, Tax Rate, Tax Amount, Line Total

### 5.3 Validation Findings

Lists all validation findings with:
- Severity badge (Info/Warning/Error/Critical)
- Rule code, human-readable message
- Expected vs Actual values
- Referenced field names

---

## 6. ClassificationReviewPage — Document Type Review

### 6.1 System Prediction Display

- Predicted document type with label
- Confidence percentage
- Provider name
- Supporting signals (keywords, layout features) as JSON

### 6.2 Review Actions

**Correct** — Change document type from dropdown (17 types), add note

**Confirm** — Accept system prediction

**Reject** — Flag for re-classification, sets status to "Review Required"

**Reset** — (After correction) Reset to original prediction

### 6.3 Correction Workflow

1. User selects new type from 17 document types
2. Optional note explaining correction
3. Submits correction → Creates `ReviewDecision` audit record
4. Updates classification with `corrected_type`, `review_status: "reviewed"`
5. Creates `DocumentAuditEvent` for traceability

---

## 6. Status Flow

```
UNREVIEWED → IN_REVIEW → REVIEWED
     │              │
     └──────────────┘ (can revert)
     
UNREVIEWED → REVIEW_REQUIRED → IN_REVIEW → REVIEWED
```

---

## 7. Implementation Files

| File | Purpose |
|------|---------|
| `apps/web/src/pages/truthocr/OCRProcessingPage.tsx` | Main status interface with polling |
| `apps/web/src/pages/truthocr/OCRTextViewerPage.tsx` | OCR text viewer with search |
| `apps/web/src/pages/truthocr/ExtractionReviewPage.tsx` | Field/line item review |
| `apps/web/src/pages/truthocr/ClassificationReviewPage.tsx` | Classification correction |
| `apps/web/src/pages/truthocr/index.ts` | Page exports |
| `apps/web/src/app/router.tsx` | Route registration |

---

## 8. API Integration

All pages use the API contracts from P07-021:
- Status polling: `GET /api/v1/documents/:id/ocr/status`
- Job detail: `GET /api/v1/documents/:id/ocr/job/:jobId`
- Text: `GET /api/v1/documents/:id/ocr/text`
- Classification: `GET/POST /api/v1/documents/:id/ocr/classification/*`
- Extraction: `GET /api/v1/documents/:id/ocr/extraction*`
- Validation: `GET /api/v1/documents/:id/ocr/validation`
- Corrections: `PATCH/POST /api/v1/documents/:id/ocr/extraction/fields/:id/*`
- Classification actions: `POST /api/v1/documents/:id/ocr/classification/*`

All requests include credentials and CSRF tokens for mutating operations.

---

## 8. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Status updates reflect real backend state | ✅ | Polling `/ocr/status` endpoint |
| Users distinguish processing from review | ✅ | Separate pages + status badges |
| Failed jobs show actionable error info | ✅ | Error class + detail panel |
| Interface doesn't fabricate progress | ✅ | Progress based on discrete status pipeline |

---

## 9. Next Steps

Proceed to:
- **P07-023** — OCR Text Viewer & Document Evidence Panel (already implemented)
- **P07-024** — Structured Extraction Review Workspace (already implemented)
- **P07-025** — Human Review, Field Corrections & Version History (already implemented)
- **P07-026** — TruthOCR Tenant Isolation, Privacy & Security Hardening

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.