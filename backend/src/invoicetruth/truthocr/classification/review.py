"""TruthOCR classification review and correction workflow.

P07-014 — Document Classification Review & Correction Workflow

STATUS: Implemented against the existing backend foundation.

Allows authorized users to:
- View the predicted document type
- Inspect the source document
- Review classification confidence
- Correct the document type
- Confirm or reject a classification
- Record the reviewer and timestamp
- Preserve the original prediction
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.truthocr.classification.engine import (
    validate_document_type,
)
from invoicetruth.truthocr.domain.errors import ReviewError
from invoicetruth.truthocr.domain.lifecycle import validate_classification_review_transition
from invoicetruth.truthocr.domain.models import DocumentClassification, ReviewDecision


@dataclass(frozen=True)
class ClassificationReviewResult:
    """Result of a classification review action."""

    classification_id: UUID
    previous_type: str | None
    corrected_type: str | None
    review_status: str
    action: str
    reviewer_user_id: UUID
    reviewed_at: Any


class ClassificationReviewService:
    """Service for managing classification review workflow."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def get_classification_for_review(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> DocumentClassification:
        """Get classification for review with authorization check."""
        classification = self._session.get(DocumentClassification, classification_id)
        if not classification:
            raise ReviewError(
                code="classification_not_found",
                title="Classification not found",
                detail=f"Classification '{classification_id}' not found",
                target_id=str(classification_id),
                target_type="classification",
            )

        # Verify document ownership
        from invoicetruth.db.models import Document

        document = self._session.get(Document, classification.document_id)
        if not document or document.organization_id != organization_id:
            raise AppError(
                status=404,
                code="classification_not_found",
                title="Classification not found",
                detail="The requested classification is unavailable.",
            )

        # Check permission
        if not self._auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability="extraction.correct",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="You do not have permission to review classifications.",
            )

        return classification

    def correct_classification(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        corrected_type: str,
        note: str | None = None,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Correct a document classification.

        Args:
            classification_id: Classification to correct
            organization_id: Tenant organization
            actor_user_id: User making the correction
            corrected_type: New document type
            note: Optional reviewer note
            correlation_id: Request correlation ID

        Returns:
            ClassificationReviewResult with updated classification
        """
        # Validate document type
        if not validate_document_type(corrected_type):
            raise ReviewError(
                code="invalid_document_type",
                title="Invalid document type",
                detail=f"'{corrected_type}' is not a supported document type",
                target_id=str(classification_id),
                target_type="classification",
            )

        # Get classification
        classification = self.get_classification_for_review(
            classification_id, organization_id, actor_user_id
        )

        # Validate review status transition
        validate_classification_review_transition(classification.review_status, "reviewed")

        previous_type = classification.corrected_type or classification.predicted_type

        # Apply correction
        classification.corrected_type = corrected_type
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = __import__("datetime").datetime.now(
            __import__("datetime").UTC
        )
        classification.correction_note = note
        classification.review_status = "reviewed"

        self._session.add(classification)

        # Record review decision
        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="correct",
            previous_value=previous_type,
            corrected_value=corrected_type,
            reviewer_user_id=actor_user_id,
            note=note,
        )
        self._session.add(decision)

        # Record audit event
        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.corrected",
                outcome="success",
                correlation_id=correlation_id[:64],
                reason_code="classification_corrected",
            )
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            previous_type=previous_type,
            corrected_type=corrected_type,
            review_status="reviewed",
            action="correct",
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
        """Confirm a classification as correct.

        Args:
            classification_id: Classification to confirm
            organization_id: Tenant organization
            actor_user_id: User confirming
            note: Optional confirmation note
            correlation_id: Request correlation ID

        Returns:
            ClassificationReviewResult
        """
        classification = self.get_classification_for_review(
            classification_id, organization_id, actor_user_id
        )

        validate_classification_review_transition(classification.review_status, "reviewed")

        previous_type = classification.corrected_type or classification.predicted_type

        classification.review_status = "reviewed"
        classification.corrected_by_user_id = actor_user_id
        classification.corrected_at = __import__("datetime").datetime.now(
            __import__("datetime").UTC
        )
        classification.correction_note = note
        # Keep predicted_type as confirmed (no corrected_type)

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

        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.confirmed",
                outcome="success",
                correlation_id=correlation_id[:64],
                reason_code="classification_confirmed",
            )
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            previous_type=previous_type,
            corrected_type=None,
            review_status="reviewed",
            action="confirm",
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
        """Reject a classification (mark as needing re-classification).

        Args:
            classification_id: Classification to reject
            organization_id: Tenant organization
            actor_user_id: User rejecting
            note: Optional rejection note
            correlation_id: Request correlation ID

        Returns:
            ClassificationReviewResult
        """
        classification = self.get_classification_for_review(
            classification_id, organization_id, actor_user_id
        )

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

        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.rejected",
                outcome="success",
                correlation_id=correlation_id[:64],
                reason_code="classification_rejected",
            )
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            previous_type=previous_type,
            corrected_type=None,
            review_status="review_required",
            action="reject",
            reviewer_user_id=actor_user_id,
            reviewed_at=__import__("datetime").datetime.now(__import__("datetime").UTC),
        )

    def start_review(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        correlation_id: str = "",
    ) -> ClassificationReviewResult:
        """Mark classification as in_review."""
        classification = self.get_classification_for_review(
            classification_id, organization_id, actor_user_id
        )

        validate_classification_review_transition(classification.review_status, "in_review")

        classification.review_status = "in_review"
        self._session.add(classification)

        decision = ReviewDecision(
            document_classification_id=classification_id,
            action="confirm",  # Starting review is a form of engagement
            previous_value=classification.predicted_type,
            corrected_value=None,
            reviewer_user_id=actor_user_id,
            note="Review started",
        )
        self._session.add(decision)

        from invoicetruth.db.models import DocumentAuditEvent

        self._session.add(
            DocumentAuditEvent(
                document_id=classification.document_id,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                event_type="classification.review_started",
                outcome="success",
                correlation_id=correlation_id[:64],
                reason_code="review_started",
            )
        )

        self._session.flush()

        return ClassificationReviewResult(
            classification_id=classification_id,
            previous_type=classification.predicted_type,
            corrected_type=None,
            review_status="in_review",
            action="start_review",
            reviewer_user_id=actor_user_id,
            reviewed_at=__import__("datetime").datetime.now(__import__("datetime").UTC),
        )

    def get_review_history(
        self,
        classification_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
    ) -> list[ReviewDecision]:
        """Get review history for a classification."""
        self.get_classification_for_review(classification_id, organization_id, actor_user_id)

        from sqlalchemy import select

        return list(
            self._session.execute(
                select(ReviewDecision)
                .where(ReviewDecision.document_classification_id == classification_id)
                .order_by(ReviewDecision.created_at.desc())
            )
            .scalars()
            .all()
        )


def review_classification_correction(
    session: Session,
    classification_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    corrected_type: str,
    note: str | None = None,
    correlation_id: str = "",
) -> ClassificationReviewResult:
    """Convenience function for classification correction."""
    service = ClassificationReviewService(session)
    return service.correct_classification(
        classification_id, organization_id, actor_user_id, corrected_type, note, correlation_id
    )


def review_classification_confirm(
    session: Session,
    classification_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    note: str | None = None,
    correlation_id: str = "",
) -> ClassificationReviewResult:
    """Convenience function for classification confirmation."""
    service = ClassificationReviewService(session)
    return service.confirm_classification(
        classification_id, organization_id, actor_user_id, note, correlation_id
    )


def review_classification_reject(
    session: Session,
    classification_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    note: str | None = None,
    correlation_id: str = "",
) -> ClassificationReviewResult:
    """Convenience function for classification rejection."""
    service = ClassificationReviewService(session)
    return service.reject_classification(
        classification_id, organization_id, actor_user_id, note, correlation_id
    )
