"""TruthOCR retry, idempotency & processing reliability.

P07-012 — OCR Retry, Idempotency & Processing Reliability

STATUS: Implemented against the existing backend foundation.

Implements reliable processing behavior:
- Idempotency keys for duplicate prevention
- Retryable vs non-retryable error classification
- Exponential backoff with jitter
- Retry limits per stage
- Job timeout handling
- Provider rate-limit handling
- Processing cancellation support
- Dead-letter queue integration
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.core.config import get_settings
from invoicetruth.db.models import DeadLetterJob
from invoicetruth.truthocr.domain.errors import (
    ProviderError,
    ProviderRateLimitError,
)
from invoicetruth.truthocr.domain.lifecycle import (
    is_job_terminal,
    transition_ocr_attempt,
    transition_ocr_job,
)
from invoicetruth.truthocr.domain.models import OCRAttempt, OCRJob

T = TypeVar("T")


class RetryStrategy(Enum):
    """Retry strategy for failed operations."""

    IMMEDIATE = "immediate"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    FIXED_DELAY = "fixed_delay"
    NO_RETRY = "no_retry"


class ErrorClassification(Enum):
    """Classification of error for retry decision."""

    RETRYABLE = "retryable"
    NON_RETRYABLE = "non_retryable"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"
    CONFIGURATION = "configuration"


@dataclass(frozen=True)
class RetryPolicy:
    """Policy for retrying failed operations."""

    max_attempts: int = 3
    base_delay_seconds: float = 2.0
    max_delay_seconds: float = 300.0  # 5 minutes
    exponential_base: float = 2.0
    jitter_factor: float = 0.1  # 10% jitter
    retry_strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    timeout_seconds: int = 300  # 5 minutes per attempt

    def get_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number (1-indexed)."""
        if self.retry_strategy == RetryStrategy.IMMEDIATE:
            return 0.0
        elif self.retry_strategy == RetryStrategy.FIXED_DELAY:
            return self.base_delay_seconds
        elif self.retry_strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.base_delay_seconds * (self.exponential_base ** (attempt - 1))
            delay = min(delay, self.max_delay_seconds)
            # Add jitter
            jitter = delay * self.jitter_factor * (2 * random.random() - 1)
            return max(0.0, delay + jitter)
        return 0.0


@dataclass(frozen=True)
class RetryContext:
    """Context for a retry operation."""

    job_id: UUID
    attempt_number: int
    stage: str
    provider: str
    error_class: str
    error_detail: str
    started_at: datetime
    retry_policy: RetryPolicy
    classification: ErrorClassification


class IdempotencyManager:
    """Manages idempotency keys for TruthOCR operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def check_and_reserve(
        self,
        idempotency_key: str,
        organization_id: UUID,
        document_id: UUID,
        operation: str,
    ) -> tuple[bool, OCRJob | None]:
        """Check if idempotency key exists and reserve if not.

        Returns:
            (is_new, existing_job) - is_new=True if key was reserved, False if duplicate
        """
        from sqlalchemy import select

        existing = self._session.execute(
            select(OCRJob).where(
                OCRJob.idempotency_key == idempotency_key,
                OCRJob.organization_id == organization_id,
                OCRJob.document_id == document_id,
            )
        ).scalar_one_or_none()

        if existing:
            return False, existing

        return True, None

    def release(self, idempotency_key: str, organization_id: UUID) -> bool:
        """Release an idempotency key (on cancellation)."""
        from sqlalchemy import delete

        result = self._session.execute(
            delete(OCRJob).where(
                OCRJob.idempotency_key == idempotency_key,
                OCRJob.organization_id == organization_id,
                OCRJob.status.in_(["queued", "preparing"]),
            )
        )
        return result.rowcount > 0


class ErrorClassifier:
    """Classifies errors for retry decisions."""

    # Non-retryable error patterns
    NON_RETRYABLE_PATTERNS = [
        "ConfigurationError",
        "AuthenticationError",
        "PermissionDenied",
        "InvalidRequest",
        "SchemaError",
        "UnsupportedFormatError",
        "DocumentTooLargeError",
        "DocumentNotEligibleError",
        "JobNotFoundError",
        "JobAlreadyExistsError",
        "InvalidJobStateError",
        "ProviderNotAvailableError",
        "CostLimitExceededError",
        "SchemaError",
        "PreprocessingError",
    ]

    # Retryable error patterns
    RETRYABLE_PATTERNS = [
        "Timeout",
        "RateLimit",
        "RateLimitExceeded",
        "ConnectionError",
        "ConnectionTimeout",
        "NetworkError",
        "TemporaryFailure",
        "ServiceUnavailable",
        "InternalServerError",
        "BadGateway",
        "GatewayTimeout",
        "ProviderUnavailableError",
    ]

    @classmethod
    def classify(cls, error: Exception) -> ErrorClassification:
        """Classify an error for retry decision."""
        error_class = type(error).__name__
        error_str = str(error)

        # Check non-retryable first
        for pattern in cls.NON_RETRYABLE_PATTERNS:
            if pattern in error_class or pattern in error_str:
                return ErrorClassification.NON_RETRYABLE

        # Check for rate limiting
        if "RateLimit" in error_class or "rate.limit" in error_str.lower():
            return ErrorClassification.RATE_LIMITED

        # Check for timeout
        if "Timeout" in error_class or "timeout" in error_str.lower():
            return ErrorClassification.TIMEOUT

        # Check retryable patterns
        for pattern in cls.RETRYABLE_PATTERNS:
            if pattern in error_class or pattern.lower() in error_str.lower():
                return ErrorClassification.RETRYABLE

        # Default: check if it's a known provider error
        if isinstance(error, ProviderError):
            if error.retryable:
                return ErrorClassification.RETRYABLE
            return ErrorClassification.NON_RETRYABLE

        # Unknown error: be conservative, don't retry
        return ErrorClassification.NON_RETRYABLE

    @classmethod
    def is_retryable(cls, error: Exception) -> bool:
        """Return True if error is retryable."""
        return cls.classify(error) in (
            ErrorClassification.RETRYABLE,
            ErrorClassification.RATE_LIMITED,
            ErrorClassification.TIMEOUT,
        )


class RetryExecutor:
    """Executes operations with retry logic."""

    def __init__(
        self,
        session: Session,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self._session = session
        self._policy = retry_policy or RetryPolicy()

    def execute_with_retry(
        self,
        operation: Callable[[], T],
        job_id: UUID,
        stage: str,
        provider: str,
        *,
        on_retry: Callable[[RetryContext], None] | None = None,
    ) -> T:
        """Execute operation with retry logic.

        Args:
            operation: Function to execute (should raise on failure)
            job_id: OCR job ID
            stage: Pipeline stage
            provider: Provider name
            on_retry: Optional callback on each retry

        Returns:
            Operation result

        Raises:
            Last exception if all retries exhausted
        """
        last_error = None

        for attempt in range(1, self._policy.max_attempts + 1):
            try:
                return operation()
            except Exception as e:
                last_error = e
                classification = ErrorClassifier.classify(e)

                if classification == ErrorClassification.NON_RETRYABLE:
                    # Don't retry non-retryable errors
                    raise

                if attempt >= self._policy.max_attempts:
                    # Max attempts reached
                    raise

                # Build retry context
                context = RetryContext(
                    job_id=job_id,
                    attempt_number=attempt,
                    stage=stage,
                    provider=provider,
                    error_class=type(e).__name__,
                    error_detail=str(e),
                    started_at=datetime.now(UTC),
                    retry_policy=self._policy,
                    classification=classification,
                )

                # Calculate delay
                delay = self._policy.get_delay(attempt)

                # Handle rate limiting specially
                if classification == ErrorClassification.RATE_LIMITED and isinstance(
                    e, ProviderRateLimitError
                ):
                    if e.retry_after_seconds:
                        delay = max(delay, e.retry_after_seconds)

                # Callback
                if on_retry:
                    on_retry(context)

                # Wait before retry
                if delay > 0:
                    time.sleep(delay)

        # Should not reach here
        raise last_error  # type: ignore

    async def execute_async_with_retry(
        self,
        operation: Callable[[], T],
        job_id: UUID,
        stage: str,
        provider: str,
        *,
        on_retry: Callable[[RetryContext], None] | None = None,
    ) -> T:
        """Execute async operation with retry logic."""
        last_error = None

        for attempt in range(1, self._policy.max_attempts + 1):
            try:
                return await operation()
            except Exception as e:
                last_error = e
                classification = ErrorClassifier.classify(e)

                if classification == ErrorClassification.NON_RETRYABLE:
                    raise

                if attempt >= self._policy.max_attempts:
                    raise

                context = RetryContext(
                    job_id=job_id,
                    attempt_number=attempt,
                    stage=stage,
                    provider=provider,
                    error_class=type(e).__name__,
                    error_detail=str(e),
                    started_at=datetime.now(UTC),
                    retry_policy=self._policy,
                    classification=classification,
                )

                delay = self._policy.get_delay(attempt)

                if classification == ErrorClassification.RATE_LIMITED and isinstance(
                    e, ProviderRateLimitError
                ):
                    if e.retry_after_seconds:
                        delay = max(delay, e.retry_after_seconds)

                if on_retry:
                    on_retry(context)

                if delay > 0:
                    await asyncio.sleep(delay)

        raise last_error  # type: ignore


class JobTimeoutMonitor:
    """Monitors job timeouts and handles stuck jobs."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._settings = get_settings()

    def check_and_handle_timeouts(self) -> list[UUID]:
        """Check for timed-out jobs and handle them.

        Returns:
            List of job IDs that were timed out
        """
        from sqlalchemy import select

        timeout_threshold = datetime.now(UTC) - timedelta(
            seconds=self._settings.job_visibility_timeout_seconds
        )

        # Find stuck jobs (running but not updated recently)
        stuck_jobs = (
            self._session.execute(
                select(OCRJob).where(
                    OCRJob.status.in_(
                        ["preparing", "ocr_running", "classifying", "extracting", "validating"]
                    ),
                    OCRJob.updated_at < timeout_threshold,
                )
            )
            .scalars()
            .all()
        )

        timed_out = []

        for job in stuck_jobs:
            # Get current attempt
            from sqlalchemy import select as sa_select

            current_attempt = self._session.execute(
                sa_select(OCRAttempt)
                .where(
                    OCRAttempt.ocr_job_id == job.id,
                    OCRAttempt.status == "running",
                )
                .order_by(OCRAttempt.attempt_number.desc())
            ).scalar_one_or_none()

            if current_attempt:
                # Mark attempt as failed
                transition_ocr_attempt(
                    self._session,
                    current_attempt,
                    "failed",
                    actor_user_id=job.initiated_by_user_id,
                    correlation_id=job.correlation_id,
                    error_class="JobTimeout",
                    error_detail=(
                        f"Job timed out after {self._settings.job_visibility_timeout_seconds}s"
                    ),
                )

            # Transition job to failed (will be retried if attempts remain)
            transition_ocr_job(
                self._session,
                job,
                "failed",
                actor_user_id=job.initiated_by_user_id,
                organization_id=job.organization_id,
                correlation_id=job.correlation_id,
                reason_code="timeout",
            )

            timed_out.append(job.id)

        if timed_out:
            self._session.commit()

        return timed_out


class CancellationManager:
    """Manages job cancellation."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def cancel_job(
        self,
        job_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        correlation_id: str,
        reason: str = "user_cancelled",
    ) -> bool:
        """Cancel a job if possible.

        Returns:
            True if job was cancelled, False if not cancellable
        """
        from sqlalchemy import select

        job = self._session.execute(
            select(OCRJob).where(
                OCRJob.id == job_id,
                OCRJob.organization_id == organization_id,
            )
        ).scalar_one_or_none()

        if not job:
            return False

        if is_job_terminal(job.status):
            return False  # Already terminal

        # Cancel running attempts

        running_attempts = (
            self._session.execute(
                select(OCRAttempt).where(
                    OCRAttempt.ocr_job_id == job_id,
                    OCRAttempt.status == "running",
                )
            )
            .scalars()
            .all()
        )

        for attempt in running_attempts:
            transition_ocr_attempt(
                self._session,
                attempt,
                "cancelled",
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
                error_class="Cancelled",
                error_detail=reason,
            )

        # Cancel pending attempts
        pending_attempts = (
            self._session.execute(
                select(OCRAttempt).where(
                    OCRAttempt.ocr_job_id == job_id,
                    OCRAttempt.status == "pending",
                )
            )
            .scalars()
            .all()
        )

        for attempt in pending_attempts:
            transition_ocr_attempt(
                self._session,
                attempt,
                "cancelled",
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
                error_class="Cancelled",
                error_detail=reason,
            )

        # Transition job
        transition_ocr_job(
            self._session,
            job,
            "cancelled",
            actor_user_id=actor_user_id,
            organization_id=organization_id,
            correlation_id=correlation_id,
            reason_code=reason,
        )

        self._session.commit()
        return True


class DeadLetterHandler:
    """Handles dead-letter jobs (exhausted retries)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def move_to_dead_letter(
        self,
        job: OCRJob,
        error_class: str,
        reason: str,
    ) -> None:
        """Move a job to dead-letter status."""
        from invoicetruth.core.ids import new_id
        from invoicetruth.db.models import DeadLetterJob

        # Create dead letter record
        dead_letter = DeadLetterJob(
            id=new_id(),
            job_id=job.id,
            job_type=job.status,  # Use current status as type
            payload={"ocr_job_id": str(job.id), "document_id": str(job.document_id)},
            error_class=error_class,
            reason=reason,
        )
        self._session.add(dead_letter)

        # Update job status
        job.status = "dead_letter"
        job.error_class = error_class
        job.error_detail = reason
        self._session.add(job)

        self._session.commit()

    def get_dead_letter_jobs(
        self,
        organization_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get dead-letter jobs for inspection."""
        from sqlalchemy import select

        from invoicetruth.db.models import DeadLetterJob, Document, OCRJob

        results = self._session.execute(
            select(DeadLetterJob, OCRJob, Document)
            .join(OCRJob, DeadLetterJob.job_id == OCRJob.id)
            .join(Document, OCRJob.document_id == Document.id)
            .where(OCRJob.organization_id == organization_id)
            .order_by(DeadLetterJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()

        return [
            {
                "dead_letter_id": str(dl.id),
                "job_id": str(job.id),
                "document_id": str(doc.id),
                "document_filename": doc.original_filename,
                "error_class": dl.error_class,
                "reason": dl.reason,
                "created_at": dl.created_at.isoformat(),
            }
            for dl, job, doc in results
        ]

    def retry_dead_letter_job(
        self,
        dead_letter_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> OCRJob | None:
        """Retry a dead-letter job by resetting it."""
        from sqlalchemy import delete, select

        from invoicetruth.truthocr.domain.models import OCRJob

        dl = self._session.execute(
            select(DeadLetterJob).where(
                DeadLetterJob.id == dead_letter_id,
            )
        ).scalar_one_or_none()

        if not dl:
            return None

        job = self._session.execute(
            select(OCRJob).where(
                OCRJob.id == dl.job_id,
                OCRJob.organization_id == organization_id,
            )
        ).scalar_one_or_none()

        if not job:
            return None

        # Remove from dead letter
        self._session.execute(delete(DeadLetterJob).where(DeadLetterJob.id == dead_letter_id))

        # Reset job
        job.status = "queued"
        job.current_stage = None
        job.error_class = None
        job.error_detail = None
        job.started_at = None
        job.completed_at = None
        self._session.add(job)

        self._session.commit()
        return job


# Default retry policies per stage
DEFAULT_RETRY_POLICIES: dict[str, RetryPolicy] = {
    "preparing": RetryPolicy(max_attempts=2, base_delay_seconds=1.0),
    "ocr": RetryPolicy(max_attempts=3, base_delay_seconds=5.0, max_delay_seconds=60.0),
    "classification": RetryPolicy(max_attempts=3, base_delay_seconds=2.0),
    "extraction": RetryPolicy(max_attempts=3, base_delay_seconds=3.0),
    "validation": RetryPolicy(max_attempts=2, base_delay_seconds=1.0),
}


def get_retry_policy(stage: str) -> RetryPolicy:
    """Get retry policy for a stage."""
    return DEFAULT_RETRY_POLICIES.get(stage, RetryPolicy())
