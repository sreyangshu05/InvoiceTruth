# TruthOCR Document Preprocessing & Format Normalization Engine

**Prompt:** P07-007 — Document Preprocessing & Format Normalization Engine  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the TruthOCR preprocessing implementation for supported document formats. The preprocessing engine analyzes documents, extracts embedded text where available, and normalizes images for optimal OCR results.

---

## 2. Supported Formats

| Format | MIME Type | Processing |
|--------|-----------|------------|
| PDF | `application/pdf` | Page analysis, embedded text extraction, per-page rendering + image preprocessing |
| JPEG | `image/jpeg` | Image preprocessing (orientation, deskew, contrast, etc.) |
| PNG | `image/png` | Image preprocessing |
| TIFF | `image/tiff` | Image preprocessing |

---

## 3. Implementation Files

### 3.1 PDF Analysis
- `backend/src/invoicetruth/truthocr/preprocessing/pdf.py`
  - `PDFAnalyzer` — Analyzes PDF pages for text vs image content
  - `PDFPageInfo` — Per-page classification (TEXT, IMAGE, MIXED, EMPTY)
  - `PDFAnalysisResult` — Complete analysis with recommended approach
  - `PageType` — Enum: TEXT, IMAGE, MIXED, EMPTY
  - `analyze_pdf()` — Convenience function
  - `extract_pdf_embedded_text()` — Extracts selectable text per page

### 3.2 Image Preprocessing
- `backend/src/invoicetruth/truthocr/preprocessing/image.py`
  - `ImagePreprocessor` — Configurable image preprocessing pipeline
  - `ImageInfo` — Image metadata (dimensions, EXIF, DPI)
  - `PreprocessingResult` — Processed image with operations log
  - `preprocess_image()` — Convenience function

**Operations (configurable):**
1. **Auto-orient** — EXIF-based rotation correction
2. **Format conversion** — To RGB for consistent processing
3. **Resize** — Max dimension limit (default 4000px)
4. **DPI normalization** — Target 300 DPI
5. **Deskew** — OpenCV-based skew correction (optional)
6. **Contrast enhancement** — 1.2x contrast + 1.1x sharpness
7. **Denoise** — OpenCV Non-local Means (optional)
8. **Binarize** — Otsu thresholding (optional)

### 3.3 Pipeline Orchestration
- `backend/src/invoicetruth/truthocr/preprocessing/pipeline.py`
  - `PreprocessingPipeline` — Orchestrates PDF + image preprocessing
  - `PreprocessedPage` — Page ready for OCR with metadata
  - `PreprocessingPipelineResult` — Complete result with strategy recommendation
  - `preprocess_document()` — Convenience function

---

## 4. PDF Processing Strategy

### 4.1 Page Classification

Each PDF page is classified as:

| Type | Criteria | OCR Needed |
|------|----------|------------|
| `TEXT` | Has selectable text (>50 chars), no images | No (use embedded) |
| `IMAGE` | No text, has images | Yes |
| `MIXED` | Has both text and images | Hybrid (embedded + OCR) |
| `EMPTY` | No detectable content | Yes (attempt OCR) |

### 4.2 Strategy Recommendation

| Document Profile | Recommended | Description |
|------------------|-------------|-------------|
| All pages TEXT | `embedded` | Extract text directly, no OCR needed |
| All pages IMAGE | `ocr` | Render all pages, run OCR |
| Mixed TEXT/IMAGE/MIXED | `hybrid` | Embedded text for text pages, OCR for image pages |

### 4.3 Hybrid Processing

For mixed documents:
1. Extract embedded text from TEXT/MIXED pages
2. Render IMAGE/MIXED pages as images
3. Preprocess rendered images
4. Run OCR on preprocessed images
5. Combine embedded + OCR text per page

---

## 5. Image Preprocessing Details

### 5.1 Auto-Orientation
- Reads EXIF orientation tag (274)
- Uses `PIL.ImageOps.exif_transpose()` for correct rotation
- Handles all 8 EXIF orientations

### 5.2 Deskewing (OpenCV)
- Converts to grayscale
- Applies Otsu thresholding
- Finds largest contour (assumed text block)
- Computes minimum area rectangle angle
- Rotates to correct skew (±0.5° threshold)

### 5.3 Contrast Enhancement
- Contrast boost: 1.2x
- Sharpness boost: 1.1x
- Applied in RGB color space

### 5.4 Denoising (OpenCV)
- `cv2.fastNlMeansDenoisingColored()`
- Parameters: h=10, hColor=10, templateWindow=7, searchWindow=21

### 5.5 Binarization (OpenCV)
- Otsu's thresholding: `cv2.THRESH_BINARY + cv2.THRESH_OTSU`
- Converts to clean black/white for OCR

### 5.6 DPI Normalization
- Target: 300 DPI (configurable)
- Sets DPI in image metadata
- Renders PDF pages at target DPI

---

## 6. Pipeline Flow

```
Document Bytes + MIME Type
         │
         ▼
┌─────────────────────────────────────┐
│ PreprocessingPipeline.process()     │
└─────────────────────────────────────┘
         │
         ├── application/pdf ──────────────────▶ _process_pdf()
         │         │
         │         ├── PDFAnalyzer.analyze()
         │         │   → PDFAnalysisResult (per-page PageType, strategy)
         │         │
         │         ├── extract_pdf_embedded_text() (if has_embedded_text)
         │         │
         │         ├── Render each page at 300 DPI
         │         │
         │         ├── ImagePreprocessor.preprocess() per page
         │         │
         │         └── Build PreprocessedPage list
         │
         └── image/jpeg, image/png, image/tiff ──▶ _process_image()
                   │
                   ├── ImagePreprocessor.preprocess()
                   │
                   └── Build single PreprocessedPage
         │
         ▼
PreprocessingPipelineResult
  ├── pages: list[PreprocessedPage]
  ├── pdf_analysis: PDFAnalysisResult | None
  ├── recommended_strategy: 'embedded' | 'ocr' | 'hybrid'
  ├── total_pages, pages_with_text, pages_needing_ocr
  └── warnings: list[str]
```

---

## 7. Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `target_dpi` | 300 | Target DPI for rendering/normalization |
| `max_dimension` | 4000 | Max width/height in pixels |
| `auto_orient` | true | EXIF-based auto-rotation |
| `deskew` | true | Skew correction (requires OpenCV) |
| `enhance_contrast` | true | Contrast + sharpness boost |
| `denoise` | false | Non-local means denoising (requires OpenCV) |
| `binarize` | false | Otsu thresholding (requires OpenCV) |
| `extract_embedded_text` | true | Extract PDF selectable text |

---

## 8. Dependencies

| Package | Required | Purpose |
|---------|----------|---------|
| `Pillow` | ✅ Yes | Image loading, manipulation, EXIF |
| `PyMuPDF (fitz)` | ✅ Yes | PDF analysis, rendering, text extraction |
| `OpenCV (cv2)` | ⚠️ Optional | Deskew, denoise, binarize (graceful fallback) |

**Note:** If OpenCV is not available, deskew/denoise/binarize are skipped with warnings.

---

## 9. Preservation of Originals

- **Original document bytes are never modified**
- Preprocessed images are new artifacts (PNG for rendered pages, JPEG/PNG for images)
- Original PDF bytes remain unchanged
- Preprocessing results stored as separate artifacts in `extracted_texts` / processing metadata

---

## 10. Error Handling

| Error | Code | HTTP Status | Cause |
|-------|------|-------------|-------|
| `UnsupportedFormatError` | `unsupported_format` | 415 | MIME type not in supported list |
| `PreprocessingError` | `pdf_parse_failed` | 500 | PDF corrupted/unreadable |
| `PreprocessingError` | `pdf_render_failed` | 500 | PDF page rendering failed |
| `PreprocessingError` | `image_load_failed` | 500 | Image corrupted/unreadable |
| `PreprocessingError` | `dependency_missing` | 503 | Pillow/PyMuPDF not installed |

---

## 11. Testing

### Unit Tests
- No database required
- Mock image/PDF bytes for testing
- Verify operations applied, metadata preserved

### Integration Tests
- Require actual image/PDF files
- Test end-to-end preprocessing
- Verify output quality for OCR

---

## 12. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Original document bytes remain unchanged | ✅ | New bytes created; original never mutated |
| Preprocessed files are temporary or versioned artifacts | ✅ | Returned as `PreprocessingResult.processed_bytes` |
| Unsupported formats handled clearly | ✅ | `UnsupportedFormatError` with 415 status |
| Preprocessing failures don't corrupt original | ✅ | Original bytes never touched; operations on copies |

---

## 13. Next Steps

Proceed to:
- **P07-008** — OCR Text Extraction Engine (uses preprocessed images)
- **P07-009** — Embedded PDF Text Extraction & OCR Fallback (hybrid strategy)
- **P07-010** — OCR Page, Layout & Source Coordinate Preservation
- **P07-011** — OCR Quality Assessment & Extraction Confidence
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.