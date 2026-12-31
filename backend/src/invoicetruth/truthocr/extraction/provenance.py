"""TruthOCR field-level provenance and evidence mapping.

P07-017 — Field-Level Provenance & Evidence Mapping

STATUS: Implemented against the existing backend foundation.

Implements field-level provenance tracking:
- Field name, raw value, normalized value
- Source document, page, bounding box, text snippet
- Extraction method, provider, confidence
- Validation status, revision history
- Links to ReviewDecision for corrections
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.truthocr.domain.models import (
    FieldExtraction,
    ReviewDecision,
    StructuredExtraction,
)


@dataclass(frozen=True)
class FieldProvenance:
    """Complete provenance information for a field."""

    field_extraction_id: UUID
    field_name: str
    raw_value: str | None
    normalized_value: str | None
    source_page: int | None
    source_bbox: dict[str, Any] | None
    source_snippet: str | None
    extraction_method: str
    provider: str
    confidence: float | None
    validation_status: str
    revision: int
    corrected_value: str | None
    corrected_by_user_id: UUID | None
    corrected_at: Any | None
    correction_note: str | None
    review_decisions: list[dict[str, Any]]


@dataclass(frozen=True)
class ExtractionProvenanceSummary:
    """Summary of provenance for an entire extraction."""

    extraction_id: UUID
    schema_name: str
    schema_version: str
    total_fields: int
    fields_with_provenance: int
    fields_with_bbox: int
    fields_with_snippet: int
    avg_confidence: float | None
    validation_status_counts: dict[str, int]


class ProvenanceService:
    """Service for querying and managing field provenance."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_field_provenance(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> FieldProvenance:
        """Get complete provenance for a field extraction."""
        field = self._session.get(FieldExtraction, field_extraction_id)
        if not field:
            raise ValueError(f"Field extraction '{field_extraction_id}' not found")

        # Verify authorization via structured extraction -> document
        extraction = self._session.get(StructuredExtraction, field.structured_extraction_id)
        if not extraction:
            raise ValueError("Parent extraction not found")

        from invoicetruth.db.models import Document

        document = self._session.get(Document, extraction.document_id)
        if not document or document.organization_id != organization_id:
            raise ValueError("Field not accessible")

        # Get review decisions for this field
        from sqlalchemy import select

        decisions = (
            self._session.execute(
                select(ReviewDecision)
                .where(ReviewDecision.field_extraction_id == field_extraction_id)
                .order_by(ReviewDecision.created_at.desc())
            )
            .scalars()
            .all()
        )

        return FieldProvenance(
            field_extraction_id=field.id,
            field_name=field.field_name,
            raw_value=field.raw_value,
            normalized_value=field.normalized_value,
            source_page=field.source_page,
            source_bbox=field.source_bbox,
            source_snippet=field.source_snippet,
            extraction_method=field.extraction_method,
            provider=field.provider,
            confidence=field.confidence,
            validation_status=field.validation_status,
            revision=field.revision,
            corrected_value=field.corrected_value,
            corrected_by_user_id=field.corrected_by_user_id,
            corrected_at=field.corrected_at,
            correction_note=field.correction_note,
            review_decisions=[
                {
                    "id": str(d.id),
                    "action": d.action,
                    "previous_value": d.previous_value,
                    "corrected_value": d.corrected_value,
                    "reviewer_user_id": str(d.reviewer_user_id),
                    "note": d.note,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in decisions
            ],
        )

    def get_extraction_provenance_summary(
        self,
        extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> ExtractionProvenanceSummary:
        """Get provenance summary for an extraction."""
        extraction = self._session.get(StructuredExtraction, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction '{extraction_id}' not found")

        # Verify authorization
        from invoicetruth.db.models import Document

        document = self._session.get(Document, extraction.document_id)
        if not document or document.organization_id != organization_id:
            raise ValueError("Extraction not accessible")

        # Get all fields for this extraction
        from sqlalchemy import select

        from invoicetruth.truthocr.domain.models import FieldExtraction

        fields = (
            self._session.execute(
                select(FieldExtraction).where(
                    FieldExtraction.structured_extraction_id == extraction_id
                )
            )
            .scalars()
            .all()
        )

        total = len(fields)
        with_provenance = sum(1 for f in fields if f.source_page is not None)
        with_bbox = sum(1 for f in fields if f.source_bbox is not None)
        with_snippet = sum(1 for f in fields if f.source_snippet is not None)
        confidences = [f.confidence for f in fields if f.confidence is not None]
        avg_conf = sum(confidences) / len(confidences) if confidences else None

        validation_counts: dict[str, int] = {}
        for f in fields:
            validation_counts[f.validation_status] = (
                validation_counts.get(f.validation_status, 0) + 1
            )

        return ExtractionProvenanceSummary(
            extraction_id=extraction.id,
            schema_name=extraction.schema_name,
            schema_version=extraction.schema_version,
            total_fields=total,
            fields_with_provenance=with_provenance,
            fields_with_bbox=with_bbox,
            fields_with_snippet=with_snippet,
            avg_confidence=avg_conf,
            validation_status_counts=validation_counts,
        )

    def get_fields_by_status(
        self,
        extraction_id: UUID,
        validation_status: str,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> list[FieldExtraction]:
        """Get fields filtered by validation status."""
        extraction = self._session.get(StructuredExtraction, extraction_id)
        if not extraction:
            raise ValueError(f"Extraction '{extraction_id}' not found")

        from invoicetruth.db.models import Document

        document = self._session.get(Document, extraction.document_id)
        if not document or document.organization_id != organization_id:
            raise ValueError("Extraction not accessible")

        from sqlalchemy import select

        from invoicetruth.truthocr.domain.models import FieldExtraction

        return list(
            self._session.execute(
                select(FieldExtraction).where(
                    FieldExtraction.structured_extraction_id == extraction_id,
                    FieldExtraction.validation_status == validation_status,
                )
            )
            .scalars()
            .all()
        )

    def trace_field_to_source(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Trace a field back to its source document location."""
        provenance = self.get_field_provenance(field_extraction_id, organization_id, actor_user_id)

        return {
            "field_name": provenance.field_name,
            "raw_value": provenance.raw_value,
            "normalized_value": provenance.normalized_value,
            "source": {
                "page": provenance.source_page,
                "bounding_box": provenance.source_bbox,
                "text_snippet": provenance.source_snippet,
            },
            "extraction": {
                "method": provenance.extraction_method,
                "provider": provenance.provider,
                "confidence": provenance.confidence,
            },
            "validation": {
                "status": provenance.validation_status,
                "revision": provenance.revision,
            },
            "corrections": [
                {
                    "action": d["action"],
                    "previous": d["previous_value"],
                    "corrected": d["corrected_value"],
                    "by": d["reviewer_user_id"],
                    "at": d["created_at"],
                    "note": d["note"],
                }
                for d in provenance.review_decisions
            ],
        }


def get_field_provenance(
    session: Session,
    field_extraction_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> FieldProvenance:
    """Convenience function for field provenance."""
    service = ProvenanceService(session)
    return service.get_field_provenance(field_extraction_id, organization_id, actor_user_id)


def get_extraction_provenance_summary(
    session: Session,
    extraction_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> ExtractionProvenanceSummary:
    """Convenience function for extraction provenance summary."""
    service = ProvenanceService(session)
    return service.get_extraction_provenance_summary(extraction_id, organization_id, actor_user_id)


def trace_field_to_source(
    session: Session,
    field_extraction_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
) -> dict[str, Any]:
    """Convenience function for field source tracing."""
    service = ProvenanceService(session)
    return service.trace_field_to_source(field_extraction_id, organization_id, actor_user_id)
