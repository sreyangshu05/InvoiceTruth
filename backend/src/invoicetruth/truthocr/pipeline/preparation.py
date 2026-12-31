"""TruthOCR processing preparation service.

P07-005 — Document Eligibility, Preflight & Processing Preparation

STATUS: Implemented against the existing backend foundation.

Orchestrates the preparation stage:
1. Validates document eligibility
2. Creates OCRJob record
3. Enqueues first processing stage (preparing)
4. Returns job reference for client polling
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Document
from invoicetruth.jobs.repository import enqueue_job
from invoicetruth.storage.adapter import StorageAdapter
from invoicetruth.truthocr.domain.errors import DocumentNotEligibleError, JobAlreadyExistsError
from invoicetruth.truthocr.domain.models import OCRJob
from invoicetruth.truthocr.pipeline.eligibility import (
    EligibilityService,
)


@dataclass(frozen=True)
class PreparationResult:
    """Result of document preparation for OCR processing."""

    job_id: UUID
    document_id: UUID
    status: str
    message: str
    idempotency_key: str


class PreparationService:
    """Service for preparing documents for TruthOCR processing."""

    def __init__(self, session: Session, storage: StorageAdapter) -> None:
        self._session = session
        self._storage = storage
        self._eligibility_service = EligibilityService(session, storage)

    def prepare_processing(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        *,
        idempotency_key: str,
        correlation_id: str,
        force_reprocess: bool = False,
    ) -> PreparationResult:
        """Prepare a document for OCR processing.

        Performs eligibility checks, creates job record, and enqueues
        the first processing stage.

        Args:
            document_id: Document to process
            organization_id: Tenant organization
            actor_user_id: User initiating processing
            idempotency_key: Client-generated idempotency key
            correlation_id: Request correlation ID
            force_reprocess: Force reprocessing even if completed job exists

        Returns:
            PreparationResult with job details

        Raises:
            DocumentNotEligibleError: If document fails eligibility checks
            JobAlreadyExistsError: If job exists and force_reprocess is False
        """
        # Check eligibility
        eligibility = self._eligibility_service.check_eligibility(
            document_id,
            organization_id,
            actor_user_id,
            idempotency_key=idempotency_key,
            force_reprocess=force_reprocess,
        )

        if not eligibility.eligible:
            raise DocumentNotEligibleError(
                code=eligibility.details.get("code", "not_eligible")
                if eligibility.details
                else "not_eligible",
                title="Document not eligible for processing",
                detail=eligibility.reason or "Document failed eligibility checks",
                status=409,
            )

        # Check for existing job with same idempotency key
        existing_job = eligibility.details.get("existing_job") if eligibility.details else None
        if existing_job and not force_reprocess:
            raise JobAlreadyExistsError(
                document_id=str(document_id),
                existing_job_id=existing_job["id"],
            )

        # Create or reuse OCR job
        if existing_job and force_reprocess:
            # Reuse existing job, reset to queued
            job = self._session.get(OCRJob, UUID(existing_job["id"]))
            if job:
                job.status = "queued"
                job.current_stage = None
                job.error_class = None
                job.error_detail = None
                job.started_at = None
                job.completed_at = None
                job.correlation_id = correlation_id
                # Note: We keep the same idempotency_key
        else:
            # Create new job
            job = OCRJob(
                id=new_id(),
                document_id=document_id,
                organization_id=organization_id,
                idempotency_key=idempotency_key,
                status="queued",
                schema_version="1",
                correlation_id=correlation_id,
                initiated_by_user_id=actor_user_id,
            )
            self._session.add(job)
            self._session.flush()

        # Enqueue first stage job (preparing)
        self._enqueue_preparing_stage(job, correlation_id)

        # Update document processing status
        document = self._session.get(Document, document_id)
        if document:
            document.processing_status = "pending"

        self._session.flush()

        return PreparationResult(
            job_id=job.id,
            document_id=document_id,
            status=job.status,
            message="Document queued for TruthOCR processing",
            idempotency_key=idempotency_key,
        )

    def _enqueue_preparing_stage(self, job: OCRJob, correlation_id: str) -> None:
        """Enqueue the preparing stage job."""
        enqueue_job(
            self._session,
            job_type="truthocr.prepare",
            payload={
                "ocr_job_id": str(job.id),
                "document_id": str(job.document_id),
                "organization_id": str(job.organization_id),
                "stage": "preparing",
            },
            correlation_id=correlation_id,
            idempotency_key=f"prepare-{job.id}",
        )


def prepare_document_processing(
    session: Session,
    storage: StorageAdapter,
    document_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    *,
    idempotency_key: str,
    correlation_id: str,
    force_reprocess: bool = False,
) -> PreparationResult:
    """Convenience function for document preparation."""
    service = PreparationService(session, storage)
    return service.prepare_processing(
        document_id,
        organization_id,
        actor_user_id,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        force_reprocess=force_reprocess,
    )
