from __future__ import annotations

import signal
import time
from typing import Any

from invoicetruth.core.config import Settings
from invoicetruth.core.ids import new_correlation_id
from invoicetruth.core.logging import get_logger
from invoicetruth.db.session import configure_session
from invoicetruth.jobs import repository
from invoicetruth.jobs.handlers import dispatch

_shutdown = False


def _handle_signal(_signum: int, _frame: Any) -> None:
    global _shutdown
    _shutdown = True


def process_one(settings: Settings, worker_id: str) -> bool:
    factory = configure_session(settings)
    session = factory()
    try:
        job = repository.claim_next_job(
            session,
            worker_id=worker_id,
            visibility_timeout_seconds=settings.job_visibility_timeout_seconds,
        )
        if job is None:
            session.commit()
            return False
        logger = get_logger(
            job_id=str(job.id),
            job_type=job.job_type,
            correlation_id=job.correlation_id,
            attempt_number=job.attempt_count,
        )
        if not repository.record_inbox(session, job):
            repository.complete_job(session, job, job.result or {"duplicate": True})
            session.commit()
            return True
        try:
            result = dispatch(job, session)
            repository.complete_job(session, job, result)
            repository.mark_published(session, job.id)
            session.commit()
            logger.info("job_completed", outcome="completed")
        except Exception as exc:
            retryable = getattr(exc, "retryable", True)
            session.rollback()
            job = repository.get_job(session, job.id)
            if job is not None:
                repository.fail_job(
                    session,
                    job,
                    error_class=type(exc).__name__,
                    reason="Job handler failed",
                    max_attempts=(settings.job_max_attempts if retryable else job.attempt_count),
                )
                session.commit()
            logger.error("job_failed", error_class=type(exc).__name__, retryable=retryable)
        return True
    finally:
        session.close()


def run_worker(settings: Settings) -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    worker_id = f"{settings.service_name}-{new_correlation_id()[:8]}"
    logger = get_logger(worker_id=worker_id)
    logger.info("worker_started")
    while not _shutdown:
        processed = process_one(settings, worker_id)
        if not processed:
            time.sleep(settings.worker_poll_interval_seconds)
    logger.info("worker_stopped")
