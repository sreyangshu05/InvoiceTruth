"""TruthOCR structured field extraction engine.

P07-016 — Structured Field Extraction Engine

STATUS: Implemented against the existing backend foundation.

Implements the structured extraction pipeline:
1. Receives OCR text and layout artifacts
2. Identifies document type
3. Selects appropriate extraction schema
4. Extracts candidate field values
5. Attaches source evidence to each value
6. Normalizes values where safe
7. Validates the extraction
8. Stores result as versioned artifact
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.truthocr.domain.errors import SchemaError
from invoicetruth.truthocr.domain.lifecycle import (
    transition_ocr_attempt,
)
from invoicetruth.truthocr.domain.models import (
    FieldExtraction,
    OCRAttempt,
    OCRJob,
    ProviderMetadata,
    StructuredExtraction,
)
from invoicetruth.truthocr.extraction.schemas import (
    validate_extraction_data,
)
from invoicetruth.truthocr.pipeline.stages import StageHandlerError
from invoicetruth.truthocr.providers.base import ExtractionResult
from invoicetruth.truthocr.providers.registry import get_provider_for_stage
from invoicetruth.truthocr.security.hardening import PromptInjectionGuard


@dataclass(frozen=True)
class ExtractionOutput:
    """Result of structured extraction."""

    extraction_id: UUID
    schema_name: str
    schema_version: str
    extraction_data: dict[str, Any]
    field_provenance: dict[str, dict[str, Any]]
    provider: str
    model_version: str | None
    processing_time_ms: int
    cost_estimate: str | None
    cost_currency: str | None
    validation_errors: list[str]


class ExtractionEngine:
    """Structured field extraction engine."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def extract_fields(
        self,
        job: OCRJob,
        *,
        force_reextract: bool = False,
    ) -> ExtractionOutput:
        """Extract structured fields from a classified document.

        Args:
            job: OCR job with classification and extracted text
            force_reextract: Re-extract even if extraction exists

        Returns:
            ExtractionOutput with structured data and provenance
        """
        # Check for existing extraction
        existing = self._get_existing_extraction(job.id)
        if existing and not force_reextract:
            return ExtractionOutput(
                extraction_id=existing.id,
                schema_name=existing.schema_name,
                schema_version=existing.schema_version,
                extraction_data=existing.extraction_data,
                field_provenance={},  # Would need to load from FieldExtraction
                provider=existing.provider,
                model_version=None,
                processing_time_ms=0,
                cost_estimate=None,
                cost_currency=None,
                validation_errors=[],
            )

        # Get classification to determine schema
        classification = self._get_classification(job.id)
        if not classification:
            raise StageHandlerError(
                "No classification available for extraction",
                error_class="NoClassification",
                retryable=False,
            )

        # Get schema for document type
        schema_name = self._get_schema_for_document_type(classification.predicted_type)
        schema = self._get_schema(schema_name)
        if not schema:
            raise SchemaError(
                schema_name=schema_name or "unknown",
                schema_version="1",
                detail=f"No extraction schema for document type: {classification.predicted_type}",
            )

        # Get extracted text for this job
        extracted_texts = self._get_extracted_texts(job.id)
        if not extracted_texts:
            raise StageHandlerError(
                "No extracted text available for extraction",
                error_class="NoExtractedText",
                retryable=False,
            )

        # Get extraction provider
        extract_provider = get_provider_for_stage("extraction")
        if not extract_provider:
            raise StageHandlerError(
                "No extraction provider available",
                error_class="ProviderNotAvailable",
                retryable=False,
            )

        # Create attempt record
        attempt = self._create_attempt(job, "extraction", extract_provider.provider_name)
        transition_ocr_attempt(
            self._session,
            attempt,
            "running",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        try:
            # Prepare and sanitize text pages against prompt injection
            text_pages = [
                PromptInjectionGuard.sanitize_input(t.text_content) for t in extracted_texts
            ]

            # Run extraction
            result = asyncio.run(
                extract_provider.extract(
                    text_pages=text_pages,
                    schema=schema,
                    job_id=job.id,
                    correlation_id=job.correlation_id,
                )
            )

            # Validate extraction data
            validation_errors = validate_extraction_data(schema_name, result.extraction_data)

            # Store structured extraction
            extraction = self._store_extraction(job, schema_name, result, validation_errors)

            # Store field extractions with provenance
            self._store_field_extractions(extraction, result)

            # Store provider metadata
            provider_meta = ProviderMetadata(
                ocr_attempt_id=attempt.id,
                provider_name=result.provider,
                model_version=result.model_version,
                request_id=result.request_id,
                latency_ms=result.processing_time_ms,
                cost_estimate=result.cost_estimate,
                cost_currency=result.cost_currency,
                raw_response_ref=result.raw_response_ref,
            )
            self._session.add(provider_meta)

            # Mark attempt completed
            transition_ocr_attempt(
                self._session,
                attempt,
                "completed",
                actor_user_id=job.initiated_by_user_id,
                correlation_id=job.correlation_id,
            )

            return ExtractionOutput(
                extraction_id=extraction.id,
                schema_name=extraction.schema_name,
                schema_version=extraction.schema_version,
                extraction_data=extraction.extraction_data,
                field_provenance=result.field_provenance,
                provider=result.provider,
                model_version=result.model_version,
                processing_time_ms=result.processing_time_ms,
                cost_estimate=result.cost_estimate,
                cost_currency=result.cost_currency,
                validation_errors=validation_errors,
            )

        except Exception as e:
            transition_ocr_attempt(
                self._session,
                attempt,
                "failed",
                actor_user_id=job.initiated_by_user_id,
                correlation_id=job.correlation_id,
                error_class=type(e).__name__,
                error_detail=str(e),
            )
            raise

    def _get_extracted_texts(self, job_id: UUID) -> list:
        """Get extracted texts for a job, ordered by page."""
        from sqlalchemy import select

        from invoicetruth.truthocr.domain.models import ExtractedText

        return list(
            self._session.execute(
                select(ExtractedText)
                .where(ExtractedText.ocr_job_id == job_id)
                .order_by(ExtractedText.page_number)
            )
            .scalars()
            .all()
        )

    def _get_classification(self, job_id: UUID):
        """Get classification for a job."""
        from sqlalchemy import select

        from invoicetruth.truthocr.domain.models import DocumentClassification

        return self._session.execute(
            select(DocumentClassification).where(DocumentClassification.ocr_job_id == job_id)
        ).scalar_one_or_none()

    def _get_existing_extraction(self, job_id: UUID):
        """Get existing extraction for a job."""
        from sqlalchemy import select

        from invoicetruth.truthocr.domain.models import StructuredExtraction

        return self._session.execute(
            select(StructuredExtraction)
            .where(StructuredExtraction.ocr_job_id == job_id)
            .order_by(StructuredExtraction.created_at.desc())
        ).scalar_one_or_none()

    def _get_schema_for_document_type(self, doc_type: str) -> str | None:
        """Get schema name for document type."""
        from invoicetruth.truthocr.classification.engine import get_schema_for_document_type

        return get_schema_for_document_type(doc_type)

    def _get_schema(self, schema_name: str) -> dict[str, Any] | None:
        """Get schema by name."""
        from invoicetruth.truthocr.extraction.schemas import get_schema

        return get_schema(schema_name)

    def _create_attempt(self, job: OCRJob, stage: str, provider: str) -> OCRAttempt:
        """Create a new attempt record."""
        from sqlalchemy import func, select

        from invoicetruth.core.ids import new_id
        from invoicetruth.truthocr.domain.models import OCRAttempt

        max_attempt = (
            self._session.scalar(
                select(func.max(OCRAttempt.attempt_number)).where(
                    OCRAttempt.ocr_job_id == job.id,
                    OCRAttempt.stage == stage,
                )
            )
            or 0
        )

        attempt = OCRAttempt(
            id=new_id(),
            ocr_job_id=job.id,
            attempt_number=max_attempt + 1,
            stage=stage,
            provider=provider,
            status="pending",
        )
        self._session.add(attempt)
        self._session.flush()
        return attempt

    def _store_extraction(
        self,
        job: OCRJob,
        schema_name: str,
        result: ExtractionResult,
        validation_errors: list[str],
    ) -> StructuredExtraction:
        """Store structured extraction result."""
        extraction = StructuredExtraction(
            document_id=job.document_id,
            organization_id=job.organization_id,
            ocr_job_id=job.id,
            schema_name=schema_name,
            schema_version="1",
            extraction_data=result.extraction_data,
            extraction_method="llm",  # Could be determined from provider
            provider=result.provider,
            status="pending_validation" if validation_errors else "valid",
            validation_summary={
                "error_count": len(validation_errors),
                "errors": validation_errors,
            },
        )
        self._session.add(extraction)
        self._session.flush()
        return extraction

    def _store_field_extractions(
        self,
        extraction: StructuredExtraction,
        result: ExtractionResult,
    ) -> None:
        """Store field extractions with provenance."""
        for field_name, field_value in result.extraction_data.items():
            provenance = result.field_provenance.get(field_name, {})

            # Handle nested objects (line items) - store as JSON string
            if isinstance(field_value, (dict, list)):
                import json

                normalized = json.dumps(field_value)
            else:
                normalized = str(field_value) if field_value is not None else None

            field = FieldExtraction(
                structured_extraction_id=extraction.id,
                field_name=field_name,
                raw_value=str(field_value) if field_value is not None else None,
                normalized_value=normalized,
                source_page=provenance.get("page"),
                source_bbox=provenance.get("bbox"),
                source_snippet=provenance.get("snippet"),
                extraction_method="llm",
                provider=result.provider,
                confidence=provenance.get("confidence"),
                validation_status="pending",
                revision=1,
            )
            self._session.add(field)


def extract_fields(
    session: Session,
    job: OCRJob,
    *,
    force_reextract: bool = False,
) -> ExtractionOutput:
    """Convenience function for structured extraction."""
    engine = ExtractionEngine(session)
    return engine.extract_fields(job, force_reextract=force_reextract)
