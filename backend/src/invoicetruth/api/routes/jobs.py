from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_correlation_id
from invoicetruth.db.session import get_session
from invoicetruth.jobs.contracts import FoundationPingPayload
from invoicetruth.jobs.repository import enqueue_job, get_job

router = APIRouter(prefix="/api/v1", tags=["jobs"])


def _require_authenticated_session(request: Request) -> None:
    """Keep user-facing job operations disabled until session auth is wired."""
    del request
    raise AppError(
        status=status.HTTP_401_UNAUTHORIZED,
        code="authentication_required",
        title="Authentication required",
        detail="A valid session is required.",
    )


class EnqueuePingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(default="ok", min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=8, max_length=128)


class JobAcceptedResponse(BaseModel):
    id: UUID
    job_type: str
    status: str
    correlation_id: str


class JobStatusResponse(BaseModel):
    id: UUID
    job_type: str
    status: str
    attempt_count: int
    result: dict | None = None


@router.post(
    "/jobs/foundation-ping",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=JobAcceptedResponse,
)
def enqueue_foundation_ping(
    body: EnqueuePingRequest,
    request: Request,
    session: Session = Depends(get_session),
) -> JobAcceptedResponse:
    _require_authenticated_session(request)
    payload = FoundationPingPayload(message=body.message)
    correlation_id = getattr(request.state, "correlation_id", new_correlation_id())
    job = enqueue_job(
        session,
        job_type="foundation.ping",
        payload=payload.model_dump(),
        correlation_id=correlation_id,
        idempotency_key=body.idempotency_key,
    )
    session.commit()
    return JobAcceptedResponse(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        correlation_id=job.correlation_id,
    )


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def read_job(
    job_id: UUID,
    request: Request,
    session: Session = Depends(get_session),
) -> JobStatusResponse:
    _require_authenticated_session(request)
    job = get_job(session, job_id)
    if job is None:
        raise AppError(
            status=404,
            code="resource_not_found",
            title="Resource not found",
            detail="The requested resource was not found.",
        )
    return JobStatusResponse(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        attempt_count=job.attempt_count,
        result=job.result,
    )
