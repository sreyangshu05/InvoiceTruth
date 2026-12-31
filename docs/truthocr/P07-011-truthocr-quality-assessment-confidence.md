# TruthOCR OCR Quality Assessment & Extraction Confidence

**Prompt:** P07-011 — OCR Quality Assessment & Extraction Confidence  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the quality assessment implementation for TruthOCR. The system evaluates multiple quality dimensions independently and provides separate confidence concepts for OCR text recognition, document classification, field extraction, and field validation — **without fabricating a universal confidence percentage**.

---

## 2. Quality Dimensions

| Dimension | Enum | Description | Weight (OCR) |
|-----------|------|-------------|--------------|
| Text Recognition | `TEXT_RECOGNITION` | OCR character/word accuracy (provider confidence) | 30% |
| Completeness | `COMPLETENESS` | How much content was captured | 25% |
| Layout Preservation | `LAYOUT_PRESERVATION` | Structure/bbox data availability | 15% |
| Language Consistency | `LANGUAGE_CONSISTENCY` | Single language or mixed | 10% |
| Character Corruption | `CHARACTER_CORRUPTION` | Garbled/artifact characters | 20% |
| Image Quality | `IMAGE_QUALITY` | Source image quality (via preprocessing) | - |

---

## 3. Quality Levels

| Level | Score Range | Description |
|-------|-------------|-------------|
| `EXCELLENT` | ≥ 0.90 | Ready for automated processing |
| `GOOD` | ≥ 0.75 | Minor review recommended |
| `FAIR` | ≥ 0.60 | Review required |
| `POOR` | ≥ 0.40 | Significant issues |
| `UNUSABLE` | < 0.40 | Extraction failed |

---

## 4. Separate Confidence Concepts

The system maintains **four independent confidence scores**:

| Confidence | Source | Use Case |
|------------|--------|----------|
| `text_recognition_confidence` | Provider confidence (avg/min) | OCR text reliability |
| `classification_confidence` | Classification.predicted_confidence | Document type prediction |
| `extraction_confidence` | Field extraction avg confidence | Structured data reliability |
| `validation_confidence` | Validation status distribution | Financial consistency |

**No universal confidence percentage is computed or presented as financial correctness.**

---

## 5. Implementation Files

### 5.1 Quality Module
- `backend/src/invoicetruth/truthocr/pipeline/quality.py`
  - `QualityAssessor` — Main assessment engine
  - `QualityLevel` / `QualityDimension` — Enums
  - `QualityMetric` — Individual metric with score, weight, details
  - `QualityAssessment` — Complete assessment result
  - `assess_ocr_quality()` — OCR text quality
  - `assess_classification_quality()` — Classification quality
  - `assess_extraction_quality()` — Extraction quality

### 5.2 Pipeline Integration
- `backend/src/invoicetruth/truthocr/pipeline/__init__.py` — Exports quality components

---

## 6. Assessment Methods

### 6.1 OCR Quality (`assess_ocr_quality`)

**Inputs:** List of `ExtractedText`, document_id, preprocessing warnings

**Metrics Computed:**

1. **Provider Confidence** (30% weight)
   - Average and minimum provider confidence across pages
   - Warning if min < 0.7

2. **Completeness** (25% weight)
   - Pages with meaningful text (>10 chars) / total pages
   - Warning if < 80%

3. **Character Corruption** (20% weight)
   - Detects: repeated chars, control chars, excessive special chars, OCR artifacts
   - Score = 1.0 - corruption_ratio
   - Warning if > 10%

4. **Language Consistency** (10% weight)
   - Single language = 1.0, multiple = 0.7
   - Warning if mixed

5. **Layout Preservation** (15% weight)
   - Pages with bbox_data / total pages

**Output:** `QualityAssessment` with overall score, level, metrics, warnings, recommendations

### 6.2 Classification Quality (`assess_classification_quality`)

**Inputs:** `DocumentClassification`, document_id

**Metrics:**
- Predicted confidence (if available)
- Penalty if human-corrected (score 0.5)

### 6.3 Extraction Quality (`assess_extraction_quality`)

**Inputs:** `StructuredExtraction`, list of `FieldExtraction`, validation findings, document_id

**Metrics:**

1. **Field Confidence** (30% weight)
   - Average/min field confidence across all fields

2. **Validation Status** (30% weight)
   - Valid = 1.0, Warning = 0.7, Invalid/Requires Review = 0.0
   - Warning if invalid ratio > 20%

3. **Revision Count** (20% weight)
   - Penalizes fields with many revisions (avg_revisions * 0.1)

3. **Corrected Fields** (20% weight)
   - Penalizes human corrections (corrected_ratio)

---

## 7. Corruption Detection Algorithm

The `_detect_corruption(text)` method identifies:

| Pattern | Weight |
|---------|--------|
| Repeated characters (6+ same) | Length of run |
| Control characters (< 32, not \n\r\t) | 1 each |
| Excessive special chars (>30% non-alnum) | Proportional |
| OCR artifacts (| } { ~ ` ^ ¬ §) | 2 each |

Returns corruption ratio (0.0-1.0).

---

## 8. QualityAssessment Output

```python
@dataclass(frozen=True)
class QualityAssessment:
    document_id: UUID
    overall_score: float                    # 0.0-1.0 (weighted)
    quality_level: QualityLevel             # EXCELLENT/GOOD/FAIR/POOR/UNUSABLE
    metrics: list[QualityMetric]            # Per-dimension details
    text_recognition_confidence: float | None
    classification_confidence: float | None
    extraction_confidence: float | None
    validation_confidence: float | None
    summary: str                            # Human-readable
    recommendations: list[str]              # Actionable
```

---

## 9. Recommendations Generated

| Condition | Recommendation |
|-----------|----------------|
| Low text recognition | "Re-scan at higher DPI" |
| Low completeness | "Check for missing/blank pages" |
| High corruption | "Try image enhancement" |
| Poor layout | "Try different OCR provider" |
| Multiple languages | "Specify language hint" |
| No issues | "Quality acceptable for processing" |

---

## 10. Configuration

`QualityAssessor` constructor parameters:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `min_text_length` | 10 | Minimum chars for "meaningful text" |
| `corruption_threshold` | 0.1 | Warning threshold for corruption |
| `completeness_threshold` | 0.8 | Warning threshold for completeness |
| `low_confidence_threshold` | 0.7 | Warning threshold for provider confidence |

---

## 11. Usage Examples

### 11.1 Assess OCR Quality
```python
from invoicetruth.truthocr.pipeline import assess_ocr_quality

assessment = assess_ocr_quality(extracted_texts, document_id)
print(f"Quality: {assessment.quality_level.value} ({assessment.overall_score:.1%})")
print(f"Text Recognition Confidence: {assessment.text_recognition_confidence:.1%}")
for rec in assessment.recommendations:
    print(f"  - {rec}")
```

### 11.2 Assess Extraction Quality
```python
from invoicetruth.truthocr.pipeline import assess_extraction_quality

assessment = assess_extraction_quality(
    extraction=structured_extraction,
    field_extractions=fields,
    document_id=document_id,
)
print(f"Extraction Confidence: {assessment.extraction_confidence:.1%}")
```

---

## 12. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| Confidence values have documented meanings | ✅ | Four separate confidences with defined sources |
| Low-quality documents flagged for review | ✅ | QualityLevel.FAIR/POOR/UNUSABLE with warnings |
| Confidence not presented as financial correctness | ✅ | No universal %; each confidence labeled by source |
| Quality warnings explainable | ✅ | Each metric has details + human-readable warnings |

---

## 13. Next Steps

Proceed to:
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.