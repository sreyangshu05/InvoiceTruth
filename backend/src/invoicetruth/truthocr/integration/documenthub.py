"""TruthOCR integration with DocumentHub.

P07-029 — TruthOCR Integration with DocumentHub & Downstream Modules

STATUS: Implemented against the existing backend foundation.

Implements integration points between TruthOCR and:
- DocumentHub (document management)
- EvidenceVault (provenance storage)
- WorkflowFlow (review workflows)
- EntityLink (entity resolution)
- PurchaseVerify (purchase order matching)
- DeliveryProof (delivery verification)
- PayMatch (payment matching)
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
from invoicetruth.db.models import Document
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
    """Integrates TruthOCR with DocumentHub and downstream modules."""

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

        # Publish event for downstream modules
        return DocumentHubIntegrationResult(
            document_id=document_id,
            ocr_job_id=prep_result.job_id,
            action="trigger_ocr",
            success=True,
            message="Document queued for TruthOCR processing",
        )

    def get_ocr_status_for_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get OCR status formatted for DocumentHub display."""
        # Get latest OCR job
        job = self._session.execute(
            select(OCRJob)
            .where(OCRJob.document_id == document_id, OCRJob.organization_id == organization_id)
            .order_by(OCRJob.created_at.desc())
        ).scalar_one_or_none()

        if not job:
            return {
                "document_id": str(document_id),
                "ocr_status": "not_started",
                "message": "No OCR processing initiated",
            }

        # Get classification if available
        classification = self._session.execute(
            select(DocumentClassification).where(DocumentClassification.ocr_job_id == job.id)
        ).scalar_one_or_none()

        # Get extraction if available
        extraction = self._session.execute(
            select(StructuredExtraction).where(StructuredExtraction.ocr_job_id == job.id)
        ).scalar_one_or_none()

        return {
            "document_id": str(document_id),
            "ocr_job_id": str(job.id),
            "ocr_status": job.status,
            "current_stage": job.current_stage,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "classification": {
                "predicted_type": classification.predicted_type if classification else None,
                "corrected_type": classification.corrected_type if classification else None,
                "confidence": classification.predicted_confidence if classification else None,
                "review_status": classification.review_status if classification else None,
            }
            if classification
            else None,
            "extraction": {
                "schema_name": extraction.schema_name if extraction else None,
                "status": extraction.status if extraction else None,
                "field_count": len(extraction.extraction_data)
                if extraction and extraction.extraction_data
                else 0,
            }
            if extraction
            else None,
            "can_reprocess": job.status in ("completed", "failed", "review_required"),
            "can_cancel": job.status not in ("completed", "failed", "cancelled"),
        }

    def update_documenthub_on_completion(
        self,
        ocr_job_id: UUID,
        organization_id: UUID,
    ) -> None:
        """Update DocumentHub when OCR processing completes."""
        job = self._session.get(OCRJob, ocr_job_id)
        if not job or job.organization_id != organization_id:
            return

        document = self._session.get(Document, job.document_id)
        if not document:
            return

        # Update document processing status
        if job.status == "completed":
            document.processing_status = "completed"
        elif job.status == "failed":
            document.processing_status = "failed"
        elif job.status == "review_required":
            document.processing_status = "review_required"

        self._session.add(document)

        # The consumer outbox contract is not yet configured; status is recorded locally.

        self._session.flush()

    def trigger_reprocess_from_documenthub(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        idempotency_key: str,
        correlation_id: str,
    ) -> DocumentHubIntegrationResult:
        """Trigger reprocessing from DocumentHub (e.g., after correction)."""
        return self.trigger_ocr_from_documenthub(
            document_id=document_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
            force_reprocess=True,
        )

    # -------------------------------------------------------------------------
    # Downstream Module Events
    # -------------------------------------------------------------------------

    def _publish_downstream_event(self, event: DownstreamEvent) -> UUID:
        """Persist a tenant-scoped downstream event in the durable outbox."""
        from invoicetruth.truthocr.integration.events import publish_downstream_event

        receipt = publish_downstream_event(
            self._session,
            event_type=event.event_type,
            organization_id=event.organization_id,
            document_id=event.document_id,
            payload=event.payload,
            correlation_id=event.correlation_id,
            idempotency_key=(
                f"{event.event_type}:{event.document_id}:{event.correlation_id}"
            )[:128],
        )
        return receipt.job_id

    def register_downstream_handler(
        self,
        event_type: str,
        handler: Any,
    ) -> None:
        """Register an in-process consumer callback for a validated event contract."""
        from invoicetruth.truthocr.integration.events import register_downstream_consumer

        register_downstream_consumer(event_type, handler)

    # -------------------------------------------------------------------------
    # EvidenceVault Integration (Provenance)
    # -------------------------------------------------------------------------

    def store_provenance_in_evidencevault(
        self,
        document_id: UUID,
        organization_id: UUID,
        provenance_data: dict[str, Any],
        *,
        correlation_id: str | None = None,
    ) -> UUID:
        """Enqueue a durable EvidenceVault provenance event and return its outbox job ID."""
        from datetime import UTC

        from invoicetruth.core.ids import new_id

        event = DownstreamEvent(
            event_type="evidencevault.provenance_recorded",
            document_id=document_id,
            organization_id=organization_id,
            payload={"provenance": provenance_data},
            correlation_id=correlation_id or new_id().hex[:16],
            timestamp=datetime.now(UTC),
        )
        return self._publish_downstream_event(event)

    def get_provenance_from_evidencevault(
        self,
        document_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any] | None:
        """Return tenant-scoped persisted field provenance for a document."""
        from invoicetruth.truthocr.domain.models import FieldExtraction

        extraction = (
            self._session.execute(
                select(StructuredExtraction)
                .where(
                    StructuredExtraction.document_id == document_id,
                    StructuredExtraction.organization_id == organization_id,
                )
                .order_by(StructuredExtraction.created_at.desc())
            )
            .scalars()
            .first()
        )
        if extraction is None:
            return None
        fields = (
            self._session.execute(
                select(FieldExtraction).where(
                    FieldExtraction.structured_extraction_id == extraction.id
                )
            )
            .scalars()
            .all()
        )
        return {
            "document_id": str(document_id),
            "organization_id": str(organization_id),
            "structured_extraction_id": str(extraction.id),
            "provider": extraction.provider,
            "fields": {
                f.field_name: {
                    "raw_value": f.raw_value,
                    "source_page": f.source_page,
                    "source_bbox": f.source_bbox,
                    "source_snippet": f.source_snippet,
                    "confidence": f.confidence,
                }
                for f in fields
            },
        }

    # -------------------------------------------------------------------------
    # WorkflowFlow Integration (Review Workflows)
    # -------------------------------------------------------------------------

    def create_review_workflow(
        self,
        document_id: UUID,
        organization_id: UUID,
        reviewer_user_id: UUID,
        workflow_type: str,  # "classification_review", "extraction_review", "document_review"
        correlation_id: str,
    ) -> UUID:
        """Enqueue a WorkflowFlow review-requested outbox event."""
        from datetime import UTC

        event = DownstreamEvent(
            event_type="workflowflow.review_requested",
            document_id=document_id,
            organization_id=organization_id,
            payload={
                "reviewer_user_id": str(reviewer_user_id),
                "workflow_type": workflow_type,
            },
            correlation_id=correlation_id,
            timestamp=datetime.now(UTC),
        )
        return self._publish_downstream_event(event)

    def complete_review_workflow(
        self,
        workflow_id: UUID,
        document_id: UUID,
        organization_id: UUID,
        outcome: str,  # "approved", "rejected", "needs_revision"
        correlation_id: str,
    ) -> UUID:
        """Enqueue a WorkflowFlow review-completed outbox event."""
        from datetime import UTC

        event = DownstreamEvent(
            event_type="workflowflow.review_completed",
            document_id=document_id,
            organization_id=organization_id,
            payload={
                "workflow_id": str(workflow_id),
                "outcome": outcome,
            },
            correlation_id=correlation_id,
            timestamp=datetime.now(UTC),
        )
        return self._publish_downstream_event(event)

    # -------------------------------------------------------------------------
    # EntityLink Integration (Entity Resolution)
    # -------------------------------------------------------------------------

    def link_entities_from_extraction(
        self,
        document_id: UUID,
        organization_id: UUID,
        extraction_id: UUID,
        correlation_id: str,
    ) -> dict[str, Any]:
        """Enqueue an EntityLink resolution event for an extraction."""
        from datetime import UTC

        job_id = self._publish_downstream_event(
            DownstreamEvent(
                event_type="entitylink.entities_extracted",
                document_id=document_id,
                organization_id=organization_id,
                payload={"extraction_id": str(extraction_id)},
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )
        return {
            "status": "queued",
            "target_module": "entitylink",
            "job_id": str(job_id),
            "extraction_id": str(extraction_id),
        }

    # -------------------------------------------------------------------------
    # PurchaseVerify Integration (PO Matching)
    # -------------------------------------------------------------------------

    def match_purchase_order(
        self,
        document_id: UUID,
        organization_id: UUID,
        extraction_id: UUID,
        correlation_id: str,
    ) -> dict[str, Any]:
        """Enqueue a PurchaseVerify PO match request."""
        from datetime import UTC

        job_id = self._publish_downstream_event(
            DownstreamEvent(
                event_type="purchaseverify.po_match_requested",
                document_id=document_id,
                organization_id=organization_id,
                payload={"extraction_id": str(extraction_id)},
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )
        return {
            "status": "queued",
            "target_module": "purchaseverify",
            "job_id": str(job_id),
            "extraction_id": str(extraction_id),
        }

    def handle_po_match_result(
        self,
        document_id: UUID,
        organization_id: UUID,
        po_reference: str,
        match_result: dict[str, Any],
        correlation_id: str,
    ) -> UUID:
        """Enqueue a PurchaseVerify match-completed event."""
        from datetime import UTC

        return self._publish_downstream_event(
            DownstreamEvent(
                event_type="purchaseverify.po_match_completed",
                document_id=document_id,
                organization_id=organization_id,
                payload={
                    "po_reference": po_reference,
                    "match_result": match_result,
                },
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )

    # -------------------------------------------------------------------------
    # DeliveryProof Integration (Delivery Verification)
    # -------------------------------------------------------------------------

    def verify_delivery_against_extraction(
        self,
        document_id: UUID,
        organization_id: UUID,
        extraction_id: UUID,
        delivery_proof_id: UUID,
        correlation_id: str,
    ) -> dict[str, Any]:
        """Enqueue a DeliveryProof verification request."""
        from datetime import UTC

        job_id = self._publish_downstream_event(
            DownstreamEvent(
                event_type="deliveryproof.verification_requested",
                document_id=document_id,
                organization_id=organization_id,
                payload={
                    "extraction_id": str(extraction_id),
                    "delivery_proof_id": str(delivery_proof_id),
                },
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )
        return {
            "status": "queued",
            "target_module": "deliveryproof",
            "job_id": str(job_id),
            "delivery_proof_id": str(delivery_proof_id),
        }

    # -------------------------------------------------------------------------
    # PayMatch Integration (Payment Matching)
    # -------------------------------------------------------------------------

    def match_payment_to_invoice(
        self,
        document_id: UUID,
        organization_id: UUID,
        extraction_id: UUID,
        payment_id: UUID,
        correlation_id: str,
    ) -> dict[str, Any]:
        """Enqueue a PayMatch reconciliation request."""
        from datetime import UTC

        job_id = self._publish_downstream_event(
            DownstreamEvent(
                event_type="paymatch.match_requested",
                document_id=document_id,
                organization_id=organization_id,
                payload={
                    "extraction_id": str(extraction_id),
                    "payment_id": str(payment_id),
                },
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )
        return {
            "status": "queued",
            "target_module": "paymatch",
            "job_id": str(job_id),
            "payment_id": str(payment_id),
        }

    def handle_payment_match_result(
        self,
        document_id: UUID,
        organization_id: UUID,
        payment_id: UUID,
        match_result: dict[str, Any],
        correlation_id: str,
    ) -> UUID:
        """Enqueue a PayMatch match-completed event."""
        from datetime import UTC

        return self._publish_downstream_event(
            DownstreamEvent(
                event_type="paymatch.match_completed",
                document_id=document_id,
                organization_id=organization_id,
                payload={
                    "payment_id": str(payment_id),
                    "match_result": match_result,
                },
                correlation_id=correlation_id,
                timestamp=datetime.now(UTC),
            )
        )


def create_documenthub_integrator(
    session: Session,
    storage: StorageAdapter,
) -> DocumentHubIntegrator:
    """Factory function to create DocumentHubIntegrator."""
    return DocumentHubIntegrator(session, storage)
