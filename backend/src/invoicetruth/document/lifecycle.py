"""Document lifecycle validation utilities.

P06-002 — Document Lifecycle, Status Model & Business Rules

STATUS: Implemented against the existing backend foundation.

This module validates document lifecycle status transitions. It enforces:

- Valid state transitions per the documented matrix
- Transition ownership and required permissions
- No self-assigned privileges
- Append-only audit event recording

No document passwords, tokens, or sensitive document content is logged.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import DocumentAuditEvent

if TYPE_CHECKING:
    from invoicetruth.db.models import Document


class DocumentLifecycleError(AppError):
    """Raised when a document lifecycle transition is invalid or unauthorized."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 409,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


# Valid lifecycle status values
LIFECYCLE_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "pending_upload",
        "uploading",
        "uploaded",
        "upload_failed",
        "processing",
        "processing_failed",
        "ready",
        "archived",
        "deleted",
    }
)

# Valid processing status values (independent of lifecycle status)
PROCESSING_STATUSES: Final[frozenset[str]] = frozenset(
    {"pending", "processing", "completed", "failed"}
)

# Valid review status values (independent of lifecycle status)
REVIEW_STATUSES: Final[frozenset[str]] = frozenset(
    {"unreviewed", "in_review", "reviewed", "review_required"}
)

# Valid lifecycle transitions: current_status -> set of valid target statuses
VALID_TRANSITIONS: Final[dict[str, frozenset[str]]] = {
    "pending_upload": frozenset({"uploading", "upload_failed"}),
    "uploading": frozenset({"uploaded", "upload_failed"}),
    "upload_failed": frozenset({"uploading"}),
    "uploaded": frozenset({"processing", "ready"}),
    "processing": frozenset({"ready", "processing_failed"}),
    "processing_failed": frozenset({"processing", "ready"}),
    "ready": frozenset({"archived", "deleted"}),
    "archived": frozenset({"deleted"}),
    "deleted": frozenset(),  # No valid transitions from deleted
}

# Transition ownership: (current, target) -> required permission or None (system)
TRANSITION_OWNERSHIP: Final[dict[tuple[str, str], str | None]] = {
    ("pending_upload", "uploading"): None,
    ("pending_upload", "upload_failed"): None,
    ("uploading", "uploaded"): None,
    ("uploading", "upload_failed"): None,
    ("upload_failed", "uploading"): "document.upload",
    ("uploaded", "processing"): "document.upload",
    ("uploaded", "ready"): "document.upload",
    ("processing", "ready"): None,
    ("processing", "processing_failed"): None,
    ("processing_failed", "processing"): "document.manage",
    ("processing_failed", "ready"): "document.manage",
    ("ready", "archived"): "document.manage",
    ("ready", "deleted"): "document.manage",
    ("archived", "deleted"): "document.manage",
}


@dataclass(frozen=True)
class LifecycleTransitionResult:
    """Result of a validated lifecycle transition."""

    document_id: UUID
    previous_status: str
    new_status: str
    actor_user_id: UUID
    organization_id: UUID
    correlation_id: str


def validate_transition(
    current_status: str,
    target_status: str,
    actor_permissions: set[str],
) -> None:
    """Validate that a lifecycle status transition is allowed.

    Raises DocumentLifecycleError if the transition is invalid or the actor
    lacks the required permission.
    """
    if current_status not in LIFECYCLE_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_lifecycle_status",
            title="Invalid lifecycle status",
            detail=f"Current status '{current_status}' is not a valid lifecycle status.",
        )

    if target_status not in LIFECYCLE_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_lifecycle_status",
            title="Invalid lifecycle status",
            detail=f"Target status '{target_status}' is not a valid lifecycle status.",
        )

    allowed_targets = VALID_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed_targets:
        raise DocumentLifecycleError(
            code="document_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"Transition from '{current_status}' to '{target_status}' "
                "is not a valid document lifecycle transition."
            ),
        )

    required_permission = TRANSITION_OWNERSHIP.get((current_status, target_status))
    if required_permission is not None and required_permission not in actor_permissions:
        raise DocumentLifecycleError(
            code="permission_denied",
            title="Permission denied",
            detail=(
                f"Transitioning document from '{current_status}' to "
                f"'{target_status}' requires permission '{required_permission}'."
            ),
        )


def validate_processing_status(
    current_processing_status: str,
    target_processing_status: str,
) -> None:
    """Validate a processing status transition.

    Processing status is independent of lifecycle status.
    """
    if current_processing_status not in PROCESSING_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_processing_status",
            title="Invalid processing status",
            detail=(f"Current processing status '{current_processing_status}' is not valid."),
        )

    if target_processing_status not in PROCESSING_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_processing_status",
            title="Invalid processing status",
            detail=(f"Target processing status '{target_processing_status}' is not valid."),
        )

    valid_processing_transitions: Final[dict[str, frozenset[str]]] = {
        "pending": frozenset({"processing"}),
        "processing": frozenset({"completed", "failed"}),
        "failed": frozenset({"processing"}),
        "completed": frozenset(),  # Completed processing cannot transition further
    }

    allowed_targets = valid_processing_transitions.get(current_processing_status, frozenset())
    if target_processing_status not in allowed_targets:
        raise DocumentLifecycleError(
            code="document_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"Processing status transition from '{current_processing_status}' "
                f"to '{target_processing_status}' is not allowed."
            ),
        )


def validate_review_status(
    current_review_status: str,
    target_review_status: str,
) -> None:
    """Validate a review status transition.

    Review status is independent of lifecycle status.
    """
    valid_review_transitions: Final[dict[str, frozenset[str]]] = {
        "unreviewed": frozenset({"in_review", "review_required"}),
        "in_review": frozenset({"reviewed", "unreviewed"}),
        "review_required": frozenset({"in_review", "reviewed"}),
        "reviewed": frozenset({"unreviewed"}),
    }

    if current_review_status not in REVIEW_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_review_status",
            title="Invalid review status",
            detail=(f"Current review status '{current_review_status}' is not valid."),
        )

    if target_review_status not in REVIEW_STATUSES:
        raise DocumentLifecycleError(
            code="invalid_review_status",
            title="Invalid review status",
            detail=(f"Target review status '{target_review_status}' is not valid."),
        )

    allowed_targets = valid_review_transitions.get(current_review_status, frozenset())
    if target_review_status not in allowed_targets:
        raise DocumentLifecycleError(
            code="document_transition_not_allowed",
            title="Transition not allowed",
            detail=(
                f"Review status transition from '{current_review_status}' "
                f"to '{target_review_status}' is not allowed."
            ),
        )


def _resolve_actor_permissions(
    session: Session,
    actor_user_id: UUID,
    organization_id: UUID,
) -> set[str]:
    """Resolve the effective permissions for an actor in an organization.

    Queries the database for all capabilities granted to the actor through
    their active membership in the organization.
    """
    auth_service = AuthorizationService(session)

    # All known permission strings that could be required for document
    # lifecycle transitions. Query each one to build the actor's set.
    all_permissions = frozenset(
        {
            "document.upload",
            "document.read",
            "document.manage",
        }
    )

    return {
        perm
        for perm in all_permissions
        if auth_service.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability=perm,
        )
    }


def transition_document(
    session: Session,
    document: Document,
    target_status: str,
    *,
    actor_user_id: UUID,
    organization_id: UUID,
    correlation_id: str,
    reason_code: str | None = None,
) -> LifecycleTransitionResult:
    """Validate and apply a document lifecycle transition.

    The transition is applied within the caller's transaction; the caller is
    responsible for committing. An audit event is appended to the session.

    Args:
        session: SQLAlchemy session (caller manages commit/rollback).
        document: Document model instance to transition.
        target_status: Target lifecycle status.
        actor_user_id: ID of the user initiating the transition.
        organization_id: Tenant organization ID.
        correlation_id: Request correlation identifier.
        reason_code: Optional safe reason code (max 64 chars, alphanumeric/._-).

    Returns:
        LifecycleTransitionResult with transition details.

    Raises:
        DocumentLifecycleError: If the transition is invalid or unauthorized.
        ValueError: If reason_code is invalid.
    """
    if reason_code is not None and (
        len(reason_code) > 64
        or not reason_code
        or not all(character.isalnum() or character in "._-" for character in reason_code)
    ):
        raise ValueError("Audit reason must be a safe code of at most 64 alphanumeric characters.")

    current_status = document.lifecycle_status
    if document.organization_id != organization_id:
        raise DocumentLifecycleError(
            code="document_unavailable",
            title="Document unavailable",
            detail="The requested document is unavailable.",
            status=404,
        )

    # Resolve actor permissions through their active membership
    actor_permissions = _resolve_actor_permissions(session, actor_user_id, organization_id)

    # Validate transition
    validate_transition(current_status, target_status, actor_permissions)

    # Apply transition
    previous_status = document.lifecycle_status
    document.lifecycle_status = target_status
    session.add(document)

    # Record audit event
    session.add(
        DocumentAuditEvent(
            document_id=document.id,
            event_type="document.lifecycle.transitioned",
            outcome="success",
            correlation_id=correlation_id[:64],
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            reason_code=reason_code,
        )
    )

    return LifecycleTransitionResult(
        document_id=document.id,
        previous_status=previous_status,
        new_status=target_status,
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        correlation_id=correlation_id,
    )


def is_transition_allowed(
    current_status: str,
    target_status: str,
    actor_permissions: set[str],
) -> bool:
    """Return True if the transition is allowed, False otherwise.

    Does not raise; useful for UI enable/disable logic.
    """
    try:
        validate_transition(current_status, target_status, actor_permissions)
    except DocumentLifecycleError:
        return False
    return True


def get_valid_transitions(current_status: str) -> frozenset[str]:
    """Return the set of valid target statuses for a given current status."""
    return VALID_TRANSITIONS.get(current_status, frozenset())
