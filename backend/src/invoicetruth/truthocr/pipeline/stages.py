"""TruthOCR processing pipeline stage handlers.

P07-005 through P07-012 — Processing Pipeline Implementation

STATUS: Implemented against the existing backend foundation.

Handlers for each pipeline stage:
- Preparing: Final validation, document retrieval setup
- OCR: Text extraction via provider
- Classification: Document type classification
- Extraction: Structured field extraction
- Validation: Deterministic validation rules
- Review: Human review coordination
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.ids import new_id
from invoicetruth.db.models import Document
from invoicetruth.notifications.service.event_client import NotificationEventClient
from invoicetruth.truthocr.domain.lifecycle import (
    transition_ocr_attempt,
    transition_ocr_job,
)
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    ExtractedText,
    FieldExtraction,
    OCRAttempt,
    OCRJob,
    StructuredExtraction,
    ValidationFinding,
)
from invoicetruth.truthocr.pipeline.eligibility import check_document_eligibility
from invoicetruth.truthocr.providers.base import (
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from invoicetruth.truthocr.providers.registry import (
    get_provider_for_stage,
    initialize_provider_registry,
)


def register_truthocr_handlers() -> None:
    """Register the session aware TruthOCR handler with the foundation worker."""
    from invoicetruth.jobs.handlers import register_truthocr_handlers as register

    register()


class StageHandlerError(Exception):
    """Raised when a stage handler fails."""

    def __init__(
        self,
        message: str,
        *,
        error_class: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error_class = error_class
        self.retryable = retryable
        self.details = details or {}


def handle_truthocr_job(
    envelope: Any,
    session: Session | None = None,
    *,
    notification_client: NotificationEventClient | None = None,
) -> dict[str, Any]:
    """Dispatch a queue envelope to its stage using the current worker session."""
    from sqlalchemy.orm import object_session

    session = session or object_session(envelope)
    if session is None:
        raise StageHandlerError(
            "TruthOCR job requires a database session",
            error_class="WorkerSessionUnavailable",
        )
    try:
        job_id = UUID(str(envelope.payload["ocr_job_id"]))
        organization_id = UUID(str(envelope.payload["organization_id"]))
        from invoicetruth.identity.tenant_context import set_database_tenant_context

        # The persisted foundation job payload is the worker's tenant selector.
        # RLS then constrains the OCR job lookup; verify its tenant before stages.
        set_database_tenant_context(session, organization_id)
        job = session.get(OCRJob, job_id)
        if job is None or job.organization_id != organization_id:
            raise StageHandlerError("OCR job not found", error_class="OCRJobNotFound")
        document = session.get(Document, job.document_id)
        if document is None or document.organization_id != job.organization_id:
            raise StageHandlerError("Document tenant mismatch", error_class="TenantMismatch")
        if document.security_scan_status != "clean" or document.is_deleted:
            raise StageHandlerError(
                "Document is not eligible for processing", error_class="DocumentNotEligible"
            )
        payload_document_id = envelope.payload.get("document_id")
        if payload_document_id and str(job.document_id) != str(payload_document_id):
            raise StageHandlerError("Tenant context mismatch", error_class="TenantMismatch")

        handlers = {
            "truthocr.prepare": handle_preparing_stage,
            "truthocr.ocr": handle_ocr_stage,
            "truthocr.classify": handle_classification_stage,
            "truthocr.extract": handle_extraction_stage,
        }
        handler = handlers.get(envelope.job_type)
        if handler is not None:
            return handler(job, session)
        if envelope.job_type == "truthocr.validate":
            extraction_id = UUID(str(envelope.payload["extraction_id"]))
            extraction = session.get(StructuredExtraction, extraction_id)
            if (
                extraction is None
                or extraction.ocr_job_id != job.id
                or extraction.organization_id != job.organization_id
            ):
                raise StageHandlerError("Extraction not found", error_class="ExtractionNotFound")
            return handle_validation_stage(job, session, extraction_id, notification_client)
        raise StageHandlerError("Unsupported TruthOCR stage", error_class="UnsupportedStage")
    except (KeyError, ValueError) as exc:
        raise StageHandlerError(
            "Invalid TruthOCR job payload", error_class="InvalidJobPayload"
        ) from exc


def create_attempt(
    session: Session,
    job: OCRJob,
    stage: str,
    provider_name: str,
) -> OCRAttempt:
    """Create a new attempt record for a stage."""
    # Get next attempt number
    from sqlalchemy import func, select

    max_attempt = (
        session.scalar(
            select(func.max(OCRAttempt.attempt_number)).where(
                OCRAttempt.ocr_job_id == job.id,
                OCRAttempt.stage == stage,
            )
        )
        or 0
    )

    attempt = OCRAttempt(
        id=new_id(),
        ocr_job_id=job.id,
        attempt_number=max_attempt + 1,
        stage=stage,
        provider=provider_name,
        status="pending",
    )
    session.add(attempt)
    session.flush()
    return attempt


def handle_preparing_stage(job: OCRJob, session: Session) -> dict[str, Any]:
    """Handle the preparing stage: final validation and setup.

    This stage:
    1. Re-validates document eligibility (in case state changed)
    2. Verifies storage access
    3. Transitions job to ocr_running
    4. Enqueues OCR stage
    """
    from invoicetruth.truthocr.providers.registry import provider_registry

    if (
        not provider_registry._ocr_providers
        and not provider_registry._text_providers
        and not provider_registry._initialized
    ):
        initialize_provider_registry()
    # Transition to preparing stage
    transition_ocr_job(
        session,
        job,
        "preparing",
        actor_user_id=job.initiated_by_user_id,
        organization_id=job.organization_id,
        correlation_id=job.correlation_id,
        reason_code="stage_started",
    )

    # Re-check eligibility
    from invoicetruth.core.config import get_settings
    from invoicetruth.storage.adapter import create_storage_adapter

    settings = get_settings()
    storage = create_storage_adapter(settings)

    eligibility = check_document_eligibility(
        session,
        storage,
        job.document_id,
        job.organization_id,
        job.initiated_by_user_id,
        idempotency_key=job.idempotency_key,
        force_reprocess=False,
        current_job_id=job.id,
    )

    if not eligibility.eligible:
        transition_ocr_job(
            session,
            job,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="eligibility_failed",
        )
        raise StageHandlerError(
            f"Document no longer eligible: {eligibility.reason}",
            error_class="EligibilityFailed",
            retryable=False,
            details=eligibility.details,
        )

    # Transition to OCR running
    transition_ocr_job(
        session,
        job,
        "ocr_running",
        actor_user_id=job.initiated_by_user_id,
        organization_id=job.organization_id,
        correlation_id=job.correlation_id,
        reason_code="stage_transition",
    )

    # Enqueue OCR stage
    from invoicetruth.jobs.repository import enqueue_job

    enqueue_job(
        session,
        job_type="truthocr.ocr",
        payload={
            "ocr_job_id": str(job.id),
            "document_id": str(job.document_id),
            "organization_id": str(job.organization_id),
            "stage": "ocr",
        },
        correlation_id=job.correlation_id,
        idempotency_key=f"ocr-{job.id}",
    )

    return {"stage": "preparing", "next_stage": "ocr"}


def handle_ocr_stage(job: OCRJob, session: Session) -> dict[str, Any]:
    """Handle the OCR stage: text extraction via provider."""
    document = session.get(Document, job.document_id)
    if not document:
        raise StageHandlerError(
            "Document not found",
            error_class="DocumentNotFound",
            retryable=False,
        )

    # Create attempt record
    attempt = create_attempt(session, job, "ocr", "provider_selection")

    # Transition attempt to running
    transition_ocr_attempt(
        session,
        attempt,
        "running",
        actor_user_id=job.initiated_by_user_id,
        correlation_id=job.correlation_id,
    )

    try:
        # Retrieve document securely using the retrieval service
        from invoicetruth.core.config import get_settings
        from invoicetruth.storage.adapter import create_storage_adapter
        from invoicetruth.truthocr.pipeline.retrieval import SecureDocumentRetriever

        settings = get_settings()
        storage = create_storage_adapter(settings)

        retriever = SecureDocumentRetriever(session, storage)
        try:
            retrieved = retriever.retrieve_document(
                job.document_id,
                job.organization_id,
                job.initiated_by_user_id,
                validate_content=True,
                expected_checksum=document.checksum_sha256,
                current_job_id=job.id,
            )
            document_bytes = retrieved.data
        finally:
            retriever.cleanup_temp_files()

        # Embedded PDF text can be read without image rendering dependencies.
        from invoicetruth.truthocr.preprocessing import preprocess_document

        if document.content_type == "application/pdf":
            from invoicetruth.truthocr.preprocessing.pdf import analyze_pdf

            pdf_analysis = analyze_pdf(document_bytes, job.document_id)
            embedded_only = pdf_analysis.recommended_approach == "embedded"
            if embedded_only:
                preprocessing_result = None
            else:
                preprocessing_result = preprocess_document(
                    document_bytes=document_bytes,
                    content_type=document.content_type,
                    document_id=job.document_id,
                )
        else:
            pdf_analysis = None
            embedded_only = False
            preprocessing_result = preprocess_document(
                document_bytes=document_bytes,
                content_type=document.content_type,
                document_id=job.document_id,
            )

        # Store preprocessing info in attempt metadata
        attempt.provider_metadata = {
            **(attempt.provider_metadata or {}),
            "preprocessing": {
                "strategy": (
                    "embedded" if embedded_only else preprocessing_result.recommended_strategy
                ),
                "total_pages": (
                    pdf_analysis.total_pages if embedded_only else preprocessing_result.total_pages
                ),
                "pages_with_text": (
                    pdf_analysis.total_pages
                    if embedded_only
                    else preprocessing_result.pages_with_text
                ),
                "pages_needing_ocr": (
                    0 if embedded_only else preprocessing_result.pages_needing_ocr
                ),
                "warnings": [] if embedded_only else preprocessing_result.warnings,
            },
        }

        from invoicetruth.truthocr.pipeline.hybrid import (
            HybridExtractionResult,
            extract_text_hybrid,
        )
        from invoicetruth.truthocr.preprocessing import (
            extract_pdf_embedded_text,
        )
        from invoicetruth.truthocr.providers.base import OCRPageResult

        if document.content_type == "application/pdf" and embedded_only:
            embedded_pages = extract_pdf_embedded_text(document_bytes)
            pages = [
                OCRPageResult(
                    page_number=page_number,
                    text=page_text,
                    confidence=None,
                    language=None,
                    bbox_data=None,
                    extraction_method="embedded",
                )
                for page_number, page_text in embedded_pages
            ]
            hybrid_result = HybridExtractionResult(
                pages=pages,
                strategy_used="embedded",
                pages_by_method={"embedded": len(pages)},
                total_pages=len(pages),
                processing_time_ms=0,
            )
        else:
            ocr_provider = get_provider_for_stage(
                "ocr",
                content_type=document.content_type,
                file_size_bytes=document.file_size_bytes,
            )
            if not ocr_provider:
                raise StageHandlerError(
                    f"No OCR provider available for {document.content_type}",
                    error_class="ProviderNotAvailable",
                    retryable=False,
                )
            attempt.provider = ocr_provider.provider_name
            hybrid_result = extract_text_hybrid(
                session=session,
                job=job,
                document_bytes=document_bytes,
                content_type=document.content_type,
                preprocessing_result=(
                    preprocessing_result.pdf_analysis if preprocessing_result else pdf_analysis
                ),
            )

        # Convert hybrid result to OCRResult-like format for storage
        from invoicetruth.truthocr.providers.base import OCRResult

        provider_names = {page.extraction_method for page in hybrid_result.pages}
        if document.content_type == "application/pdf" and embedded_only:
            resolved_provider = "embedded_pdf"
        elif provider_names == {"embedded"}:
            resolved_provider = "embedded_pdf"
        else:
            resolved_provider = attempt.provider
        ocr_result = OCRResult(
            pages=hybrid_result.pages,
            provider=resolved_provider,
            model_version=None,
            total_pages=hybrid_result.total_pages,
            processing_time_ms=hybrid_result.processing_time_ms,
            cost_estimate="0" if provider_names == {"embedded"} else None,
            cost_currency=None,
            request_id=None,
            raw_response_ref=None,
        )

        # Store extracted text per page
        for page_result in ocr_result.pages:
            extracted_text = ExtractedText(
                ocr_job_id=job.id,
                document_id=job.document_id,
                page_number=page_result.page_number,
                text_content=page_result.text,
                extraction_method=page_result.extraction_method,
                provider=ocr_result.provider,
                confidence=page_result.confidence,
                bbox_data=page_result.bbox_data,
                language=page_result.language,
                character_count=len(page_result.text),
            )
            session.add(extracted_text)

        # Store provider metadata
        from invoicetruth.truthocr.domain.models import ProviderMetadata

        provider_meta = ProviderMetadata(
            ocr_attempt_id=attempt.id,
            provider_name=ocr_result.provider,
            model_version=ocr_result.model_version,
            request_id=ocr_result.request_id,
            latency_ms=ocr_result.processing_time_ms,
            pages_processed=ocr_result.total_pages,
            cost_estimate=ocr_result.cost_estimate,
            cost_currency=ocr_result.cost_currency,
            raw_response_ref=ocr_result.raw_response_ref,
        )
        session.add(provider_meta)

        # Mark attempt completed
        transition_ocr_attempt(
            session,
            attempt,
            "completed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        # Transition job to text_ready
        transition_ocr_job(
            session,
            job,
            "text_ready",
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="ocr_completed",
        )

        # Enqueue classification stage
        from invoicetruth.jobs.repository import enqueue_job

        enqueue_job(
            session,
            job_type="truthocr.classify",
            payload={
                "ocr_job_id": str(job.id),
                "document_id": str(job.document_id),
                "organization_id": str(job.organization_id),
                "stage": "classification",
            },
            correlation_id=job.correlation_id,
            idempotency_key=f"classify-{job.id}",
        )

        return {
            "stage": "ocr",
            "pages_processed": ocr_result.total_pages,
            "provider": ocr_result.provider,
            "next_stage": "classification",
        }

    except ProviderRateLimitError as e:
        transition_ocr_attempt(
            session,
            attempt,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
            error_class="ProviderRateLimit",
            error_detail="OCR provider rate limit exceeded",
        )
        # Re-enqueue with delay handled by job retry logic
        raise StageHandlerError(
            "Provider rate limit exceeded",
            error_class="ProviderRateLimit",
            retryable=True,
            details={"retry_after_seconds": e.retry_after_seconds},
        ) from e
    except ProviderTimeoutError as e:
        transition_ocr_attempt(
            session,
            attempt,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
            error_class="ProviderTimeout",
            error_detail="OCR provider timed out",
        )
        raise StageHandlerError(
            "Provider timeout",
            error_class="ProviderTimeout",
            retryable=True,
            details={"timeout_seconds": e.timeout_seconds},
        ) from e
    except ProviderError as e:
        transition_ocr_attempt(
            session,
            attempt,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
            error_class=e.error_class,
            error_detail="OCR provider request failed",
        )
        raise StageHandlerError(
            "OCR provider request failed",
            error_class=e.error_class,
            retryable=e.retryable,
            details=e.details,
        ) from e


def handle_classification_stage(job: OCRJob, session: Session) -> dict[str, Any]:
    """Handle the classification stage: document type classification."""
    # Get extracted text for this job
    from sqlalchemy import select

    from invoicetruth.truthocr.domain.models import ExtractedText

    text_pages = (
        session.execute(
            select(ExtractedText.text_content)
            .where(ExtractedText.ocr_job_id == job.id)
            .order_by(ExtractedText.page_number)
        )
        .scalars()
        .all()
    )

    if not text_pages:
        raise StageHandlerError(
            "No extracted text available for classification",
            error_class="NoExtractedText",
            retryable=False,
        )

    # Get classification provider
    classify_provider = get_provider_for_stage("classification")
    if not classify_provider:
        raise StageHandlerError(
            "No classification provider available",
            error_class="ProviderNotAvailable",
            retryable=False,
        )

    # Transition job from text_ready to classifying when executing classification
    if job.status == "text_ready":
        transition_ocr_job(
            session,
            job,
            "classifying",
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="classification_started",
        )

    # Create attempt
    attempt = create_attempt(session, job, "classification", classify_provider.provider_name)
    transition_ocr_attempt(
        session,
        attempt,
        "running",
        actor_user_id=job.initiated_by_user_id,
        correlation_id=job.correlation_id,
    )

    try:
        import asyncio

        result = asyncio.run(
            classify_provider.classify(
                text_pages=list(text_pages),
                job_id=job.id,
                correlation_id=job.correlation_id,
            )
        )

        # Store classification
        from invoicetruth.truthocr.domain.models import DocumentClassification, ProviderMetadata

        classification = DocumentClassification(
            document_id=job.document_id,
            ocr_job_id=job.id,
            predicted_type=result.predicted_type,
            predicted_confidence=result.confidence,
            predicted_signals=result.signals,
            review_status="unreviewed",
            provider=result.provider,
            provider_metadata=result.provider_metadata or {},
        )
        session.add(classification)
        session.flush()

        # Provider metadata
        provider_meta = ProviderMetadata(
            ocr_attempt_id=attempt.id,
            provider_name=result.provider,
            model_version=result.model_version,
            request_id=result.request_id,
            latency_ms=result.processing_time_ms,
            cost_estimate=None,
            cost_currency=None,
            raw_response_ref=None,
        )
        session.add(provider_meta)

        transition_ocr_attempt(
            session,
            attempt,
            "completed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        # Transition job
        transition_ocr_job(
            session,
            job,
            "extracting",
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="classification_completed",
        )

        # Enqueue extraction stage
        from invoicetruth.jobs.repository import enqueue_job

        enqueue_job(
            session,
            job_type="truthocr.extract",
            payload={
                "ocr_job_id": str(job.id),
                "document_id": str(job.document_id),
                "organization_id": str(job.organization_id),
                "stage": "extraction",
                "document_type": result.predicted_type,
            },
            correlation_id=job.correlation_id,
            idempotency_key=f"extract-{job.id}",
        )

        return {
            "stage": "classification",
            "predicted_type": result.predicted_type,
            "confidence": result.confidence,
            "next_stage": "extraction",
        }

    except ProviderError as e:
        transition_ocr_attempt(
            session,
            attempt,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
            error_class=e.error_class,
            error_detail="Extraction provider request failed",
        )
        raise StageHandlerError(
            f"Classification provider error: {e}",
            error_class=e.error_class,
            retryable=e.retryable,
            details=e.details,
        ) from e


def handle_extraction_stage(job: OCRJob, session: Session) -> dict[str, Any]:
    """Handle the extraction stage: structured field extraction."""
    # Get classification to determine schema
    from invoicetruth.truthocr.domain.models import (
        ExtractedText,
    )

    classification = session.execute(
        select(DocumentClassification).where(DocumentClassification.ocr_job_id == job.id)
    ).scalar_one_or_none()

    if not classification:
        raise StageHandlerError(
            "No classification available for extraction",
            error_class="NoClassification",
            retryable=False,
        )

    # Get extracted text
    text_pages = (
        session.execute(
            select(ExtractedText.text_content)
            .where(ExtractedText.ocr_job_id == job.id)
            .order_by(ExtractedText.page_number)
        )
        .scalars()
        .all()
    )

    if not text_pages:
        raise StageHandlerError(
            "No extracted text available for extraction",
            error_class="NoExtractedText",
            retryable=False,
        )

    # Determine schema from document type
    schema_name = _get_schema_for_document_type(
        classification.corrected_type or classification.predicted_type
    )
    schema = _get_extraction_schema(schema_name)

    # Get extraction provider
    extract_provider = get_provider_for_stage("extraction")
    if not extract_provider:
        raise StageHandlerError(
            "No extraction provider available",
            error_class="ProviderNotAvailable",
            retryable=False,
        )

    # Create attempt
    attempt = create_attempt(session, job, "extraction", extract_provider.provider_name)
    transition_ocr_attempt(
        session,
        attempt,
        "running",
        actor_user_id=job.initiated_by_user_id,
        correlation_id=job.correlation_id,
    )

    try:
        import asyncio

        result = asyncio.run(
            extract_provider.extract(
                text_pages=list(text_pages),
                schema=schema,
                job_id=job.id,
                correlation_id=job.correlation_id,
            )
        )

        # Store structured extraction
        from invoicetruth.truthocr.domain.models import (
            FieldExtraction,
            ProviderMetadata,
            StructuredExtraction,
        )

        extraction_method = (
            "deterministic"
            if result.provider.startswith(("deterministic", "rule_based"))
            else "llm"
        )
        extraction = StructuredExtraction(
            document_id=job.document_id,
            organization_id=job.organization_id,
            ocr_job_id=job.id,
            schema_name=schema_name,
            schema_version="1",
            extraction_data=result.extraction_data,
            extraction_method=extraction_method,
            provider=result.provider,
            status="pending_validation",
        )
        session.add(extraction)
        session.flush()

        # Store field extractions with provenance
        for field_name, field_value in result.extraction_data.items():
            provenance = result.field_provenance.get(field_name, {})
            field = FieldExtraction(
                structured_extraction_id=extraction.id,
                field_name=field_name,
                raw_value=str(field_value) if field_value is not None else None,
                normalized_value=None,
                source_page=provenance.get("page"),
                source_bbox=provenance.get("bbox"),
                source_snippet=provenance.get("snippet"),
                extraction_method=extraction_method,
                provider=result.provider,
                confidence=provenance.get("confidence"),
                validation_status="pending",
                revision=1,
            )
            session.add(field)

        # Provider metadata
        provider_meta = ProviderMetadata(
            ocr_attempt_id=attempt.id,
            provider_name=result.provider,
            model_version=result.model_version,
            request_id=result.request_id,
            latency_ms=result.processing_time_ms,
            cost_estimate=result.cost_estimate,
            cost_currency=result.cost_currency,
            raw_response_ref=result.raw_response_ref,
        )
        session.add(provider_meta)

        transition_ocr_attempt(
            session,
            attempt,
            "completed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        # Transition job
        transition_ocr_job(
            session,
            job,
            "validating",
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="extraction_completed",
        )

        # Enqueue validation stage
        from invoicetruth.jobs.repository import enqueue_job

        enqueue_job(
            session,
            job_type="truthocr.validate",
            payload={
                "ocr_job_id": str(job.id),
                "document_id": str(job.document_id),
                "organization_id": str(job.organization_id),
                "stage": "validation",
                "extraction_id": str(extraction.id),
            },
            correlation_id=job.correlation_id,
            idempotency_key=f"validate-{job.id}",
        )

        return {
            "stage": "extraction",
            "extraction_id": str(extraction.id),
            "schema": schema_name,
            "fields_extracted": len(result.extraction_data),
            "next_stage": "validation",
        }

    except ProviderError as e:
        transition_ocr_attempt(
            session,
            attempt,
            "failed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
            error_class=e.error_class,
            error_detail=str(e),
        )
        raise StageHandlerError(
            "Extraction provider request failed",
            error_class=e.error_class,
            retryable=e.retryable,
            details=e.details,
        ) from e


def handle_validation_stage(
    job: OCRJob,
    session: Session,
    extraction_id: UUID,
    notification_client: NotificationEventClient | None = None,
) -> dict[str, Any]:
    """Handle the validation stage: deterministic validation rules."""
    from invoicetruth.truthocr.extraction.validation import run_validation_rules

    extraction = session.get(StructuredExtraction, extraction_id)
    if not extraction:
        raise StageHandlerError(
            "Extraction not found",
            error_class="ExtractionNotFound",
            retryable=False,
        )

    # Create attempt
    attempt = create_attempt(session, job, "validation", "deterministic")
    transition_ocr_attempt(
        session,
        attempt,
        "running",
        actor_user_id=job.initiated_by_user_id,
        correlation_id=job.correlation_id,
    )

    try:
        # Get field extractions
        fields = (
            session.execute(
                select(FieldExtraction).where(
                    FieldExtraction.structured_extraction_id == extraction_id
                )
            )
            .scalars()
            .all()
        )

        # Run validation rules
        findings = run_validation_rules(
            extraction_data=extraction.extraction_data,
            field_extractions=fields,
            schema_name=extraction.schema_name,
        )

        # Store findings
        for finding in findings:
            vf = ValidationFinding(
                structured_extraction_id=extraction_id,
                rule_code=finding["rule_code"],
                severity=finding["severity"],
                message=finding["message"],
                expected=finding.get("expected"),
                actual=finding.get("actual"),
                field_references=finding.get("field_references"),
                rule_metadata=finding.get("rule_metadata"),
            )
            session.add(vf)

        # Determine overall validation status
        severity_counts = {"error": 0, "warning": 0, "info": 0, "critical": 0}
        for finding in findings:
            severity_counts[finding["severity"]] = severity_counts.get(finding["severity"], 0) + 1

        if severity_counts["critical"] > 0 or severity_counts["error"] > 0:
            extraction.status = "invalid"
        elif severity_counts["warning"] > 0:
            extraction.status = "review_required"
        else:
            extraction.status = "valid"

        extraction.validation_summary = severity_counts
        session.add(extraction)

        transition_ocr_attempt(
            session,
            attempt,
            "completed",
            actor_user_id=job.initiated_by_user_id,
            correlation_id=job.correlation_id,
        )

        # Determine final job status
        if extraction.status == "review_required":
            final_status = "review_required"
        elif extraction.status == "invalid":
            final_status = "review_required"  # Still needs human review
        else:
            final_status = "completed"

        transition_ocr_job(
            session,
            job,
            final_status,
            actor_user_id=job.initiated_by_user_id,
            organization_id=job.organization_id,
            correlation_id=job.correlation_id,
            reason_code="validation_completed",
        )

        document = session.get(Document, job.document_id)
        if document is not None:
            document.processing_status = final_status
            session.add(document)

        # Publish notification events
        if notification_client:
            if final_status == "review_required":
                notification_client.publish(
                    event_type="ocr.job.review_required",
                    organization_id=job.organization_id,
                    payload={
                        "ocr_job_id": str(job.id),
                        "document_id": str(job.document_id),
                        "document_name": document.original_filename if document else "Unknown",
                        "extraction_id": str(extraction_id),
                        "severity_counts": severity_counts,
                        "initiated_by_user_id": str(job.initiated_by_user_id),
                    },
                    correlation_id=job.correlation_id,
                    source_module="truthocr",
                    idempotency_key=f"truthocr:ocr.job.review_required:{job.id}",
                )
            else:
                notification_client.publish(
                    event_type="ocr.job.completed",
                    organization_id=job.organization_id,
                    payload={
                        "ocr_job_id": str(job.id),
                        "document_id": str(job.document_id),
                        "document_name": document.original_filename if document else "Unknown",
                        "extraction_id": str(extraction_id),
                        "status": extraction.status,
                        "severity_counts": severity_counts,
                        "initiated_by_user_id": str(job.initiated_by_user_id),
                    },
                    correlation_id=job.correlation_id,
                    source_module="truthocr",
                    idempotency_key=f"truthocr:ocr.job.completed:{job.id}",
                )

        return {
            "stage": "validation",
            "extraction_id": str(extraction_id),
            "status": extraction.status,
            "findings_count": len(findings),
            "severity_counts": severity_counts,
            "final_job_status": final_status,
        }

    except Exception as e:
        if attempt.status in ("pending", "running"):
            transition_ocr_attempt(
                session,
                attempt,
                "failed",
                actor_user_id=job.initiated_by_user_id,
                correlation_id=job.correlation_id,
                error_class=type(e).__name__,
                error_detail=str(e),
            )
        raise StageHandlerError(
            f"Validation failed: {e}",
            error_class="ValidationError",
            retryable=False,
        ) from e


# Schema mapping used by the extraction stage.
def _get_schema_for_document_type(doc_type: str) -> str:
    """Map document type to extraction schema."""
    schema_map = {
        "sales_invoice": "invoice_v1",
        "purchase_invoice": "invoice_v1",
        "credit_note": "credit_note_v1",
        "debit_note": "debit_note_v1",
        "purchase_order": "purchase_order_v1",
        "sales_order": "sales_order_v1",
        "delivery_challan": "delivery_challan_v1",
        "goods_receipt_note": "goods_receipt_v1",
        "proof_of_delivery": "proof_of_delivery_v1",
        "receipt": "receipt_v1",
        "bank_statement": "bank_statement_v1",
        "payment_confirmation": "payment_confirmation_v1",
        "expense_document": "expense_v1",
        "contract": "contract_v1",
        "service_agreement": "service_agreement_v1",
    }
    return schema_map.get(doc_type, "generic_v1")


def _get_extraction_schema(schema_name: str) -> dict[str, Any]:
    """Load the versioned extraction schema used by the pipeline."""
    from invoicetruth.truthocr.extraction.schemas import get_schema

    schema = get_schema(schema_name)
    if schema is None:
        raise StageHandlerError(
            "No extraction schema configured for document type",
            error_class="SchemaNotAvailable",
            retryable=False,
        )
    return schema
