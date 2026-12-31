"""EntityLink review service.

P08-023 — Match Confirmation, Rejection & Manual Linking

Implements the match decision workflow:
- Confirm a proposed match
- Reject a proposed match
- Mark a match as uncertain
- Link an identity candidate to an existing entity
- Create a new entity
- Record the reviewer and timestamp
- Preserve the original system suggestion
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.db.models import Document
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ReviewDecision,
    StructuredExtraction,
)


@dataclass(frozen=True)
class ClassificationReviewResult:
    """Result of classification review."""

    classification_id: UUID
    corrected_type: str | None
    review_status: str
    reviewed_at: datetime


@dataclass(frozen=True)
class ClassificationConfirmationResult:
    """Result of classification confirmation."""

    classification_id: UUID
    review_status: str
    confirmed_at: datetime


@dataclass(frozen=True)
class ClassificationRejectionResult:
    """Result of classification rejection."""

    classification_id: UUID
    review_status: str
    rejected_at: datetime


@dataclass(frozen=True)
class FieldReviewResult:
    """Result of field review action."""

    field_extraction_id: UUID
    validation_status: str
    revision: int
    reviewed_at: datetime


@dataclass(frozen=True)
class DocumentReviewResult:
    """Result of document-level review."""

    document_id: UUID
    review_status: str
    reviewer_user_id: UUID
    reviewed_at: datetime | None
    note: str | None


@dataclass(frozen=True)
class ReprocessingResult:
    """Result of triggering reprocessing."""

    new_job_id: UUID


class ReviewService:
    """Service for handling human review decisions."""

    def __init__(self, session: Session, storage: Any = None) -> None:
        self._session = session
        self._storage = storage

    # -------------------------------------------------------------------------
    # Classification Review
    # -------------------------------------------------------------------------

    def review_classification_correction(
        self,
        db: Session,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        corrected_type: str,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Correct a document classification."""
        classification = db.get(DocumentClassification, classification_id)
        if not classification:
            raise ValueError("Classification not found")

        if classification.organization_id != organization_id:
            raise ValueError("Cross-tenant classification access denied")

        previous_type = classification.corrected_type or classification.predicted_type

        classification.corrected_type = corrected_type
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = datetime.now(UTC)
        classification.correction_note = note
        classification.review_status = "reviewed"

        # Record review decision
        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="correct",
            previous_value=previous_type,
            corrected_value=corrected_type,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        db.add(decision)

        # Audit event
        from invoicetruth.db.models import DocumentAuditEvent

        db.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.corrected",
                outcome="success",
                correlation_id=correlation_id[:64] if correlation_id else "",
                reason_code="classification_corrected",
            )
        )

        db.commit()

        return ClassificationReviewResult(
            classification_id=classification_id,
            corrected_type=corrected_type,
            review_status=classification.review_status,
            reviewed_at=datetime.now(UTC),
        )

    def review_classification_confirm(
        self,
        db: Session,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationConfirmationResult:
        """Confirm a document classification as correct."""
        classification = db.get(DocumentClassification, classification_id)
        if not classification:
            raise ValueError("Classification not found")

        if classification.organization_id != organization_id:
            raise ValueError("Cross-tenant classification access denied")

        classification.review_status = "reviewed"
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = datetime.now(UTC)
        classification.correction_note = note

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="confirm",
            previous_value=classification.predicted_type,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        db.add(decision)

        from invoicetruth.db.models import DocumentAuditEvent

        db.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.confirmed",
                outcome="success",
                correlation_id=correlation_id[:64] if correlation_id else "",
                reason_code="classification_confirmed",
            )
        )

        db.commit()

        return ClassificationConfirmationResult(
            classification_id=classification_id,
            review_status=classification.review_status,
            confirmed_at=datetime.now(UTC),
        )

    def review_classification_reject(
        self,
        db: Session,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationRejectionResult:
        """Reject a document classification (flag for re-classification)."""
        classification = db.get(DocumentClassification, classification_id)
        if not classification:
            raise ValueError("Classification not found")

        if classification.organization_id != organization_id:
            raise ValueError("Cross-tenant classification access denied")

        classification.review_status = "review_required"
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = datetime.now(UTC)
        classification.correction_note = note

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="reject",
            previous_value=classification.predicted_type,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        db.add(decision)

        from invoicetruth.db.models import DocumentAuditEvent

        db.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.rejected",
                outcome="success",
                correlation_id=correlation_id[:64] if correlation_id else "",
                reason_code="classification_rejected",
            )
        )

        db.commit()

        return ClassificationRejectionResult(
            classification_id=classification_id,
            review_status=classification.review_status,
            rejected_at=datetime.now(UTC),
        )

    # -------------------------------------------------------------------------
    # Field Review
    # -------------------------------------------------------------------------

    def mark_field_unreadable(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> FieldReviewResult:
        """Mark a field extraction as unreadable."""
        from invoicetruth.entitylink.domain.models import FieldExtraction

        field = self._session.get(FieldExtraction, field_extraction_id)
        if not field:
            raise ValueError("Field extraction not found")

        extraction = self._session.get(StructuredExtraction, field.structured_extraction_id)
        if not extraction or extraction.organization_id != organization_id:
            raise ValueError("Cross-tenant field access denied")

        previous = field.corrected_value or field.normalized_value or field.raw_value
        field.corrected_value = None
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note
        field.revision += 1
        field.validation_status = "pending"

        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="mark_unreadable",
            previous_value=previous,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._session.commit()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewed_at=datetime.now(UTC),
        )

    def reject_field(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> FieldReviewResult:
        """Reject a field extraction (mark as invalid)."""
        from invoicetruth.entitylink.domain.models import FieldExtraction

        field = self._session.get(FieldExtraction, field_extraction_id)
        if not field:
            raise ValueError("Field extraction not found")

        extraction = self._session.get(StructuredExtraction, field.structured_extraction_id)
        if not extraction or extraction.organization_id != organization_id:
            raise ValueError("Cross-tenant field access denied")

        previous = field.corrected_value or field.normalized_value or field.raw_value
        field.corrected_value = None
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note
        field.revision += 1
        field.validation_status = "invalid"

        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="reject",
            previous_value=previous,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._session.commit()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewed_at=datetime.now(UTC),
        )

    # -------------------------------------------------------------------------
    # Document Review
    # -------------------------------------------------------------------------

    def start_document_review(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        assigned_reviewer_id: UUID | None = None,
        note: str | None = None,
        correlation_id: str = "",
    ) -> DocumentReviewResult:
        """Start a document-level review (assign to reviewer)."""

        document = self._session.get(Document, document_id)
        if not document:
            raise ValueError("Document not found")

        if document.organization_id != organization_id:
            raise ValueError("Cross-tenant document access denied")

        document.review_status = "in_review"
        document.review_assigned_to_user_id = assigned_reviewer_id or actor_user_id

        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="document.review.started",
                outcome="success",
                correlation_id=correlation_id[:64] if correlation_id else "",
                reason_code="review_started",
            )
        )

        self._session.commit()

        return DocumentReviewResult(
            document_id=document_id,
            review_status="in_review",
            reviewer_user_id=assigned_reviewer_id or actor_user_id,
            reviewed_at=datetime.now(UTC),
            note=note,
        )

    def complete_document_review(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        approved: bool,
        note: str | None = None,
        correlation_id: str = "",
    ) -> DocumentReviewResult:
        """Complete a document-level review (approve/reject)."""

        document = self._session.get(Document, document_id)
        if not document:
            raise ValueError("Document not found")

        if document.organization_id != organization_id:
            raise ValueError("Cross-tenant document access denied")

        document.review_status = "reviewed" if approved else "rejected"
        document.reviewed_by_user_id = actor_user_id
        document.reviewed_at = datetime.now(UTC)
        document.review_note = note

        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="document.review.completed",
                outcome="success" if approved else "failure",
                correlation_id=correlation_id[:64] if correlation_id else "",
                reason_code="review_approved" if approved else "review_rejected",
            )
        )

        self._session.commit()

        return DocumentReviewResult(
            document_id=document_id,
            review_status=document.review_status,
            reviewer_user_id=actor_user_id,
            reviewed_at=datetime.now(UTC),
            note=note,
        )

    # -------------------------------------------------------------------------
    # Reprocessing
    # -------------------------------------------------------------------------

    def trigger_reprocessing_after_correction(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        correlation_id: str,
        reason: str,
        idempotency_key: str,
    ) -> UUID:
        """Trigger reprocessing of a document after a correction."""
        from invoicetruth.core.config import get_settings
        from invoicetruth.entitylink.domain.models import OCRJob
        from invoicetruth.storage.adapter import create_storage_adapter

        settings = get_settings()
        create_storage_adapter(settings)

        # Get existing job
        job = self._session.execute(
            select(OCRJob)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == organization_id,
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not job:
            raise ValueError("No OCR job found for document")

        # Check idempotency
        if idempotency_key in {
            str(j.idempotency_key)
            for j in self._session.execute(
                select(OCRJob.idempotency_key).where(
                    OCRJob.document_id == document_id,
                    OCRJob.organization_id == organization_id,
                )
            ).scalars()
        }:
            raise ValueError("Idempotency key has already been used")

        # Reset job for reprocessing
        job.status = "queued"
        job.current_stage = None
        job.error_class = None
        job.error_detail = None
        job.started_at = None
        job.completed_at = None
        job.correlation_id = correlation_id or __import__("uuid").uuid4().hex[:16]
        job.idempotency_key = idempotency_key

        self._session.add(job)
        self._session.flush()

        # Enqueue preparing stage
        from invoicetruth.jobs.repository import enqueue_job

        enqueue_job(
            self._session,
            job_type="truthocr.prepare",
            payload={
                "ocr_job_id": str(job.id),
                "document_id": str(document_id),
                "organization_id": str(organization_id),
                "stage": "preparing",
            },
            correlation_id=job.correlation_id,
            idempotency_key=f"prepare-{job.id}",
        )

        return job.id
