# TruthOCR Embedded PDF Text Extraction & OCR Fallback

**Prompt:** P07-009 — Embedded PDF Text Extraction & OCR Fallback  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the hybrid text extraction implementation that combines embedded PDF text extraction with OCR fallback. The system intelligently chooses the best extraction method per page to optimize cost, speed, and accuracy.

---

## 2. Hybrid Strategy

| Document Profile | Strategy | Description |
|------------------|----------|-------------|
| All pages have selectable text | `embedded` | Extract text directly, no OCR |
| No pages have selectable text | `ocr` | Render all pages, run OCR |
| Mixed text + scanned pages | `hybrid` | Embedded text for text pages, OCR for image pages |

---

## 3. Implementation Files

### 3.1 Hybrid Extractor
- `backend/src/invoicetruth/truthocr/pipeline/hybrid.py`
  - `HybridExtractor` — Main extraction orchestrator
  - `HybridExtractionResult` — Combined result with per-page method tracking
  - `extract_text_hybrid()` — Convenience function

### 3.2 Pipeline Integration
- `backend/src/invoicetruth/truthocr/pipeline/stages.py` — `handle_ocr_stage()` uses hybrid extractor
- `backend/src/invoicetruth/truthocr/pipeline/__init__.py` — Exports hybrid components

---

## 4. Extraction Flow

```
OCR Stage (handle_ocr_stage)
    │
    ▼
Preprocess Document (preprocessing pipeline)
    │
    ▼
HybridExtractor.extract()
    │
    ├── PDF Analysis Result (from preprocessing)
    │
    ├── Strategy = embedded
    │    └── extract_pdf_embedded_text() all pages
    │         → OCRPageResult(method="embedded", confidence=1.0)
    │
    ├── Strategy = ocr
    │    └── OCR provider on full document
    │         → OCRPageResult(method="ocr", confidence=provider)
    │
    └── Strategy = hybrid
         │
         ├── For each page:
         │    ├── PageType.TEXT/MIXED + usable embedded text
         │    │    └── Use embedded text (method="embedded", confidence=1.0)
         │    │
         │    └── PageType.IMAGE/EMPTY or no usable text
         │         └── Render page → OCR provider (method="ocr")
         │
         ├── Combine results, sort by page number
         │
         └── Return HybridExtractionResult
```

---

## 4. Page Classification & Decision Logic

### 4.1 Embedded Text Usability Criteria
A page's embedded text is considered "usable" if:
1. Page type is `TEXT` or `MIXED` (from `PDFAnalysisResult`)
2. Embedded text exists and is not empty/whitespace
3. Text length ≥ 50 characters (configurable: `embedded_text_min_chars`)
4. Text length / page area ≥ 0.1 ratio (configurable: `embedded_text_min_ratio`)

### 4.2 Per-Page Method Assignment

| Page Type | Has Usable Embedded Text? | Method Used |
|-----------|---------------------------|-------------|
| `TEXT` | Yes | `embedded` |
| `TEXT` | No | `ocr` |
| `MIXED` | Yes | `embedded` |
| `MIXED` | No | `ocr` |
| `IMAGE` | N/A | `ocr` |
| `EMPTY` | N/A | `ocr` |

---

## 5. Result Structure

### `HybridExtractionResult`
```python
@dataclass(frozen=True)
class HybridExtractionResult:
    pages: list[OCRPageResult]           # All pages, sorted by page_number
    strategy_used: str                    # 'embedded', 'ocr', 'hybrid'
    pages_by_method: dict[str, int]       # {'embedded': 3, 'ocr': 2}
    total_pages: int
    processing_time_ms: int
```

### `OCRPageResult` (per page)
```python
@dataclass(frozen=True)
class OCRPageResult:
    page_number: int
    text: str
    confidence: float | None              # 1.0 for embedded, provider for OCR
    language: str | None
    bbox_data: dict | None                # Only for OCR
    extraction_method: str                # 'embedded', 'ocr', 'hybrid'
```

---

## 6. Storage & Provenance

Each extracted page is stored as `ExtractedText` record:
- `extraction_method`: `'embedded'`, `'ocr'`, or `'hybrid'`
- `confidence`: 1.0 for embedded, provider-reported for OCR
- `bbox_data`: Only populated for OCR pages
- Full provenance: page_number, method, provider, confidence

---

## 7. Cost Optimization

| Strategy | OCR Pages | Estimated Cost Savings |
|----------|-----------|------------------------|
| `embedded` | 0 | 100% (no OCR calls) |
| `ocr` | All pages | 0% |
| `hybrid` | Only image pages | 50-80% typical |

---

## 8. Error Handling

| Scenario | Behavior |
|----------|----------|
| Embedded text extraction fails | Fall back to OCR for all pages |
| OCR fails on specific page | Mark attempt failed, retry via job system |
| Provider unavailable | `StageHandlerError` with `ProviderNotAvailable` (non-retryable) |
| Rate limit / timeout | `StageHandlerError` with retryable=True |

---

## 9. Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `embedded_text_min_chars` | 50 | Minimum characters for usable embedded text |
| `embedded_text_min_ratio` | 0.1 | Minimum text/area ratio |

---

## 10. Testing

### Unit Tests
- No database required
- Mock PDF analysis results
- Verify method assignment per page type

### Integration Tests
- Require actual PDF files (text, scanned, mixed)
- Verify end-to-end hybrid extraction
- Check cost savings vs pure OCR

---

## 11. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Avoid unnecessary OCR when suitable text available | ✅ | `embedded` strategy uses 0 OCR calls |
| Scanned pages not silently skipped | ✅ | `IMAGE`/`EMPTY` pages always routed to OCR |
| Extraction provenance retained | ✅ | Each `ExtractedText` has `extraction_method` |
| Final text artifact identifies extraction sources | ✅ | `HybridExtractionResult.pages_by_method` |

---

## 12. Next Steps

Proceed to:
- **P07-010** — OCR Page, Layout & Source Coordinate Preservation
- **P07-011** — OCR Quality Assessment & Extraction Confidence
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.