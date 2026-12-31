"""EntityLink domain errors.

P08-002 — EntityLink Domain Model & Identity Architecture

STATUS: Implemented against the existing backend foundation.

Defines domain-specific exceptions for EntityLink operations.
"""

from __future__ import annotations

from uuid import UUID

from invoicetruth.core.errors import AppError


class EntityNotEligibleError(AppError):
    """Raised when an entity or document is not eligible for processing."""

    def __init__(
        self,
        code: str,
        title: str,
        detail: str,
        status: int = 409,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


class JobAlreadyExistsError(AppError):
    """Raised when a job with the same idempotency key already exists."""

    def __init__(
        self,
        document_id: str,
        existing_job_id: str,
    ) -> None:
        super().__init__(
            status=409,
            code="job_already_exists",
            title="Job already exists",
            detail=f"Document {document_id} already has a processing job: {existing_job_id}",
        )


class JobNotFoundError(AppError):
    """Raised when an EntityLink job is not found."""

    def __init__(
        self,
        job_id: str | UUID,
    ) -> None:
        super().__init__(
            status=404,
            code="job_not_found",
            title="EntityLink job not found",
            detail=f"EntityLink job {job_id} not found",
        )


class InvalidJobStateError(AppError):
    """Raised when a job is in an invalid state for the requested operation."""

    def __init__(
        self,
        job_id: str,
        current_state: str,
        required_state: list[str] | str,
        operation: str,
    ) -> None:
        required = [required_state] if isinstance(required_state, str) else required_state
        super().__init__(
            status=409,
            code="invalid_job_state",
            title="Invalid job state",
            detail=(
                f"Job {job_id} is in state '{current_state}', "
                f"but '{operation}' requires state(s): "
                f"{', '.join(required)}"
            ),
        )


class DocumentNotEligibleError(AppError):
    """Raised when a document is not eligible for EntityLink processing."""

    def __init__(
        self,
        code: str,
        title: str,
        detail: str,
        status: int = 409,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


class EntityNotFoundError(AppError):
    """Raised when an entity is not found."""

    def __init__(self, entity_id: UUID) -> None:
        super().__init__(
            status=404,
            code="entity_not_found",
            title="Entity not found",
            detail=f"Entity {entity_id} not found",
        )


class EntityConflictError(AppError):
    """Raised when there's a conflict between entities."""

    def __init__(
        self,
        message: str,
    ) -> None:
        super().__init__(
            status=409,
            code="entity_conflict",
            title="Entity conflict",
            detail=message,
        )
