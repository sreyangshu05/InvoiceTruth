"""TruthOCR review workflow service.

P07-025 — Human Review, Field Corrections & Version History

STATUS: Implemented against the existing backend foundation.

Implements the complete review workflow:
- Field-level correction with revision tracking
- Document-level review
- Reviewer assignment
- Review notes
- Confirmation and rejection
- Revision history
- Auto-reprocessing after correction
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import (
    Document,
    DocumentAuditEvent,
    Membership,
    User,
)
from invoicetruth.storage.adapter import StorageAdapter
from invoicetruth.truthocr.domain.errors import ReviewError
from invoicetruth.truthocr.domain.lifecycle import (
    validate_classification_review_transition,
    validate_field_validation_transition,
)
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    FieldExtraction,
    OCRJob,
    ReviewDecision,
    StructuredExtraction,
)


@dataclass(frozen=True)
class FieldReviewResult:
    """Result of a field review action."""

    field_extraction_id: UUID
    action: str  # correct, confirm, reject, mark_unreadable
    previous_value: str | None
    corrected_value: str | None
    validation_status: str
    revision: int
    reviewer_user_id: UUID
    reviewed_at: datetime


@dataclass(frozen=True)
class ClassificationReviewResult:
    """Result of a classification review action."""

    classification_id: UUID
    action: str  # correct, confirm, reject, start_review
    previous_type: str | None
    corrected_type: str | None
    review_status: str
    reviewer_user_id: UUID
    reviewed_at: datetime


@dataclass(frozen=True)
class DocumentReviewResult:
    """Result of a document-level review."""

    document_id: UUID
    review_status: str
    reviewer_user_id: UUID
    reviewed_at: datetime
    note: str | None


class ReviewService:
    """Complete review workflow service for TruthOCR."""

    def __init__(self, session: Session, storage: StorageAdapter) -> None:
        self._session = session
        self._storage = storage
        self._auth = AuthorizationService(session)

    # -------------------------------------------------------------------------
    # Field-Level Review
    # -------------------------------------------------------------------------

    def correct_field(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        corrected_value: str,
        note: str | None = None,
        correlation_id: str = "",
    ) -> FieldReviewResult:
        """Correct a field extraction value."""
        field = self._get_field_for_review(field_extraction_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        # Validate transition
        validate_field_validation_transition(field.validation_status, "pending")

        previous_value = field.corrected_value or field.normalized_value or field.raw_value

        # Apply correction
        field.corrected_value = corrected_value
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note
        field.revision += 1
        field.validation_status = "pending"  # Re-validate after correction

        self._session.add(field)

        # Record review decision
        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="correct",
            previous_value=previous_value,
            corrected_value=corrected_value,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        # Audit event
        self._record_audit_event(
            document_id=field.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="extraction.field.corrected",
            reason_code="field_corrected",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            action="correct",
            previous_value=previous_value,
            corrected_value=corrected_value,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewer_user_id=actor_user_id,
            reviewed_at=field.corrected_at,
        )

    def confirm_field(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> FieldReviewResult:
        """Confirm a field extraction as correct."""
        field = self._get_field_for_review(field_extraction_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_field_validation_transition(field.validation_status, "valid")

        previous_value = field.corrected_value or field.normalized_value or field.raw_value

        field.validation_status = "valid"
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note
        field.revision += 1

        self._session.add(field)

        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="confirm",
            previous_value=previous_value,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=field.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="extraction.field.confirmed",
            reason_code="field_confirmed",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            action="confirm",
            previous_value=previous_value,
            corrected_value=None,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewer_user_id=actor_user_id,
            reviewed_at=field.corrected_at,
        )

    def mark_field_unreadable(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> FieldReviewResult:
        """Mark a field as unreadable."""
        field = self._get_field_for_review(field_extraction_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_field_validation_transition(field.validation_status, "requires_review")

        previous_value = field.corrected_value or field.normalized_value or field.raw_value

        field.validation_status = "requires_review"
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note or "Marked as unreadable by reviewer"
        field.revision += 1

        self._session.add(field)

        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="mark_unreadable",
            previous_value=previous_value,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=field.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="extraction.field.marked_unreadable",
            reason_code="field_unreadable",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            action="mark_unreadable",
            previous_value=previous_value,
            corrected_value=None,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewer_user_id=actor_user_id,
            reviewed_at=field.corrected_at,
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
        field = self._get_field_for_review(field_extraction_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_field_validation_transition(field.validation_status, "invalid")

        previous_value = field.corrected_value or field.normalized_value or field.raw_value

        field.validation_status = "invalid"
        field.corrected_by_user_id = actor_user_id
        field.corrected_at = datetime.now(UTC)
        field.correction_note = note or "Rejected by reviewer"
        field.revision += 1

        self._session.add(field)

        decision = ReviewDecision(
            field_extraction_id=field_extraction_id,
            action="reject",
            previous_value=previous_value,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=field.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="extraction.field.rejected",
            reason_code="field_rejected",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return FieldReviewResult(
            field_extraction_id=field_extraction_id,
            action="reject",
            previous_value=previous_value,
            corrected_value=None,
            validation_status=field.validation_status,
            revision=field.revision,
            reviewer_user_id=actor_user_id,
            reviewed_at=field.corrected_at,
        )

    def _get_field_for_review(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
    ) -> FieldExtraction:
        """Get field extraction and verify authorization."""
        field = self._session.get(FieldExtraction, field_extraction_id)
        if not field:
            raise ReviewError(
                code="field_not_found",
                title="Field extraction not found",
                detail=f"Field extraction '{field_extraction_id}' not found",
                target_id=str(field_extraction_id),
                target_type="field_extraction",
            )

        # Verify document ownership
        extraction = self._session.get(StructuredExtraction, field.structured_extraction_id)
        if not extraction:
            raise ReviewError(
                code="extraction_not_found",
                title="Parent extraction not found",
                detail="Parent structured extraction not found",
            )

        document = self._session.get(Document, extraction.document_id)
        if not document or document.organization_id != organization_id:
            raise AppError(
                status=404,
                code="field_not_found",
                title="Field not found",
                detail="The requested field is unavailable.",
            )

        return field

    # -------------------------------------------------------------------------
    # Classification Review
    # -------------------------------------------------------------------------

    def correct_classification(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        corrected_type: str,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Correct a document classification."""
        from invoicetruth.truthocr.classification.engine import validate_document_type

        if not validate_document_type(corrected_type):
            raise ReviewError(
                code="invalid_document_type",
                title="Invalid document type",
                detail=f"'{corrected_type}' is not a supported document type",
                target_id=str(classification_id),
                target_type="classification",
            )

        classification = self._get_classification_for_review(classification_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_classification_review_transition(classification.review_status, "reviewed")

        previous_type = classification.corrected_type or classification.predicted_type

        classification.corrected_type = corrected_type
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = datetime.now(UTC)
        classification.correction_note = note
        classification.review_status = "reviewed"

        self._session.add(classification)

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="correct",
            previous_value=previous_type,
            corrected_value=corrected_type,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=classification.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="classification.corrected",
            reason_code="classification_corrected",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            action="correct",
            previous_type=previous_type,
            corrected_type=corrected_type,
            review_status=classification.review_status,
            reviewer_user_id=actor_user_id,
            reviewed_at=classification.corrected_at,
        )

    def confirm_classification(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Confirm a classification as correct."""
        classification = self._get_classification_for_review(classification_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_classification_review_transition(classification.review_status, "reviewed")

        previous_type = classification.corrected_type or classification.predicted_type

        classification.review_status = "reviewed"
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = datetime.now(UTC)
        classification.correction_note = note

        self._session.add(classification)

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="confirm",
            previous_value=previous_type,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=classification.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="classification.confirmed",
            reason_code="classification_confirmed",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            action="confirm",
            previous_type=previous_type,
            corrected_type=None,
            review_status=classification.review_status,
            reviewer_user_id=actor_user_id,
            reviewed_at=classification.corrected_at,
        )

    def reject_classification(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Reject a classification (flag for re-classification)."""
        classification = self._get_classification_for_review(classification_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        validate_classification_review_transition(classification.review_status, "review_required")

        previous_type = classification.corrected_type or classification.predicted_type

        classification.review_status = "review_required"
        classification.correction_note = note

        self._session.add(classification)

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="reject",
            previous_value=previous_type,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        self._record_audit_event(
            document_id=classification.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="classification.rejected",
            reason_code="classification_rejected",
            correlation_id=correlation_id,
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            action="reject",
            previous_type=previous_type,
            corrected_type=None,
            review_status=classification.review_status,
            reviewer_user_id=actor_user_id,
            reviewed_at=datetime.now(UTC),
        )

    def _get_classification_for_review(
        self,
        classification_id: UUID,
        organization_id: UUID,
    ) -> DocumentClassification:
        classification = self._session.get(DocumentClassification, classification_id)
        if not classification:
            raise ReviewError(
                code="classification_not_found",
                title="Classification not found",
                detail=f"Classification '{classification_id}' not found",
                target_id=str(classification_id),
                target_type="classification",
            )

        document = self._session.get(Document, classification.document_id)
        if not document or document.organization_id != organization_id:
            raise AppError(
                status=404,
                code="classification_not_found",
                title="Classification not found",
                detail="The requested classification is unavailable.",
            )

        return classification

    # -------------------------------------------------------------------------
    # Document-Level Review (New)
    # -------------------------------------------------------------------------

    @dataclass(frozen=True)
    class DocumentReviewResult:
        """Result of a document-level review."""

        document_id: UUID
        review_status: str  # in_review, approved, rejected
        reviewer_user_id: UUID
        reviewed_at: datetime | None
        note: str | None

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
        document = self._get_document_for_review(document_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        if document.review_status == "in_review":
            raise AppError(
                status=409,
                code="document_review_in_progress",
                title="Review already in progress",
                detail="Complete the active document review before starting another.",
            )

        # Only assign users with an active membership in this tenant.
        if assigned_reviewer_id:
            reviewer_membership = self._session.execute(
                select(Membership.id)
                .join(User, User.id == Membership.user_id)
                .where(
                    Membership.user_id == assigned_reviewer_id,
                    Membership.organization_id == organization_id,
                    Membership.status == "active",
                    Membership.is_deleted.is_(False),
                    User.account_status == "active",
                    User.is_deleted.is_(False),
                )
                .limit(1)
            ).scalar_one_or_none()
            reviewer_can_review = self._auth.has_capability(
                user_id=assigned_reviewer_id,
                organization_id=organization_id,
                capability="extraction.correct",
            )
            if reviewer_membership is None or not reviewer_can_review:
                raise AppError(
                    status=404,
                    code="reviewer_unavailable",
                    title="Reviewer unavailable",
                    detail="The requested reviewer is not an active member of this organization.",
                )

        self._record_audit_event(
            document_id=document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="document.review.started",
            reason_code="review_started",
            correlation_id=correlation_id,
        )

        if assigned_reviewer_id:
            self._record_audit_event(
                document_id=document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="document.review.assigned",
                reason_code="reviewer_assigned",
                correlation_id=correlation_id,
            )

        document.review_status = "in_review"
        document.review_assigned_to_user_id = assigned_reviewer_id or actor_user_id
        document.reviewed_by_user_id = None
        document.reviewed_at = None
        document.review_note = note
        self._session.add(document)
        self._session.flush()

        return DocumentReviewResult(
            document_id=document_id,
            review_status="in_review",
            reviewer_user_id=assigned_reviewer_id or actor_user_id,
            reviewed_at=None,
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
        document = self._get_document_for_review(document_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        if document.review_status != "in_review":
            raise AppError(
                status=409,
                code="document_review_not_started",
                title="Document review is not active",
                detail="Start a document review before completing it.",
            )
        is_assignee = document.review_assigned_to_user_id == actor_user_id
        can_administer = self._auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability="membership.manage",
        )
        if not is_assignee and not can_administer:
            raise AppError(
                status=403,
                code="review_assignment_required",
                title="Review assignment required",
                detail=(
                    "Only the assigned reviewer or an organization manager can complete "
                    "this review."
                ),
            )

        status = "approved" if approved else "rejected"

        self._record_audit_event(
            document_id=document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="document.review.completed",
            reason_code="review_approved" if approved else "review_rejected",
            correlation_id=correlation_id,
        )

        document.review_status = status
        document.reviewed_by_user_id = actor_user_id
        document.reviewed_at = datetime.now(UTC)
        document.review_note = note
        self._session.add(document)
        self._session.flush()

        return DocumentReviewResult(
            document_id=document_id,
            review_status=status,
            reviewer_user_id=actor_user_id,
            reviewed_at=datetime.now(UTC),
            note=note,
        )

    def _get_document_for_review(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> Document:
        document = self._session.get(Document, document_id)
        if not document or document.organization_id != organization_id:
            raise AppError(
                status=404,
                code="document_not_found",
                title="Document not found",
                detail="The requested document is unavailable.",
            )
        return document

    # -------------------------------------------------------------------------
    # Auto-Reprocessing After Correction (New)
    # -------------------------------------------------------------------------

    def trigger_reprocessing_after_correction(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        correlation_id: str = "",
        reason: str = "correction_made",
        idempotency_key: str | None = None,
    ) -> UUID:
        """Trigger reprocessing of a document after a correction.

        Creates a new OCRJob with the same idempotency key pattern and enqueues
        the preparing stage. Returns the new job ID.
        """
        from invoicetruth.jobs.repository import enqueue_job

        document = self._get_document_for_review(document_id, organization_id)
        self._check_review_permission(actor_user_id, organization_id)

        # Get the latest completed job for this document
        latest_job = self._session.execute(
            select(OCRJob)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == organization_id,
                OCRJob.status.in_(["completed", "review_required"]),
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not latest_job:
            raise ReviewError(
                code="no_previous_job",
                title="No previous job to reprocess",
                detail="No completed or review-required job found for this document",
            )

        # Create new job for reprocessing
        new_job_id = new_id()
        correlation_id = correlation_id or new_id().hex[:16]
        idempotency_key = idempotency_key or f"reprocess-{document_id}-{new_id().hex[:8]}"

        new_job = OCRJob(
            id=new_job_id,
            document_id=document_id,
            organization_id=organization_id,
            idempotency_key=idempotency_key,
            status="queued",
            schema_version=latest_job.schema_version,
            correlation_id=correlation_id,
            initiated_by_user_id=actor_user_id,
        )
        self._session.add(new_job)
        self._session.flush()

        # Update document processing status
        document = self._session.get(Document, document_id)
        if document:
            document.processing_status = "pending"

        # Enqueue preparing stage
        enqueue_job(
            self._session,
            job_type="truthocr.prepare",
            payload={
                "ocr_job_id": str(new_job_id),
                "document_id": str(document_id),
                "stage": "preparing",
            },
            correlation_id=correlation_id,
            idempotency_key=f"prepare-{new_job_id}",
        )

        # Audit event
        self._record_audit_event(
            document_id=document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="ocr.job.reprocess_triggered",
            reason_code=reason,
            correlation_id=correlation_id,
        )

        self._session.flush()

        return new_job_id

    # -------------------------------------------------------------------------
    # Helper Methods
    # -------------------------------------------------------------------------

    def _check_review_permission(self, actor_user_id: UUID, organization_id: UUID) -> None:
        if not self._auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability="extraction.correct",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="You do not have permission to review extractions.",
            )

    def _record_audit_event(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        event_type: str,
        reason_code: str,
        correlation_id: str,
    ) -> None:
        self._session.add(
            DocumentAuditEvent(
                document_id=document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type=event_type,
                outcome="success",
                correlation_id=correlation_id[:64],
                reason_code=reason_code,
            )
        )

    # -------------------------------------------------------------------------
    # Revision History
    # -------------------------------------------------------------------------

    def get_field_revision_history(
        self,
        field_extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> list[dict[str, Any]]:
        """Get complete revision history for a field."""
        field = self._get_field_for_review(field_extraction_id, organization_id)
        self._check_review_permission(actor_user_id, field.structured_extraction.organization_id)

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

        return [
            {
                "id": str(d.id),
                "revision": index,
                "action": d.action,
                "previous_value": d.previous_value,
                "corrected_value": d.corrected_value,
                "reviewer_user_id": str(d.reviewer_user_id),
                "note": d.note,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for index, d in enumerate(reversed(decisions), start=2)
        ]

    def get_extraction_revision_summary(
        self,
        extraction_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get revision summary for an entire extraction."""
        extraction = self._session.get(StructuredExtraction, extraction_id)
        if not extraction or extraction.organization_id != organization_id:
            raise AppError(status=404, code="extraction_not_found", title="Extraction not found")

        self._check_review_permission(actor_user_id, organization_id)

        from sqlalchemy import select

        fields = (
            self._session.execute(
                select(FieldExtraction).where(
                    FieldExtraction.structured_extraction_id == extraction_id
                )
            )
            .scalars()
            .all()
        )

        total_revisions = sum(f.revision - 1 for f in fields)
        corrected_fields = sum(1 for f in fields if f.corrected_value is not None)
        confirmed_fields = sum(1 for f in fields if f.validation_status == "valid")
        pending_fields = sum(1 for f in fields if f.validation_status == "pending")

        return {
            "extraction_id": str(extraction_id),
            "schema_name": extraction.schema_name,
            "total_fields": len(fields),
            "total_revisions": total_revisions,
            "corrected_fields": corrected_fields,
            "confirmed_fields": confirmed_fields,
            "pending_fields": pending_fields,
            "extraction_status": extraction.status,
        }
