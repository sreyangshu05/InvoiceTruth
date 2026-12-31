"""TruthOCR API routes.

P07-021 — TruthOCR Processing API & Frontend Integration Contract

STATUS: Implemented against the existing backend foundation.

Implements API contracts for:
- Start processing
- Retrieve processing status
- Retrieve OCR text
- Retrieve classification
- Retrieve structured extraction
- Retrieve validation findings
- Request reprocessing
- Submit review corrections
- Confirm or reject extracted fields
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.db.models import BrowserSession, Document
from invoicetruth.db.session import get_session
from invoicetruth.truthocr.classification.review import (
    review_classification_confirm,
    review_classification_correction,
    review_classification_reject,
)
from invoicetruth.truthocr.classification.schemas import (
    ClassificationConfirmationRequest,
    ClassificationConfirmationResponse,
    ClassificationCorrectionRequest,
    ClassificationCorrectionResponse,
    ClassificationRejectionRequest,
    ClassificationRejectionResponse,
)
from invoicetruth.truthocr.domain.errors import (
    DocumentNotEligibleError,
    InvalidJobStateError,
    JobAlreadyExistsError,
    JobNotFoundError,
)
from invoicetruth.truthocr.domain.lifecycle import (
    can_retry_job,
    is_job_terminal,
)
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ExtractedText,
    FieldExtraction,
    OCRAttempt,
    OCRJob,
    ReviewDecision,
    StructuredExtraction,
    ValidationFinding,
)
from invoicetruth.truthocr.pipeline.eligibility import check_document_eligibility
from invoicetruth.truthocr.pipeline.preparation import prepare_document_processing
from invoicetruth.truthocr.pipeline.reliability import (
    CancellationManager,
    IdempotencyManager,
)
from invoicetruth.truthocr.review.service import ReviewService

router = APIRouter(prefix="/api/v1/documents", tags=["truthocr"])


# =============================================================================
# Request/Response Models
# =============================================================================


class OCRProcessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(..., min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    correlation_id: str | None = Field(default=None, max_length=64)
    force_reprocess: bool = False


class OCRProcessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    status: str
    message: str


class OCRJobStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    status: str
    current_stage: str | None
    schema_version: str
    correlation_id: str
    error_class: str | None
    error_detail: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ExtractedTextPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    text_content: str
    extraction_method: str
    provider: str
    confidence: float | None
    bbox_data: dict[str, Any] | None
    language: str | None
    character_count: int
    created_at: datetime


class ExtractedTextResponse(BaseModel):
    items: list[ExtractedTextPageResponse]
    total: int
    limit: int
    offset: int


class DocumentClassificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    ocr_job_id: UUID
    predicted_type: str
    predicted_confidence: float | None
    predicted_signals: dict[str, Any] | None
    corrected_type: str | None
    corrected_by_user_id: UUID | None
    corrected_at: datetime | None
    correction_note: str | None
    review_status: str
    provider: str
    provider_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class StructuredExtractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    ocr_job_id: UUID
    schema_name: str
    schema_version: str
    extraction_data: dict[str, Any]
    extraction_method: str
    provider: str
    status: str
    validation_summary: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class FieldExtractionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    structured_extraction_id: UUID
    field_name: str
    raw_value: str | None
    normalized_value: str | None
    source_page: int | None
    source_bbox: dict[str, Any] | None
    source_snippet: str | None
    extraction_method: str
    provider: str
    confidence: float | None
    validation_status: str
    revision: int
    corrected_value: str | None
    corrected_by_user_id: UUID | None
    corrected_at: datetime | None
    correction_note: str | None
    created_at: datetime
    updated_at: datetime


class ValidationFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    structured_extraction_id: UUID
    rule_code: str
    severity: str
    message: str
    expected: str | None
    actual: str | None
    field_references: list[str] | None
    rule_metadata: dict[str, Any] | None
    created_at: datetime


class ValidationFindingsResponse(BaseModel):
    items: list[ValidationFindingResponse]
    total: int
    limit: int
    offset: int


class ReviewDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    field_extraction_id: UUID | None
    document_classification_id: UUID | None
    action: str
    previous_value: str | None
    corrected_value: str | None
    reviewer_user_id: UUID
    note: str | None
    created_at: datetime


class ReviewHistoryResponse(BaseModel):
    items: list[ReviewDecisionResponse]
    total: int
    limit: int
    offset: int


class FieldCorrectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    corrected_value: str = Field(..., description="Corrected field value")
    note: str | None = Field(default=None, max_length=2000, description="Reviewer note")


class FieldCorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID
    corrected_value: str
    validation_status: str
    revision: int
    corrected_at: datetime


class FieldConfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(
        default=None, max_length=2000, description="Optional confirmation note"
    )


class FieldConfirmationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID
    validation_status: str
    confirmed_at: datetime


class FieldUnreadableRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    note: str | None = Field(default=None, max_length=2000, description="Reviewer note")


class FieldRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    note: str | None = Field(default=None, max_length=2000, description="Reviewer note")


class FieldRejectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID
    validation_status: str
    revision: int
    rejected_at: datetime


class DocumentReviewStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    assigned_reviewer_id: UUID | None = Field(
        default=None, description="Optional reviewer to assign"
    )
    note: str | None = Field(default=None, max_length=2000, description="Review note")


class DocumentReviewCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    approved: bool = Field(..., description="Whether the document is approved")
    note: str | None = Field(default=None, max_length=2000, description="Review note")


class DocumentReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: UUID
    review_status: str
    reviewer_user_id: UUID
    reviewed_at: datetime | None
    note: str | None


class ReprocessTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(..., min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    correlation_id: str | None = Field(default=None, max_length=64)
    reason: str = Field(default="correction_made", description="Reason for reprocessing")


class FieldRevisionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field_extraction_id: UUID
    total_revisions: int
    current_revision: int
    history: list[dict[str, Any]]


class ExtractionRevisionSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    extraction_id: UUID
    schema_name: str
    total_fields: int
    total_revisions: int
    corrected_fields: int
    confirmed_fields: int
    pending_fields: int
    extraction_status: str


class ReprocessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str = Field(..., min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    correlation_id: str | None = Field(default=None, max_length=64)


class OCRAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ocr_job_id: UUID
    attempt_number: int
    stage: str
    provider: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    error_class: str | None
    error_detail: str | None
    provider_metadata: dict[str, Any] | None
    created_at: datetime


class OCRJobDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job: OCRJobStatusResponse
    attempts: list[OCRAttemptResponse]
    extracted_text: ExtractedTextResponse | None
    classification: DocumentClassificationResponse | None
    extraction: StructuredExtractionResponse | None
    validation_findings: ValidationFindingsResponse | None


# =============================================================================
# Dependencies
# =============================================================================


async def get_truthocr_context(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    capability: str = "document.read",
) -> tuple[Document, Any, Any]:
    """Get document and verify TruthOCR access permissions."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    session_id = read_session_id(request, settings)
    context = require_authenticated_session(session_id, db=db, settings=settings)

    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )

    organization_id = UUID(context.organization_id)
    actor_user_id = UUID(context.user_id)
    # Resolve current membership before using the server session's tenant as RLS context.
    _tenant_context(request, db, organization_id)

    # Verify CSRF for mutating operations
    if capability in ("document.ocr", "extraction.correct"):
        record = db.get(BrowserSession, UUID(context.session_id))
        if record is None:
            raise AppError(
                status=401,
                code="authentication_required",
                title="Authentication required",
                detail="A valid session is required.",
            )
        verify_csrf_request(request, session=record, settings=settings)

    # Get document
    from invoicetruth.db.document_repository import DocumentRepository

    document = DocumentRepository(db).get_by_id(document_id, organization_id=organization_id)
    if document is None:
        raise AppError(
            status=404,
            code="document_unavailable",
            title="Document unavailable",
            detail="The requested document is unavailable.",
        )

    # Check capability
    if not AuthorizationService(db).has_capability(
        user_id=actor_user_id, organization_id=organization_id, capability=capability
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )

    return document, context, settings


def get_ocr_job_or_404(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
) -> OCRJob:
    """Get OCR job or raise 404."""
    job = db.execute(
        select(OCRJob).where(
            OCRJob.id == job_id,
            OCRJob.organization_id == organization_id,
        )
    ).scalar_one_or_none()
    if job is None:
        raise JobNotFoundError(str(job_id))
    return job


# =============================================================================
# Routes
# =============================================================================


@router.post(
    "/{document_id}/ocr/process",
    response_model=OCRProcessResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_ocr_processing(
    document_id: UUID,
    request: Request,
    payload: OCRProcessRequest,
    db: Session = Depends(get_session),
) -> OCRProcessResponse:
    """Start TruthOCR processing for a document."""
    document, context, settings = await get_truthocr_context(
        document_id, request, db, capability="document.ocr"
    )

    idempotency_key = payload.idempotency_key
    correlation_id = payload.correlation_id or new_id().hex[:16]

    # Check eligibility
    from invoicetruth.storage.adapter import create_storage_adapter

    storage = create_storage_adapter(settings)

    eligibility = check_document_eligibility(
        db,
        storage,
        document_id,
        document.organization_id,
        UUID(context.user_id),
        idempotency_key=idempotency_key,
        force_reprocess=payload.force_reprocess,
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

    # Check idempotency
    idempotency_mgr = IdempotencyManager(db)
    is_new, existing_job = idempotency_mgr.check_and_reserve(
        idempotency_key,
        document.organization_id,
        document_id,
        "process",
    )

    if not is_new:
        if payload.force_reprocess:
            # Reset existing job
            existing_job.status = "queued"
            existing_job.current_stage = None
            existing_job.error_class = None
            existing_job.error_detail = None
            existing_job.started_at = None
            existing_job.completed_at = None
            existing_job.correlation_id = correlation_id
            db.add(existing_job)
            db.flush()
            job = existing_job
        else:
            raise JobAlreadyExistsError(str(document_id), str(existing_job.id))
    else:
        # Prepare processing
        prep_result = prepare_document_processing(
            db,
            storage,
            document_id,
            document.organization_id,
            UUID(context.user_id),
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            force_reprocess=payload.force_reprocess,
        )
        job = db.get(OCRJob, prep_result.job_id)

    return OCRProcessResponse(
        job_id=job.id,
        status=job.status,
        message="Document queued for TruthOCR processing",
    )


@router.get(
    "/{document_id}/ocr/status",
    response_model=OCRJobStatusResponse,
)
async def get_ocr_status(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OCRJobStatusResponse:
    """Get the current OCR processing status for a document."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    # Get latest OCR job for this document
    job = db.execute(
        select(OCRJob)
        .where(
            OCRJob.document_id == document_id, OCRJob.organization_id == document.organization_id
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if job is None:
        raise JobNotFoundError(str(document_id))

    return OCRJobStatusResponse.model_validate(job)


@router.get(
    "/{document_id}/ocr/job/{job_id}",
    response_model=OCRJobDetailResponse,
)
async def get_ocr_job_detail(
    document_id: UUID,
    job_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OCRJobDetailResponse:
    """Get complete OCR job detail with all results."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    job = get_ocr_job_or_404(db, job_id, document.organization_id)

    if job.document_id != document_id:
        raise JobNotFoundError(str(job_id))

    # Get attempts
    attempts = (
        db.execute(
            select(OCRAttempt)
            .where(OCRAttempt.ocr_job_id == job_id)
            .order_by(OCRAttempt.attempt_number)
        )
        .scalars()
        .all()
    )

    # Get extracted text
    extracted_texts = (
        db.execute(
            select(ExtractedText)
            .where(ExtractedText.ocr_job_id == job_id)
            .order_by(ExtractedText.page_number)
        )
        .scalars()
        .all()
    )

    # Get classification
    classification = db.execute(
        select(DocumentClassification).where(DocumentClassification.ocr_job_id == job_id)
    ).scalar_one_or_none()

    # Get extraction
    extraction = db.execute(
        select(StructuredExtraction).where(StructuredExtraction.ocr_job_id == job_id)
    ).scalar_one_or_none()

    # Get validation findings
    validation_findings = []
    if extraction:
        validation_findings = (
            db.execute(
                select(ValidationFinding).where(
                    ValidationFinding.structured_extraction_id == extraction.id
                )
            )
            .scalars()
            .all()
        )

    return OCRJobDetailResponse(
        job=OCRJobStatusResponse.model_validate(job),
        attempts=[OCRAttemptResponse.model_validate(a) for a in attempts],
        extracted_text=ExtractedTextResponse(
            items=[ExtractedTextPageResponse.model_validate(t) for t in extracted_texts],
            total=len(extracted_texts),
            limit=len(extracted_texts),
            offset=0,
        )
        if extracted_texts
        else None,
        classification=DocumentClassificationResponse.model_validate(classification)
        if classification
        else None,
        extraction=StructuredExtractionResponse.model_validate(extraction) if extraction else None,
        validation_findings=ValidationFindingsResponse(
            items=[ValidationFindingResponse.model_validate(v) for v in validation_findings],
            total=len(validation_findings),
            limit=len(validation_findings),
            offset=0,
        )
        if validation_findings
        else None,
    )


@router.get(
    "/{document_id}/ocr/text",
    response_model=ExtractedTextResponse,
)
async def get_ocr_text(
    document_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
) -> ExtractedTextResponse:
    """Get extracted OCR text pages."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    # Get latest extraction job
    job = db.execute(
        select(OCRJob)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status.in_(["completed", "review_required"]),
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if job is None:
        # Check if any job exists
        job = db.execute(
            select(OCRJob)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == document.organization_id,
                OCRJob.status.in_(["completed", "review_required"]),
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if job is None:
            raise JobNotFoundError(str(document_id))

        # Job exists but not completed
        return ExtractedTextResponse(items=[], total=0, limit=limit, offset=offset)

    texts = (
        db.execute(
            select(ExtractedText)
            .where(ExtractedText.ocr_job_id == job.id)
            .order_by(ExtractedText.page_number)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    total = (
        db.scalar(select(func.count(ExtractedText.id)).where(ExtractedText.ocr_job_id == job.id))
        or 0
    )

    return ExtractedTextResponse(
        items=[ExtractedTextPageResponse.model_validate(t) for t in texts],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{document_id}/ocr/classification",
    response_model=DocumentClassificationResponse,
)
async def get_classification(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> DocumentClassificationResponse:
    """Get document classification result."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    classification = db.execute(
        select(DocumentClassification)
        .join(OCRJob, DocumentClassification.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status.in_(["completed", "review_required"]),
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if classification is None:
        # Check if any job exists
        job = db.execute(
            select(OCRJob)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == document.organization_id,
                OCRJob.status.in_(["completed", "review_required"]),
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if job is None:
            raise JobNotFoundError(str(document_id))

        raise HTTPException(
            status_code=404,
            detail="Classification not available (job not completed)",
        )

    return DocumentClassificationResponse.model_validate(classification)


@router.post(
    "/{document_id}/ocr/classification/correct",
    response_model=ClassificationCorrectionResponse,
)
async def correct_classification(
    document_id: UUID,
    request: Request,
    payload: ClassificationCorrectionRequest,
    db: Session = Depends(get_session),
) -> ClassificationCorrectionResponse:
    """Correct a document classification."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    result = review_classification_correction(
        db,
        classification_id=payload.classification_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        corrected_type=payload.corrected_type,
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return ClassificationCorrectionResponse(
        classification_id=result.classification_id,
        corrected_type=result.corrected_type,
        review_status=result.review_status,
        corrected_at=result.reviewed_at,
    )


@router.post(
    "/{document_id}/ocr/classification/confirm",
    response_model=ClassificationConfirmationResponse,
)
async def confirm_classification(
    document_id: UUID,
    request: Request,
    payload: ClassificationConfirmationRequest,
    db: Session = Depends(get_session),
) -> ClassificationConfirmationResponse:
    """Confirm a document classification as correct."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    result = review_classification_confirm(
        db,
        classification_id=payload.classification_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return ClassificationConfirmationResponse(
        classification_id=result.classification_id,
        review_status=result.review_status,
        confirmed_at=result.reviewed_at,
    )


@router.post(
    "/{document_id}/ocr/classification/reject",
    response_model=ClassificationRejectionResponse,
)
async def reject_classification(
    document_id: UUID,
    request: Request,
    payload: ClassificationRejectionRequest,
    db: Session = Depends(get_session),
) -> ClassificationRejectionResponse:
    """Reject a document classification (flag for re-classification)."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    result = review_classification_reject(
        db,
        classification_id=payload.classification_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return ClassificationRejectionResponse(
        classification_id=result.classification_id,
        review_status=result.review_status,
        rejected_at=result.reviewed_at,
    )


@router.get(
    "/{document_id}/ocr/extraction",
    response_model=StructuredExtractionResponse,
)
async def get_extraction(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> StructuredExtractionResponse:
    """Get structured extraction result."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    extraction = db.execute(
        select(StructuredExtraction)
        .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status.in_(["completed", "review_required"]),
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if extraction is None:
        raise HTTPException(
            status_code=404,
            detail="Structured extraction not available (job not completed)",
        )

    return StructuredExtractionResponse.model_validate(extraction)


@router.get(
    "/{document_id}/ocr/extraction/fields",
    response_model=list[FieldExtractionResponse],
)
async def get_extraction_fields(
    document_id: UUID,
    request: Request,
    validation_status: str | None = Query(None, description="Filter by validation status"),
    db: Session = Depends(get_session),
) -> list[FieldExtractionResponse]:
    """Get field-level extractions for a document."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    extraction = db.execute(
        select(StructuredExtraction)
        .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status.in_(["completed", "review_required"]),
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if extraction is None:
        raise HTTPException(status_code=404, detail="Extraction not available")

    query = select(FieldExtraction).where(FieldExtraction.structured_extraction_id == extraction.id)
    if validation_status:
        query = query.where(FieldExtraction.validation_status == validation_status)
    query = query.order_by(FieldExtraction.field_name)

    fields = db.execute(query).scalars().all()
    return [FieldExtractionResponse.model_validate(f) for f in fields]


@router.get(
    "/{document_id}/ocr/validation",
    response_model=ValidationFindingsResponse,
)
async def get_validation_findings(
    document_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    severity: str | None = Query(None, description="Filter by severity"),
    db: Session = Depends(get_session),
) -> ValidationFindingsResponse:
    """Get validation findings for a document."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    extraction = db.execute(
        select(StructuredExtraction)
        .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status == "completed",
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if extraction is None:
        raise HTTPException(status_code=404, detail="Extraction not available")

    query = select(ValidationFinding).where(
        ValidationFinding.structured_extraction_id == extraction.id
    )
    if severity:
        query = query.where(ValidationFinding.severity == severity)
    query = query.order_by(ValidationFinding.created_at.desc()).limit(limit).offset(offset)

    findings = db.execute(query).scalars().all()
    total = (
        db.scalar(
            select(func.count(ValidationFinding.id)).where(
                ValidationFinding.structured_extraction_id == extraction.id
            )
        )
        or 0
    )

    return ValidationFindingsResponse(
        items=[ValidationFindingResponse.model_validate(f) for f in findings],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/{document_id}/ocr/extraction/fields/{field_id}/correct",
    response_model=FieldCorrectionResponse,
)
async def correct_field(
    document_id: UUID,
    field_id: UUID,
    request: Request,
    payload: FieldCorrectionRequest,
    db: Session = Depends(get_session),
) -> FieldCorrectionResponse:
    """Correct a field extraction value."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    field = db.get(FieldExtraction, field_id)
    extraction = db.get(StructuredExtraction, field.structured_extraction_id) if field else None
    if (
        not field
        or not extraction
        or extraction.document_id != document_id
        or extraction.organization_id != document.organization_id
    ):
        raise HTTPException(status_code=404, detail="Field not found in this document")

    # Apply correction
    previous_value = field.corrected_value or field.normalized_value or field.raw_value
    field.corrected_value = payload.corrected_value
    field.corrected_by_user_id = UUID(context.user_id)
    field.corrected_at = datetime.now(UTC)
    field.correction_note = payload.note
    field.revision += 1
    field.validation_status = "pending"  # Re-validate after correction

    db.add(field)

    # Record review decision
    decision = ReviewDecision(
        field_extraction_id=field_id,
        action="correct",
        previous_value=previous_value,
        corrected_value=payload.corrected_value,
        reviewer_user_id=UUID(context.user_id),
        note=payload.note,
    )
    db.add(decision)

    # Audit event
    from invoicetruth.db.models import DocumentAuditEvent

    db.add(
        DocumentAuditEvent(
            document_id=document_id,
            organization_id=document.organization_id,
            actor_user_id=UUID(context.user_id),
            event_type="extraction.field.corrected",
            outcome="success",
            correlation_id=str(request.state.correlation_id)[:64]
            if hasattr(request.state, "correlation_id")
            else "",
            reason_code="field_corrected",
        )
    )

    db.commit()
    db.refresh(field)

    return FieldCorrectionResponse(
        field_extraction_id=field_id,
        corrected_value=payload.corrected_value,
        validation_status=field.validation_status,
        revision=field.revision,
        corrected_at=field.corrected_at,
    )


@router.post(
    "/{document_id}/ocr/extraction/fields/{field_id}/confirm",
    response_model=FieldConfirmationResponse,
)
async def confirm_field(
    document_id: UUID,
    field_id: UUID,
    request: Request,
    payload: FieldConfirmationRequest,
    db: Session = Depends(get_session),
) -> FieldConfirmationResponse:
    """Confirm a field extraction as correct."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    field = db.get(FieldExtraction, field_id)
    extraction = db.get(StructuredExtraction, field.structured_extraction_id) if field else None
    if (
        not field
        or not extraction
        or extraction.document_id != document_id
        or extraction.organization_id != document.organization_id
    ):
        raise HTTPException(status_code=404, detail="Field not found in this document")

    field.validation_status = "valid"
    field.corrected_by_user_id = UUID(context.user_id)
    field.corrected_at = datetime.now(UTC)
    field.correction_note = payload.note
    field.revision += 1

    db.add(field)

    decision = ReviewDecision(
        field_extraction_id=field_id,
        action="confirm",
        previous_value=field.normalized_value or field.raw_value,
        corrected_value=None,
        reviewer_user_id=UUID(context.user_id),
        note=payload.note,
    )
    db.add(decision)

    from invoicetruth.db.models import DocumentAuditEvent

    db.add(
        DocumentAuditEvent(
            document_id=document_id,
            organization_id=document.organization_id,
            actor_user_id=UUID(context.user_id),
            event_type="extraction.field.confirmed",
            outcome="success",
            correlation_id=str(request.state.correlation_id)[:64]
            if hasattr(request.state, "correlation_id")
            else "",
            reason_code="field_confirmed",
        )
    )

    db.commit()

    return FieldConfirmationResponse(
        field_extraction_id=field_id,
        validation_status="valid",
        confirmed_at=field.corrected_at,
    )


@router.post(
    "/{document_id}/ocr/reprocess",
    response_model=OCRProcessResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_document(
    document_id: UUID,
    request: Request,
    payload: ReprocessRequest,
    db: Session = Depends(get_session),
) -> OCRProcessResponse:
    """Request reprocessing of a document."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="document.ocr"
    )

    # Get existing job
    job = db.execute(
        select(OCRJob)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if job is None:
        raise JobNotFoundError(str(document_id))

    if not can_retry_job(job.status) and job.status != "completed":
        raise InvalidJobStateError(
            job_id=str(job.id),
            current_state=job.status,
            required_state=["failed", "completed"],
            operation="reprocess",
        )

    # Reset job for reprocessing
    job.status = "queued"
    job.current_stage = None
    job.error_class = None
    job.error_detail = None
    job.started_at = None
    job.completed_at = None
    job.correlation_id = payload.correlation_id or new_id().hex[:16]
    job.idempotency_key = payload.idempotency_key

    db.add(job)
    db.flush()

    # Enqueue preparing stage
    from invoicetruth.jobs.repository import enqueue_job

    enqueue_job(
        db,
        job_type="truthocr.prepare",
        payload={"ocr_job_id": str(job.id), "document_id": str(document_id), "stage": "preparing"},
        correlation_id=job.correlation_id,
        idempotency_key=f"prepare-{job.id}",
    )

    db.commit()

    return OCRProcessResponse(
        job_id=job.id,
        status=job.status,
        message="Document queued for TruthOCR reprocessing",
    )


@router.post(
    "/{document_id}/ocr/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cancel_ocr_processing(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> None:
    """Cancel in-progress OCR processing."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="document.ocr"
    )

    job = db.execute(
        select(OCRJob)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if job is None:
        raise JobNotFoundError(str(document_id))

    if is_job_terminal(job.status):
        raise InvalidJobStateError(
            job_id=str(job.id),
            current_state=job.status,
            required_state=[
                "queued",
                "preparing",
                "ocr_running",
                "text_ready",
                "classifying",
                "extracting",
                "validating",
                "review_required",
            ],
            operation="cancel",
        )

    cancellation_mgr = CancellationManager(db)
    success = cancellation_mgr.cancel_job(
        job_id=job.id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
        reason="user_cancelled",
    )

    if not success:
        raise HTTPException(status_code=409, detail="Job could not be cancelled")

    db.commit()


@router.get(
    "/{document_id}/ocr/review/history",
    response_model=ReviewHistoryResponse,
)
async def get_review_history(
    document_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
) -> ReviewHistoryResponse:
    """Get review history for a document (classifications and fields)."""
    document, context, _ = await get_truthocr_context(document_id, request, db)

    # Get all review decisions for this document's extractions/classifications
    from sqlalchemy import union_all

    # Classification reviews
    cls_reviews = (
        select(
            ReviewDecision.id,
            ReviewDecision.document_classification_id,
            ReviewDecision.action,
            ReviewDecision.previous_value,
            ReviewDecision.corrected_value,
            ReviewDecision.reviewer_user_id,
            ReviewDecision.note,
            ReviewDecision.created_at,
        )
        .join(
            DocumentClassification,
            ReviewDecision.document_classification_id == DocumentClassification.id,
        )
        .join(OCRJob, DocumentClassification.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
        )
    )

    # Field reviews
    field_reviews = (
        select(
            ReviewDecision.id,
            ReviewDecision.field_extraction_id,
            ReviewDecision.action,
            ReviewDecision.previous_value,
            ReviewDecision.corrected_value,
            ReviewDecision.reviewer_user_id,
            ReviewDecision.note,
            ReviewDecision.created_at,
        )
        .join(FieldExtraction, ReviewDecision.field_extraction_id == FieldExtraction.id)
        .join(
            StructuredExtraction,
            FieldExtraction.structured_extraction_id == StructuredExtraction.id,
        )
        .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
        )
    )

    combined = (
        union_all(cls_reviews, field_reviews)
        .order_by(ReviewDecision.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    results = db.execute(combined).all()

    items = [
        ReviewDecisionResponse(
            id=r.id,
            document_classification_id=r.document_classification_id,
            field_extraction_id=r.field_extraction_id,
            action=r.action,
            previous_value=r.previous_value,
            corrected_value=r.corrected_value,
            reviewer_user_id=r.reviewer_user_id,
            note=r.note,
            created_at=r.created_at,
        )
        for r in results
    ]

    return ReviewHistoryResponse(items=items, total=len(items), limit=limit, offset=offset)


# =============================================================================
# Additional Review Endpoints (P07-025)
# =============================================================================


@router.post(
    "/{document_id}/ocr/extraction/fields/{field_id}/unreadable",
    response_model=FieldRejectResponse,
)
async def mark_field_unreadable(
    document_id: UUID,
    field_id: UUID,
    request: Request,
    payload: FieldUnreadableRequest,
    db: Session = Depends(get_session),
) -> FieldRejectResponse:
    """Mark a field extraction as unreadable."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    review_service = ReviewService(db, None)  # Storage not needed for field review
    result = review_service.mark_field_unreadable(
        field_extraction_id=field_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return FieldRejectResponse(
        field_extraction_id=result.field_extraction_id,
        validation_status=result.validation_status,
        revision=result.revision,
        rejected_at=result.reviewed_at,
    )


@router.post(
    "/{document_id}/ocr/extraction/fields/{field_id}/reject",
    response_model=FieldRejectResponse,
)
async def reject_field(
    document_id: UUID,
    field_id: UUID,
    request: Request,
    payload: FieldRejectRequest,
    db: Session = Depends(get_session),
) -> FieldRejectResponse:
    """Reject a field extraction (mark as invalid)."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    review_service = ReviewService(db, None)
    result = review_service.reject_field(
        field_extraction_id=field_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return FieldRejectResponse(
        field_extraction_id=result.field_extraction_id,
        validation_status=result.validation_status,
        revision=result.revision,
        rejected_at=result.reviewed_at,
    )


@router.post(
    "/{document_id}/ocr/review/start",
    response_model=DocumentReviewResponse,
)
async def start_document_review(
    document_id: UUID,
    request: Request,
    payload: DocumentReviewStartRequest,
    db: Session = Depends(get_session),
) -> DocumentReviewResponse:
    """Start a document-level review (assign to reviewer)."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    review_service = ReviewService(db, None)
    result = review_service.start_document_review(
        document_id=document_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        assigned_reviewer_id=payload.assigned_reviewer_id,
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return DocumentReviewResponse(
        document_id=result.document_id,
        review_status=result.review_status,
        reviewer_user_id=result.reviewer_user_id,
        reviewed_at=result.reviewed_at,
        note=result.note,
    )


@router.post(
    "/{document_id}/ocr/review/complete",
    response_model=DocumentReviewResponse,
)
async def complete_document_review(
    document_id: UUID,
    request: Request,
    payload: DocumentReviewCompleteRequest,
    db: Session = Depends(get_session),
) -> DocumentReviewResponse:
    """Complete a document-level review (approve/reject)."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    review_service = ReviewService(db, None)
    result = review_service.complete_document_review(
        document_id=document_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        approved=payload.approved,
        note=payload.note,
        correlation_id=str(request.state.correlation_id)
        if hasattr(request.state, "correlation_id")
        else "",
    )

    db.commit()
    return DocumentReviewResponse(
        document_id=result.document_id,
        review_status=result.review_status,
        reviewer_user_id=result.reviewer_user_id,
        reviewed_at=result.reviewed_at,
        note=result.note,
    )


@router.post(
    "/{document_id}/ocr/reprocess/trigger",
    response_model=OCRProcessResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_reprocessing_after_correction(
    document_id: UUID,
    request: Request,
    payload: ReprocessTriggerRequest,
    db: Session = Depends(get_session),
) -> OCRProcessResponse:
    """Trigger reprocessing of a document after a correction."""
    document, context, settings = await get_truthocr_context(
        document_id, request, db, capability="document.ocr"
    )

    from invoicetruth.storage.adapter import create_storage_adapter

    storage = create_storage_adapter(settings)

    review_service = ReviewService(db, storage)
    if payload.idempotency_key in {
        str(job.idempotency_key)
        for job in db.execute(
            select(OCRJob).where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == document.organization_id,
            )
        ).scalars()
    }:
        raise HTTPException(status_code=409, detail="Idempotency key has already been used")

    new_job_id = review_service.trigger_reprocessing_after_correction(
        document_id=document_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
        correlation_id=payload.correlation_id or new_id().hex[:16],
        reason=payload.reason,
        idempotency_key=payload.idempotency_key,
    )

    db.commit()

    return OCRProcessResponse(
        job_id=new_job_id,
        status="queued",
        message="Document queued for TruthOCR reprocessing",
    )


@router.get(
    "/{document_id}/ocr/extraction/fields/{field_id}/history",
    response_model=FieldRevisionHistoryResponse,
)
async def get_field_revision_history(
    document_id: UUID,
    field_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> FieldRevisionHistoryResponse:
    """Get complete revision history for a field."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="extraction.correct"
    )

    review_service = ReviewService(db, None)
    history = review_service.get_field_revision_history(
        field_extraction_id=field_id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
    )

    return FieldRevisionHistoryResponse(
        field_extraction_id=field_id,
        total_revisions=len(history) + 1,
        current_revision=history[-1].get("revision", 1) if history else 1,
        history=history,
    )


@router.get(
    "/{document_id}/ocr/extraction/revision-summary",
    response_model=ExtractionRevisionSummaryResponse,
)
async def get_extraction_revision_summary(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> ExtractionRevisionSummaryResponse:
    """Get revision summary for an extraction."""
    document, context, _ = await get_truthocr_context(
        document_id, request, db, capability="document.read"
    )

    # Get latest extraction for this document
    extraction = db.execute(
        select(StructuredExtraction)
        .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
        .where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == document.organization_id,
            OCRJob.status.in_(["completed", "review_required"]),
        )
        .order_by(OCRJob.created_at.desc())
    ).scalar_one_or_none()

    if extraction is None:
        raise HTTPException(status_code=404, detail="Extraction not available")

    review_service = ReviewService(db, None)
    summary = review_service.get_extraction_revision_summary(
        extraction_id=extraction.id,
        organization_id=document.organization_id,
        actor_user_id=UUID(context.user_id),
    )

    return ExtractionRevisionSummaryResponse(
        extraction_id=extraction.id,
        schema_name=extraction.schema_name,
        **summary,
    )
