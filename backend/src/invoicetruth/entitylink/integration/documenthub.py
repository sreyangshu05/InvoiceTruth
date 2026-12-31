"""EntityLink integration with DocumentHub.

P08-029 — TruthOCR Integration with DocumentHub & Downstream Modules

Implements integration points between EntityLink and DocumentHub.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.config import get_settings
from invoicetruth.db.document_repository import DocumentRepository
from invoicetruth.storage.adapter import StorageAdapter, create_storage_adapter
from invoicetruth.truthocr.domain.models import (
    DocumentClassification,
    OCRJob,
    StructuredExtraction,
)
from invoicetruth.truthocr.observability.metrics import get_metrics
from invoicetruth.truthocr.pipeline.eligibility import check_document_eligibility
from invoicetruth.truthocr.pipeline.preparation import prepare_document_processing


@dataclass(frozen=True)
class DocumentHubIntegrationResult:
    """Result of DocumentHub integration operation."""

    document_id: UUID
    ocr_job_id: UUID | None
    action: str
    success: bool
    message: str


@dataclass(frozen=True)
class DownstreamEvent:
    """Event to be published to downstream modules."""

    event_type: str
    document_id: UUID
    organization_id: UUID
    payload: dict[str, Any]
    correlation_id: str
    timestamp: datetime


class DocumentHubIntegrator:
    """Integrates EntityLink with DocumentHub and downstream modules."""

    def __init__(self, session: Session, storage: StorageAdapter) -> None:
        self._session = session
        self._storage = storage
        self._auth = AuthorizationService(session)
        self._doc_repo = DocumentRepository(session)
        self._metrics = get_metrics()

    # -------------------------------------------------------------------------
    # DocumentHub Integration
    # -------------------------------------------------------------------------

    def trigger_ocr_from_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        idempotency_key: str,
        correlation_id: str,
        force_reprocess: bool = False,
    ) -> DocumentHubIntegrationResult:
        """Trigger OCR processing from DocumentHub.

        This is called when a user clicks "Process with TruthOCR" in DocumentHub.
        """
        # Check document eligibility
        settings = get_settings()
        storage = create_storage_adapter(settings)

        eligibility = check_document_eligibility(
            self._session,
            storage,
            document_id,
            organization_id,
            actor_user_id,
            idempotency_key=idempotency_key,
            force_reprocess=force_reprocess,
        )

        if not eligibility.eligible:
            return DocumentHubIntegrationResult(
                document_id=document_id,
                ocr_job_id=None,
                action="trigger_ocr",
                success=False,
                message=eligibility.reason or "Document not eligible for OCR",
            )

        # Prepare processing
        prep_result = prepare_document_processing(
            self._session,
            storage,
            document_id,
            organization_id,
            actor_user_id,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            force_reprocess=force_reprocess,
        )

        return DocumentHubIntegrationResult(
            document_id=document_id,
            ocr_job_id=prep_result.job_id,
            action="trigger_ocr",
            success=True,
            message=prep_result.message,
        )

    def get_ocr_status_for_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get OCR processing status for DocumentHub display."""
        from invoicetruth.entitylink.domain.models import OCRJob

        job = self._session.execute(
            select(OCRJob)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == organization_id,
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not job:
            return {
                "document_id": str(document_id),
                "ocr_job_id": None,
                "ocr_status": "not_started",
            }

        return {
            "document_id": str(document_id),
            "ocr_job_id": str(job.id),
            "ocr_status": job.status,
            "current_stage": job.current_stage,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }

    def get_extraction_for_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any] | None:
        """Get the latest structured extraction for a document."""

        extraction = self._session.execute(
            select(StructuredExtraction)
            .join(OCRJob, StructuredExtraction.ocr_job_id == OCRJob.id)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == organization_id,
                OCRJob.status.in_(["completed", "review_required"]),
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not extraction:
            return None

        return {
            "extraction_id": str(extraction.id),
            "schema_name": extraction.schema_name,
            "schema_version": extraction.schema_version,
            "extraction_data": extraction.extraction_data,
            "extraction_method": extraction.extraction_method,
            "provider": extraction.provider,
            "status": extraction.status,
            "validation_summary": extraction.validation_summary,
            "created_at": extraction.created_at.isoformat(),
        }

    def get_classification_for_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any] | None:
        """Get the document classification for DocumentHub."""

        classification = self._session.execute(
            select(DocumentClassification)
            .join(OCRJob, DocumentClassification.ocr_job_id == OCRJob.id)
            .where(
                OCRJob.document_id == document_id,
                OCRJob.organization_id == organization_id,
                OCRJob.status.in_(["completed", "review_required"]),
            )
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not classification:
            return None

        return {
            "classification_id": str(classification.id),
            "predicted_type": classification.predicted_type,
            "predicted_confidence": classification.predicted_confidence,
            "corrected_type": classification.corrected_type,
            "review_status": classification.review_status,
            "provider": classification.provider,
            "created_at": classification.created_at.isoformat(),
        }

    # -------------------------------------------------------------------------
    # Downstream Module Events
    # -------------------------------------------------------------------------

    def publish_downstream_event(
        self,
        event: DownstreamEvent,
    ) -> None:
        """Publish event to downstream modules via outbox."""
        from invoicetruth.core.ids import new_id
        from invoicetruth.db.models import OutboxMessage

        outbox = OutboxMessage(
            id=new_id(),
            job_id=event.document_id,  # Using document_id as job reference
            queue_name=event.event_type,
            payload={
                "event_type": event.event_type,
                "document_id": str(event.document_id),
                "organization_id": str(event.organization_id),
                "payload": event.payload,
                "correlation_id": event.correlation_id,
                "timestamp": event.timestamp.isoformat(),
            },
        )
        self._session.add(outbox)
        self._session.flush()

    def _emit_entity_created(self, entity_id: UUID, organization_id: UUID) -> None:
        """Emit entity created event."""
        self.publish_downstream_event(
            DownstreamEvent(
                event_type="entity.created",
                document_id=entity_id,  # Using entity_id as reference
                organization_id=organization_id,
                payload={"entity_id": str(entity_id)},
                correlation_id=__import__("uuid").uuid4().hex,
                timestamp=datetime.now(__import__("datetime").UTC),
            )
        )

    def _emit_entity_updated(self, entity_id: UUID, organization_id: UUID, changes: dict) -> None:
        """Emit entity updated event."""
        self.publish_downstream_event(
            DownstreamEvent(
                event_type="entity.updated",
                document_id=entity_id,
                organization_id=organization_id,
                payload={"entity_id": str(entity_id), "changes": changes},
                correlation_id=__import__("uuid").uuid4().hex,
                timestamp=datetime.now(__import__("datetime").UTC),
            )
        )

    def _emit_match_confirmed(
        self, match_candidate_id: UUID, entity_id: UUID, organization_id: UUID
    ) -> None:
        """Emit match confirmed event."""
        self.publish_downstream_event(
            DownstreamEvent(
                event_type="entity.match.confirmed",
                document_id=match_candidate_id,
                organization_id=organization_id,
                payload={
                    "match_candidate_id": str(match_candidate_id),
                    "entity_id": str(entity_id),
                },
                correlation_id=__import__("uuid").uuid4().hex,
                timestamp=datetime.now(__import__("datetime").UTC),
            )
        )

    def _emit_match_rejected(self, match_candidate_id: UUID, organization_id: UUID) -> None:
        """Emit match rejected event."""
        self.publish_downstream_event(
            DownstreamEvent(
                event_type="entity.match.rejected",
                document_id=match_candidate_id,
                organization_id=organization_id,
                payload={"match_candidate_id": str(match_candidate_id)},
                correlation_id=__import__("uuid").uuid4().hex,
                timestamp=datetime.now(__import__("datetime").UTC),
            )
        )
