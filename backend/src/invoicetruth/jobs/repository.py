from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, select, text, update
from sqlalchemy.orm import Session

from invoicetruth.core.ids import new_id
from invoicetruth.db.models import DeadLetterJob, InboxMessage, Job, OutboxMessage
from invoicetruth.jobs.contracts import JobEnvelope

FOUNDATION_QUEUE = "foundation"


def enqueue_job(
    session: Session,
    *,
    job_type: str,
    payload: dict[str, Any],
    correlation_id: str,
    idempotency_key: str,
) -> Job:
    if job_type.startswith("truthocr."):
        payload = dict(payload)
        raw_ocr_job_id = payload.get("ocr_job_id")
        if not raw_ocr_job_id:
            raise ValueError("TruthOCR jobs require a persisted OCR job reference")
        from uuid import UUID

        from invoicetruth.identity.tenant_context import set_database_tenant_context
        from invoicetruth.truthocr.domain.models import OCRJob

        ocr_job = session.get(OCRJob, UUID(str(raw_ocr_job_id)))
        if ocr_job is None:
            raise ValueError("TruthOCR job reference is unavailable in the active tenant")
        supplied_organization_id = payload.get("organization_id")
        if supplied_organization_id and str(supplied_organization_id) != str(
            ocr_job.organization_id
        ):
            raise ValueError("TruthOCR job tenant does not match its persisted record")
        set_database_tenant_context(session, ocr_job.organization_id)
        payload["organization_id"] = str(ocr_job.organization_id)

    existing = session.scalar(select(Job).where(Job.idempotency_key == idempotency_key))
    if existing is not None:
        return existing

    job = Job(
        id=new_id(),
        job_type=job_type,
        status="queued",
        schema_version="1",
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        payload=payload,
        attempt_count=0,
        available_at=datetime.now(UTC),
    )
    envelope = JobEnvelope(
        job_id=job.id,
        job_type=job.job_type,
        correlation_id=job.correlation_id,
        idempotency_key=job.idempotency_key,
        payload=job.payload,
    )
    outbox = OutboxMessage(
        id=new_id(),
        job_id=job.id,
        queue_name=FOUNDATION_QUEUE,
        payload=envelope.model_dump(mode="json"),
    )
    session.add_all([job, outbox])
    session.flush()
    return job


def claim_next_job(
    session: Session, *, worker_id: str, visibility_timeout_seconds: int
) -> Job | None:
    now = datetime.now(UTC)
    claimed_id = session.execute(
        text(
            """
            SELECT id
            FROM jobs
            WHERE status IN ('queued', 'retry')
              AND available_at <= :now
            ORDER BY created_at
            FOR UPDATE SKIP LOCKED
            LIMIT 1
            """
        ),
        {"now": now},
    ).scalar_one_or_none()
    if claimed_id is None:
        return None
    job = session.get(Job, claimed_id)
    if job is None:
        return None
    job.status = "running"
    job.locked_at = now
    job.locked_by = worker_id
    job.attempt_count += 1
    job.available_at = now + timedelta(seconds=visibility_timeout_seconds)
    session.flush()
    return job


def mark_published(session: Session, job_id: uuid.UUID) -> None:
    session.execute(
        update(OutboxMessage)
        .where(OutboxMessage.job_id == job_id, OutboxMessage.published_at.is_(None))
        .values(published_at=datetime.now(UTC))
    )


def record_inbox(session: Session, job: Job) -> bool:
    existing = session.scalar(
        select(InboxMessage).where(InboxMessage.idempotency_key == job.idempotency_key)
    )
    if existing is not None and job.status == "completed":
        return False
    if existing is None:
        session.add(InboxMessage(id=new_id(), idempotency_key=job.idempotency_key, job_id=job.id))
    return True


def complete_job(session: Session, job: Job, result: dict[str, Any]) -> None:
    job.status = "completed"
    job.result = result
    job.last_error_class = None
    job.locked_at = None
    job.locked_by = None


def fail_job(
    session: Session, job: Job, *, error_class: str, reason: str, max_attempts: int
) -> None:
    if job.attempt_count >= max_attempts:
        job.status = "dead_letter"
        session.add(
            DeadLetterJob(
                id=new_id(),
                job_id=job.id,
                job_type=job.job_type,
                payload=job.payload,
                error_class=error_class,
                reason=reason,
            )
        )
    else:
        job.status = "retry"
        job.available_at = datetime.now(UTC) + timedelta(seconds=2**job.attempt_count)
    job.last_error_class = error_class
    job.locked_at = None
    job.locked_by = None


def get_job(session: Session, job_id: uuid.UUID) -> Job | None:
    statement: Select[tuple[Job]] = select(Job).where(Job.id == job_id)
    return session.scalar(statement)
