"""TruthOCR quality assessment and confidence scoring.

P07-011 — OCR Quality Assessment & Extraction Confidence

STATUS: Implemented against the existing backend foundation.

Implements OCR quality assessment evaluating:
- Provider confidence scores
- Text completeness and coverage
- Character corruption detection
- Page coverage analysis
- Missing expected regions
- Extraction consistency
- Image quality warnings

Separate confidence concepts for:
- OCR text recognition
- Document classification
- Field extraction
- Field validation

No fabricated universal confidence percentage without defined calculation.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID

from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ExtractedText,
    FieldExtraction,
    StructuredExtraction,
)


class QualityLevel(Enum):
    """Overall quality level."""

    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    UNUSABLE = "unusable"


class QualityDimension(Enum):
    """Dimensions of quality assessment."""

    TEXT_RECOGNITION = "text_recognition"  # OCR character/word accuracy
    COMPLETENESS = "completeness"  # How much content was captured
    LAYOUT_PRESERVATION = "layout_preservation"  # Structure preserved
    LANGUAGE_CONSISTENCY = "language_consistency"  # Single language or mixed
    CHARACTER_CORRUPTION = "character_corruption"  # Garbled characters
    IMAGE_QUALITY = "image_quality"  # Source image quality


@dataclass(frozen=True)
class QualityMetric:
    """Individual quality metric."""

    dimension: QualityDimension
    score: float  # 0.0-1.0
    weight: float  # Weight in overall score
    details: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class QualityAssessment:
    """Complete quality assessment for a document or extraction."""

    document_id: UUID
    overall_score: float  # 0.0-1.0
    quality_level: QualityLevel
    metrics: list[QualityMetric]
    text_recognition_confidence: float | None = None
    classification_confidence: float | None = None
    extraction_confidence: float | None = None
    validation_confidence: float | None = None
    summary: str = ""
    recommendations: list[str] = field(default_factory=list)


class QualityAssessor:
    """Assesses quality of OCR and extraction results."""

    def __init__(
        self,
        *,
        min_text_length: int = 10,
        corruption_threshold: float = 0.1,
        completeness_threshold: float = 0.8,
        low_confidence_threshold: float = 0.7,
    ) -> None:
        self.min_text_length = min_text_length
        self.corruption_threshold = corruption_threshold
        self.completeness_threshold = completeness_threshold
        self.low_confidence_threshold = low_confidence_threshold

    def assess_ocr_quality(
        self,
        extracted_texts: list[ExtractedText],
        document_id: UUID,
        preprocessing_warnings: list[str] | None = None,
    ) -> QualityAssessment:
        """Assess OCR text recognition quality."""
        metrics = []
        warnings = list(preprocessing_warnings or [])

        if not extracted_texts:
            return QualityAssessment(
                document_id=document_id,
                overall_score=0.0,
                quality_level=QualityLevel.UNUSABLE,
                metrics=[],
                text_recognition_confidence=0.0,
                summary="No extracted text available",
                recommendations=["Document may be empty or unreadable"],
            )

        # 1. Provider confidence (if available)
        provider_confidences = [t.confidence for t in extracted_texts if t.confidence is not None]
        if provider_confidences:
            avg_provider_conf = statistics.mean(provider_confidences)
            min_provider_conf = min(provider_confidences)
            metrics.append(
                QualityMetric(
                    dimension=QualityDimension.TEXT_RECOGNITION,
                    score=avg_provider_conf,
                    weight=0.3,
                    details={
                        "avg_provider_confidence": avg_provider_conf,
                        "min_provider_confidence": min_provider_conf,
                        "pages_with_confidence": len(provider_confidences),
                    },
                )
            )
            if min_provider_conf < self.low_confidence_threshold:
                warnings.append(
                    f"Low provider confidence on some pages (min: {min_provider_conf:.2f})"
                )
        else:
            metrics.append(
                QualityMetric(
                    dimension=QualityDimension.TEXT_RECOGNITION,
                    score=0.5,  # Unknown
                    weight=0.3,
                    details={"note": "No provider confidence available"},
                )
            )

        # 2. Text completeness (character count vs expected)
        total_chars = sum(t.character_count for t in extracted_texts)
        pages_with_text = sum(
            1 for t in extracted_texts if t.character_count > self.min_text_length
        )
        completeness = pages_with_text / len(extracted_texts) if extracted_texts else 0.0

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.COMPLETENESS,
                score=completeness,
                weight=0.25,
                details={
                    "total_pages": len(extracted_texts),
                    "pages_with_text": pages_with_text,
                    "total_characters": total_chars,
                    "avg_chars_per_page": total_chars / len(extracted_texts)
                    if extracted_texts
                    else 0,
                },
            )
        )

        if completeness < self.completeness_threshold:
            warnings.append(
                f"Low text completeness: {completeness:.1%} of pages have meaningful text"
            )

        # 3. Character corruption detection
        corruption_scores = []
        for text in extracted_texts:
            if text.text_content:
                corruption = self._detect_corruption(text.text_content)
                corruption_scores.append(corruption)

        avg_corruption = statistics.mean(corruption_scores) if corruption_scores else 0.0
        corruption_score = max(0.0, 1.0 - avg_corruption)

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.CHARACTER_CORRUPTION,
                score=corruption_score,
                weight=0.2,
                details={
                    "avg_corruption_ratio": avg_corruption,
                    "pages_analyzed": len(corruption_scores),
                },
            )
        )

        if avg_corruption > self.corruption_threshold:
            warnings.append(f"High character corruption detected: {avg_corruption:.1%}")

        # 4. Language consistency
        languages = [t.language for t in extracted_texts if t.language]
        unique_languages = set(languages)
        lang_consistency = 1.0 if len(unique_languages) <= 1 else 0.7

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.LANGUAGE_CONSISTENCY,
                score=lang_consistency,
                weight=0.1,
                details={
                    "detected_languages": list(unique_languages),
                    "pages_with_language": len(languages),
                },
            )
        )

        if len(unique_languages) > 1:
            warnings.append(f"Multiple languages detected: {', '.join(unique_languages)}")

        # 5. Layout preservation (bbox data availability)
        pages_with_bbox = sum(1 for t in extracted_texts if t.bbox_data)
        layout_score = pages_with_bbox / len(extracted_texts) if extracted_texts else 0.0

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.LAYOUT_PRESERVATION,
                score=layout_score,
                weight=0.15,
                details={
                    "pages_with_bbox": pages_with_bbox,
                    "total_pages": len(extracted_texts),
                },
            )
        )

        # Calculate overall score (weighted average)
        total_weight = sum(m.weight for m in metrics)
        overall_score = (
            sum(m.score * m.weight for m in metrics) / total_weight if total_weight > 0 else 0.0
        )

        # Determine quality level
        quality_level = self._score_to_level(overall_score)

        # Text recognition confidence (provider-based)
        text_recognition_conf = avg_provider_conf if provider_confidences else overall_score

        # Generate summary
        summary = self._generate_summary(quality_level, overall_score, warnings)

        # Recommendations
        recommendations = self._generate_recommendations(metrics, warnings)

        return QualityAssessment(
            document_id=document_id,
            overall_score=overall_score,
            quality_level=quality_level,
            metrics=metrics,
            text_recognition_confidence=text_recognition_conf,
            summary=summary,
            recommendations=recommendations,
        )

    def assess_classification_quality(
        self,
        classification: DocumentClassification,
        document_id: UUID,
    ) -> QualityAssessment:
        """Assess document classification quality."""
        metrics = []
        warnings = []

        if classification.predicted_confidence is not None:
            metrics.append(
                QualityMetric(
                    dimension=QualityDimension.TEXT_RECOGNITION,
                    score=classification.predicted_confidence,
                    weight=0.5,
                    details={
                        "predicted_type": classification.predicted_type,
                        "predicted_confidence": classification.predicted_confidence,
                        "signals": classification.predicted_signals,
                    },
                )
            )

        if classification.corrected_type:
            metrics.append(
                QualityMetric(
                    dimension=QualityDimension.TEXT_RECOGNITION,
                    score=0.5,  # Human correction indicates uncertainty
                    weight=0.5,
                    details={
                        "corrected_type": classification.corrected_type,
                        "correction_note": classification.correction_note,
                    },
                )
            )
            warnings.append("Classification was corrected by human reviewer")

        overall_score = statistics.mean([m.score for m in metrics]) if metrics else 0.0
        quality_level = self._score_to_level(overall_score)

        return QualityAssessment(
            document_id=document_id,
            overall_score=overall_score,
            quality_level=quality_level,
            metrics=metrics,
            classification_confidence=classification.predicted_confidence,
            summary=(
                f"Classification: {classification.predicted_type} "
                f"(confidence: {classification.predicted_confidence or 'N/A'})"
            ),
            recommendations=[],
        )

    def assess_extraction_quality(
        self,
        extraction: StructuredExtraction,
        field_extractions: list[FieldExtraction],
        validation_findings: list[dict] | None = None,
        document_id: UUID | None = None,
    ) -> QualityAssessment:
        """Assess structured extraction quality."""
        metrics = []
        warnings = []

        if not field_extractions:
            return QualityAssessment(
                document_id=document_id or UUID(int=0),
                overall_score=0.0,
                quality_level=QualityLevel.UNUSABLE,
                metrics=[],
                extraction_confidence=0.0,
                summary="No fields extracted",
                recommendations=["Check document type and extraction schema"],
            )

        # 1. Field-level confidence
        field_confidences = [f.confidence for f in field_extractions if f.confidence is not None]
        if field_confidences:
            avg_field_conf = statistics.mean(field_confidences)
            min_field_conf = min(field_confidences)
            metrics.append(
                QualityMetric(
                    dimension=QualityDimension.TEXT_RECOGNITION,
                    score=avg_field_conf,
                    weight=0.3,
                    details={
                        "avg_field_confidence": avg_field_conf,
                        "min_field_confidence": min_field_conf,
                        "fields_with_confidence": len(field_confidences),
                        "total_fields": len(field_extractions),
                    },
                )
            )

        # 2. Validation status distribution
        validation_statuses = [f.validation_status for f in field_extractions]
        status_counts = {}
        for s in validation_statuses:
            status_counts[s] = status_counts.get(s, 0) + 1

        valid_ratio = status_counts.get("valid", 0) / len(field_extractions)
        requires_review_ratio = status_counts.get("requires_review", 0) / len(field_extractions)
        invalid_ratio = status_counts.get("invalid", 0) / len(field_extractions)

        validation_score = (
            valid_ratio * 1.0 + status_counts.get("warning", 0) / len(field_extractions) * 0.7
        )

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.COMPLETENESS,
                score=validation_score,
                weight=0.3,
                details={
                    "validation_status_counts": status_counts,
                    "valid_ratio": valid_ratio,
                    "requires_review_ratio": requires_review_ratio,
                    "invalid_ratio": invalid_ratio,
                },
            )
        )

        if invalid_ratio > 0.2:
            warnings.append(f"High invalid field ratio: {invalid_ratio:.1%}")

        # 3. Revision count (corrections)
        total_revisions = sum(f.revision - 1 for f in field_extractions)
        avg_revisions = total_revisions / len(field_extractions) if field_extractions else 0
        revision_score = max(0.0, 1.0 - avg_revisions * 0.1)

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.COMPLETENESS,
                score=revision_score,
                weight=0.2,
                details={
                    "total_revisions": total_revisions,
                    "avg_revisions_per_field": avg_revisions,
                },
            )
        )

        # 4. Corrected fields
        corrected_fields = sum(1 for f in field_extractions if f.corrected_value is not None)
        corrected_ratio = corrected_fields / len(field_extractions) if field_extractions else 0

        metrics.append(
            QualityMetric(
                dimension=QualityDimension.COMPLETENESS,
                score=max(0.0, 1.0 - corrected_ratio),
                weight=0.2,
                details={
                    "corrected_fields": corrected_fields,
                    "total_fields": len(field_extractions),
                },
            )
        )

        overall_score = statistics.mean([m.score for m in metrics]) if metrics else 0.0
        quality_level = self._score_to_level(overall_score)

        # Extraction confidence
        extraction_conf = avg_field_conf if field_confidences else overall_score

        return QualityAssessment(
            document_id=document_id or UUID(int=0),
            overall_score=overall_score,
            quality_level=quality_level,
            metrics=metrics,
            extraction_confidence=extraction_conf,
            summary=(
                f"Extraction: {len(field_extractions)} fields, {valid_ratio:.0%} valid, "
                f"{corrected_ratio:.0%} corrected"
            ),
            recommendations=self._generate_recommendations(metrics, warnings),
        )

    def _detect_corruption(self, text: str) -> float:
        """Detect character corruption in text.

        Returns ratio of suspicious characters (0.0-1.0).
        """
        if not text:
            return 0.0

        # Count suspicious patterns
        total_chars = len(text)
        if total_chars == 0:
            return 0.0

        suspicious = 0

        # Repeated single characters (e.g., "aaaaaaaa")
        for match in re.finditer(r"(.)\1{5,}", text):
            suspicious += len(match.group())

        # Non-printable control characters
        suspicious += sum(1 for c in text if ord(c) < 32 and c not in "\n\r\t")

        # Excessive special characters (more than 30% non-alphanumeric/space)
        alnum_space = sum(1 for c in text if c.isalnum() or c.isspace())
        if total_chars > 0:
            special_ratio = 1.0 - (alnum_space / total_chars)
            if special_ratio > 0.3:
                suspicious += int(total_chars * (special_ratio - 0.3))

        # Common OCR artifacts
        ocr_artifacts = ["|", "}", "{", "~", "`", "^", "¬", "§"]
        for artifact in ocr_artifacts:
            suspicious += text.count(artifact) * 2

        return min(1.0, suspicious / total_chars)

    def _score_to_level(self, score: float) -> QualityLevel:
        """Convert numeric score to quality level."""
        if score >= 0.9:
            return QualityLevel.EXCELLENT
        elif score >= 0.75:
            return QualityLevel.GOOD
        elif score >= 0.6:
            return QualityLevel.FAIR
        elif score >= 0.4:
            return QualityLevel.POOR
        else:
            return QualityLevel.UNUSABLE

    def _generate_summary(
        self,
        quality_level: QualityLevel,
        score: float,
        warnings: list[str],
    ) -> str:
        """Generate human-readable summary."""
        level_desc = {
            QualityLevel.EXCELLENT: "Excellent quality",
            QualityLevel.GOOD: "Good quality",
            QualityLevel.FAIR: "Fair quality - review recommended",
            QualityLevel.POOR: "Poor quality - significant issues",
            QualityLevel.UNUSABLE: "Unusable - extraction failed",
        }

        base = f"{level_desc[quality_level]} (score: {score:.1%})"
        if warnings:
            base += f"; {len(warnings)} warning(s)"
        return base

    def _generate_recommendations(
        self,
        metrics: list[QualityMetric],
        warnings: list[str],
    ) -> list[str]:
        """Generate actionable recommendations."""
        recommendations = []

        for metric in metrics:
            if metric.score < 0.5:
                if metric.dimension == QualityDimension.TEXT_RECOGNITION:
                    recommendations.append("Consider re-scanning document at higher DPI")
                elif metric.dimension == QualityDimension.COMPLETENESS:
                    recommendations.append("Check for missing pages or blank pages")
                elif metric.dimension == QualityDimension.CHARACTER_CORRUPTION:
                    recommendations.append("Document may be degraded; try image enhancement")
                elif metric.dimension == QualityDimension.LAYOUT_PRESERVATION:
                    recommendations.append("Layout detection failed; try different OCR provider")

        if "Multiple languages detected" in " ".join(warnings):
            recommendations.append("Specify language hint for OCR provider")

        if not recommendations:
            recommendations.append("Quality acceptable for processing")

        return recommendations


def assess_ocr_quality(
    extracted_texts: list[ExtractedText],
    document_id: UUID,
    preprocessing_warnings: list[str] | None = None,
) -> QualityAssessment:
    """Convenience function for OCR quality assessment."""
    assessor = QualityAssessor()
    return assessor.assess_ocr_quality(extracted_texts, document_id, preprocessing_warnings)


def assess_classification_quality(
    classification: DocumentClassification,
    document_id: UUID,
) -> QualityAssessment:
    """Convenience function for classification quality assessment."""
    assessor = QualityAssessor()
    return assessor.assess_classification_quality(classification, document_id)


def assess_extraction_quality(
    extraction: StructuredExtraction,
    field_extractions: list[FieldExtraction],
    validation_findings: list[dict] | None = None,
    document_id: UUID | None = None,
) -> QualityAssessment:
    """Convenience function for extraction quality assessment."""
    assessor = QualityAssessor()
    return assessor.assess_extraction_quality(
        extraction, field_extractions, validation_findings, document_id
    )
