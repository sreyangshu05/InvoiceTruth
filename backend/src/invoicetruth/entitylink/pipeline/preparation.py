"""Entity processing preparation service.

P08-005 — Document Eligibility, Preflight & Processing Preparation

Prepares entity processing by:
- Checking eligibility
- Creating or reusing EntityLink job
- Enqueuing pipeline stages
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.db.models import Document
from invoicetruth.entitylink.domain.errors import (
    DocumentNotEligibleError,
    JobAlreadyExistsError,
)
from invoicetruth.entitylink.domain.models import IdentityCandidate
from invoicetruth.entitylink.pipeline.eligibility import (
    check_entity_candidate_eligibility,
)
from invoicetruth.storage.adapter import StorageAdapter


@dataclass(frozen=True)
class PreparationResult:
    """Result of processing preparation."""

    job_id: UUID
    document_id: UUID
    status: str
    message: str
    idempotency_key: str


def prepare_entity_processing(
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
    """Prepare a document for EntityLink processing.

    Args:
        session: Database session
        storage: Storage adapter
        document_id: Document to process
        organization_id: Tenant organization
        actor_user_id: User initiating processing
        idempotency_key: Client-generated retry key
        correlation_id: Request correlation ID
        force_reprocess: Whether to force reprocessing

    Returns:
        PreparationResult with job details

    Raises:
        DocumentNotEligibleError: If document fails eligibility checks
        JobAlreadyExistsError: If job already exists and not force_reprocess
    """
    # Get document
    document = session.get(Document, document_id)
    if not document:
        raise DocumentNotEligibleError(
            code="document_not_found",
            title="Document not found",
            detail="Document record not found",
            status=404,
        )

    if document.organization_id != organization_id:
        raise DocumentNotEligibleError(
            code="tenant_mismatch",
            title="Document not in organization",
            detail="Document belongs to different organization",
            status=403,
        )

    # Check eligibility
    # Create a temporary candidate for eligibility check

    candidate = IdentityCandidate(
        id=__import__("uuid").uuid4(),  # temporary
        organization_id=organization_id,
        document_id=document_id,
        structured_extraction_id=__import__("uuid").uuid4(),
        extraction_revision=1,
        candidate_role="supplier",  # default, will be updated
        normalized_name="",
    )

    # Get latest extraction for this document
    from invoicetruth.truthocr.domain.models import StructuredExtraction

    latest_extraction = session.execute(
        select(StructuredExtraction)
        .where(StructuredExtraction.document_id == document_id)
        .order_by(StructuredExtraction.created_at.desc())
    ).scalar_one_or_none()

    if not latest_extraction:
        raise DocumentNotEligibleError(
            code="no_extraction",
            title="No extraction available",
            detail="Document has no structured extraction to process",
            status=409,
        )

    # Check eligibility using the actual extraction
    # Create proper candidate from extraction
    candidate = IdentityCandidate(
        id=__import__("uuid").uuid4(),
        organization_id=organization_id,
        document_id=document_id,
        structured_extraction_id=latest_extraction.id,
        extraction_revision=1,
        candidate_role="supplier",  # Will be determined from extraction
        normalized_name="",
    )

    eligibility = check_entity_candidate_eligibility(
        session=session,
        storage=__import__("invoicetruth.storage.adapter").create_storage_adapter(
            __import__("invoicetruth.core.config").get_settings()
        ),
        candidate=candidate,
        actor_user_id=actor_user_id,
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
    from invoicetruth.entitylink.domain.models import EntityLinkJob

    existing_job = session.execute(
        select(EntityLinkJob)
        .where(
            EntityLinkJob.document_id == document_id,
            EntityLinkJob.organization_id == organization_id,
            EntityLinkJob.idempotency_key == idempotency_key,
        )
        .order_by(EntityLinkJob.created_at.desc())
    ).scalar_one_or_none()

    if existing_job and not force_reprocess:
        if existing_job.status in (
            "queued",
            "preparing",
            "running",
            "text_ready",
            "classifying",
            "extracting",
            "validating",
            "review_required",
        ):
            raise JobAlreadyExistsError(
                document_id=str(document_id),
                existing_job_id=str(existing_job.id),
            )
        elif existing_job.status == "completed":
            raise DocumentNotEligibleError(
                code="job_already_completed",
                title="Document already processed",
                detail="Use force_reprocess to reprocess",
                status=409,
            )

    # Create new job
    from invoicetruth.core.ids import new_id

    job = EntityLinkJob(
        id=new_id(),
        document_id=document_id,
        organization_id=organization_id,
        idempotency_key=idempotency_key,
        status="queued",
        schema_version="1",
        correlation_id=correlation_id,
        initiated_by_user_id=actor_user_id,
    )
    session.add(job)
    session.flush()

    # Enqueue first stage (eligibility/preparation)
    from invoicetruth.jobs.repository import enqueue_job

    enqueue_job(
        session,
        job_type="entitylink.prepare",
        payload={
            "job_id": str(job.id),
            "document_id": str(document_id),
            "organization_id": str(organization_id),
            "stage": "prepare",
        },
        correlation_id=correlation_id,
        idempotency_key=f"prepare-{job.id}",
    )

    return PreparationResult(
        job_id=job.id,
        document_id=document_id,
        status=job.status,
        message="Document queued for EntityLink processing",
        idempotency_key=idempotency_key,
    )
