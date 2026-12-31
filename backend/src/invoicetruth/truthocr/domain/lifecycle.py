"""TruthOCR processing lifecycle validation.

P07-002 — TruthOCR Domain Model & Processing Lifecycle

STATUS: Implemented against the existing backend foundation.

Defines the OCR processing lifecycle state machine, separate from DocumentHub's
document lifecycle. State transitions are explicit and validated. Invalid
transitions are rejected. Processing history can be inspected. Reprocessing
does not destroy previous results.

Lifecycle:
QUEUED → PREPARING → OCR_RUNNING → TEXT_READY → CLASSIFYING → EXTRACTING
→ VALIDATING → REVIEW_REQUIRED / COMPLETED

Failure states: FAILED, CANCELLED (terminal)
Retry transitions: FAILED → PREPARING (with incremented attempt)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.db.models import DocumentAuditEvent


class OCRJobLifecycleError(AppError):
    """Raised when an OCR job lifecycle transition is invalid or unauthorized."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 409,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


# Valid OCR job status values
OCR_JOB_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "queued",
        "preparing",
        "ocr_running",
        "text_ready",
        "classifying",
        "extracting",
        "validating",
        "review_required",
        "completed",
        "failed",
        "cancelled",
    }
)

# Valid OCR attempt status values
OCR_ATTEMPT_STATUSES: Final[frozenset[str]] = frozenset(
    {"pending", "running", "completed", "failed", "cancelled"}
)

# Valid pipeline stages
PIPELINE_STAGES: Final[frozenset[str]] = frozenset(
    {"preparing", "ocr", "classification", "extraction", "validation", "review"}
)

# Valid job transitions: current_status -> set of valid target statuses
VALID_JOB_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "queued": frozenset({"preparing", "cancelled"}),
    "preparing": frozenset({"ocr_running", "failed", "cancelled"}),
    "ocr_running": frozenset({"text_ready", "failed", "cancelled"}),
    "text_ready": frozenset({"classifying", "failed", "cancelled"}),
    "classifying": frozenset({"extracting", "failed", "cancelled"}),
    "extracting": frozenset({"validating", "failed", "cancelled"}),
    "validating": frozenset({"review_required", "completed", "failed", "cancelled"}),
    "review_required": frozenset({"completed", "failed", "cancelled"}),
    "completed": frozenset(),  # Terminal success state
    "failed": frozenset({"preparing"}),  # Retry transitions back to preparing
    "cancelled": frozenset(),  # Terminal cancellation state
}

# Valid attempt transitions
VALID_ATTEMPT_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "pending": frozenset({"running", "cancelled"}),
    "running": frozenset({"completed", "failed", "cancelled"}),
    "completed": frozenset(),  # Terminal
    "failed": frozenset(),  # Terminal (retry creates new attempt)
    "cancelled": frozenset(),  # Terminal
}

# Valid classification review status transitions
VALID_CLASSIFICATION_REVIEW_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "unreviewed": frozenset({"in_review", "review_required"}),
    "in_review": frozenset({"reviewed", "unreviewed"}),
    "review_required": frozenset({"in_review", "reviewed"}),
    "reviewed": frozenset({"unreviewed"}),  # Can reopen review
}

# Valid field validation status transitions
VALID_FIELD_VALIDATION_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "pending": frozenset({"valid", "warning", "invalid", "requires_review"}),
    "valid": frozenset({"warning", "invalid", "requires_review"}),  # Re-validation
    "warning": frozenset({"valid", "invalid", "requires_review"}),
    "invalid": frozenset({"valid", "warning", "requires_review"}),
    "requires_review": frozenset({"valid", "warning", "invalid"}),  # After review
}


@dataclass(frozen=True)
class OCRJobTransitionResult:
    """Result of a validated OCR job lifecycle transition."""

    job_id: UUID
    previous_status: str
    new_status: str
    previous_stage: str | None
    new_stage: str | None
    actor_user_id: UUID
    organization_id: UUID
    correlation_id: str


@dataclass(frozen=True)
class OCRAttemptTransitionResult:
    """Result of a validated OCR attempt transition."""

    attempt_id: UUID
    previous_status: str
    new_status: str
    actor_user_id: UUID | None
    correlation_id: str


def validate_job_transition(current_status: str, target_status: str) -> None:
    """Validate that an OCR job status transition is allowed.

    Raises OCRJobLifecycleError if the transition is invalid.
    """
    if current_status not in OCR_JOB_STATUSES:
        raise OCRJobLifecycleError(
            code="invalid_ocr_job_status",
            title="Invalid OCR job status",
            detail=f"Current status '{current_status}' is not a valid OCR job status.",
        )

    if target_status not in OCR_JOB_STATUSES:
        raise OCRJobLifecycleError(
            code="invalid_ocr_job_status",
            title="Invalid OCR job status",
            detail=f"Target status '{target_status}' is not a valid OCR job status.",
        )

    allowed_targets = VALID_JOB_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed_targets:
        raise OCRJobLifecycleError(
            code="ocr_job_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"OCR job transition from '{current_status}' to '{target_status}' "
                "is not a valid lifecycle transition."
            ),
        )


def validate_attempt_transition(current_status: str, target_status: str) -> None:
    """Validate that an OCR attempt status transition is allowed."""
    if current_status not in OCR_ATTEMPT_STATUSES:
        raise OCRJobLifecycleError(
            code="invalid_ocr_attempt_status",
            title="Invalid OCR attempt status",
            detail=f"Current attempt status '{current_status}' is not valid.",
        )

    if target_status not in OCR_ATTEMPT_STATUSES:
        raise OCRJobLifecycleError(
            code="invalid_ocr_attempt_status",
            title="Invalid OCR attempt status",
            detail=f"Target attempt status '{target_status}' is not valid.",
        )

    allowed_targets = VALID_ATTEMPT_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed_targets:
        raise OCRJobLifecycleError(
            code="ocr_attempt_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"OCR attempt transition from '{current_status}' "
                f"to '{target_status}' is not allowed."
            ),
        )


def validate_classification_review_transition(current_status: str, target_status: str) -> None:
    """Validate a classification review status transition."""
    if current_status not in VALID_CLASSIFICATION_REVIEW_TRANSITIONS:
        raise OCRJobLifecycleError(
            code="invalid_review_status",
            title="Invalid review status",
            detail=f"Current review status '{current_status}' is not valid.",
        )

    if target_status not in VALID_CLASSIFICATION_REVIEW_TRANSITIONS:
        raise OCRJobLifecycleError(
            code="invalid_review_status",
            title="Invalid review status",
            detail=f"Target review status '{target_status}' is not valid.",
        )

    allowed_targets = VALID_CLASSIFICATION_REVIEW_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed_targets:
        raise OCRJobLifecycleError(
            code="review_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"Classification review transition from '{current_status}' "
                f"to '{target_status}' is not allowed."
            ),
        )


def validate_field_validation_transition(current_status: str, target_status: str) -> None:
    """Validate a field validation status transition."""
    if current_status not in VALID_FIELD_VALIDATION_TRANSITIONS:
        raise OCRJobLifecycleError(
            code="invalid_validation_status",
            title="Invalid validation status",
            detail=f"Current validation status '{current_status}' is not valid.",
        )

    if target_status not in VALID_FIELD_VALIDATION_TRANSITIONS:
        raise OCRJobLifecycleError(
            code="invalid_validation_status",
            title="Invalid validation status",
            detail=f"Target validation status '{target_status}' is not valid.",
        )

    allowed_targets = VALID_FIELD_VALIDATION_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed_targets:
        raise OCRJobLifecycleError(
            code="validation_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"Field validation transition from '{current_status}' "
                f"to '{target_status}' is not allowed."
            ),
        )


# Stage mapping for job status -> current_stage
STATUS_TO_STAGE: Final[dict[str, str | None]] = {
    "queued": None,
    "preparing": "preparing",
    "ocr_running": "ocr",
    "text_ready": "ocr",  # Stage complete, awaiting next
    "classifying": "classification",
    "extracting": "extraction",
    "validating": "validation",
    "review_required": "review",
    "completed": None,
    "failed": None,
    "cancelled": None,
}


def transition_ocr_job(
    session: Session,
    job,  # OCRJob instance
    target_status: str,
    *,
    actor_user_id: UUID,
    organization_id: UUID,
    correlation_id: str,
    reason_code: str | None = None,
) -> OCRJobTransitionResult:
    """Validate and apply an OCR job lifecycle transition.

    The transition is applied within the caller's transaction; the caller
    is responsible for committing. An audit event is appended to the session.

    Args:
        session: SQLAlchemy session (caller manages commit/rollback).
        job: OCRJob model instance to transition.
        target_status: Target job status.
        actor_user_id: ID of the user/system initiating the transition.
        organization_id: Tenant organization ID.
        correlation_id: Request correlation identifier.
        reason_code: Optional safe reason code (max 64 chars, alphanumeric/._-).

    Returns:
        OCRJobTransitionResult with transition details.

    Raises:
        OCRJobLifecycleError: If the transition is invalid.
        ValueError: If reason_code is invalid.
    """
    if reason_code is not None and (
        len(reason_code) > 64
        or not reason_code
        or not all(c.isalnum() or c in "._-" for c in reason_code)
    ):
        raise ValueError("Audit reason must be a safe code of at most 64 alphanumeric characters.")

    if job.organization_id != organization_id:
        raise OCRJobLifecycleError(
            code="job_unavailable",
            title="Job unavailable",
            detail="The requested OCR job is unavailable.",
            status=404,
        )

    current_status = job.status
    validate_job_transition(current_status, target_status)

    previous_status = job.status
    previous_stage = STATUS_TO_STAGE.get(current_status)
    new_stage = STATUS_TO_STAGE.get(target_status)

    # Apply transition
    job.status = target_status
    job.current_stage = new_stage
    if target_status in ("preparing", "ocr_running", "classifying", "extracting", "validating"):
        if job.started_at is None:
            job.started_at = datetime.now(UTC)
    if target_status in ("completed", "failed", "cancelled"):
        job.completed_at = datetime.now(UTC)
    if target_status == "failed":
        # error_class and error_detail should be set by caller before transition
        pass

    session.add(job)

    # Record audit event
    session.add(
        DocumentAuditEvent(
            document_id=job.document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type="ocr.job.transitioned",
            outcome="success",
            correlation_id=correlation_id[:64],
            reason_code=reason_code,
        )
    )

    return OCRJobTransitionResult(
        job_id=job.id,
        previous_status=previous_status,
        new_status=target_status,
        previous_stage=previous_stage,
        new_stage=new_stage,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        correlation_id=correlation_id,
    )


def transition_ocr_attempt(
    session: Session,
    attempt,  # OCRAttempt instance
    target_status: str,
    *,
    actor_user_id: UUID | None = None,
    correlation_id: str,
    error_class: str | None = None,
    error_detail: str | None = None,
) -> OCRAttemptTransitionResult:
    """Validate and apply an OCR attempt status transition."""
    current_status = attempt.status
    validate_attempt_transition(current_status, target_status)

    previous_status = attempt.status
    attempt.status = target_status

    now = datetime.now(UTC)
    if target_status == "running" and attempt.started_at is None:
        attempt.started_at = now
    if target_status in ("completed", "failed", "cancelled"):
        attempt.completed_at = now
    if target_status == "failed":
        attempt.error_class = error_class
        attempt.error_detail = error_detail

    session.add(attempt)

    return OCRAttemptTransitionResult(
        attempt_id=attempt.id,
        previous_status=previous_status,
        new_status=target_status,
        actor_user_id=actor_user_id,
        correlation_id=correlation_id,
    )


def is_job_transition_allowed(current_status: str, target_status: str) -> bool:
    """Return True if the job transition is allowed, False otherwise."""
    try:
        validate_job_transition(current_status, target_status)
    except OCRJobLifecycleError:
        return False
    return True


def is_attempt_transition_allowed(current_status: str, target_status: str) -> bool:
    """Return True if the attempt transition is allowed, False otherwise."""
    try:
        validate_attempt_transition(current_status, target_status)
    except OCRJobLifecycleError:
        return False
    return True


def get_valid_job_transitions(current_status: str) -> frozenset[str]:
    """Return the set of valid target statuses for a given current job status."""
    return VALID_JOB_TRANSITIONS.get(current_status, frozenset())


def get_valid_attempt_transitions(current_status: str) -> frozenset[str]:
    """Return the set of valid target statuses for a given current attempt status."""
    return VALID_ATTEMPT_TRANSITIONS.get(current_status, frozenset())


# Terminal statuses
TERMINAL_JOB_STATUSES: Final[frozenset[str]] = frozenset({"completed", "failed", "cancelled"})
TERMINAL_ATTEMPT_STATUSES: Final[frozenset[str]] = frozenset({"completed", "failed", "cancelled"})


def is_job_terminal(status: str) -> bool:
    """Return True if the job status is terminal."""
    return status in TERMINAL_JOB_STATUSES


def is_attempt_terminal(status: str) -> bool:
    """Return True if the attempt status is terminal."""
    return status in TERMINAL_ATTEMPT_STATUSES


def can_retry_job(status: str) -> bool:
    """Return True if a job in this status can be retried."""
    return status == "failed"
