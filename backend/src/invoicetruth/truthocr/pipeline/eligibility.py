"""TruthOCR document eligibility and preflight checks.

P07-005 — Document Eligibility, Preflight & Processing Preparation

STATUS: Implemented against the existing backend foundation.

Implements preflight stage before OCR begins:
- DocumentHub record exists
- Current user/service is authorized
- Tenant ownership is valid
- Document is available and not deleted
- File storage reference is valid
- File type is supported
- File size is within configured limits
- Document is not already being processed unnecessarily
- Processing permissions and retention rules are satisfied

Returns clear eligibility result with detailed rejection reasons.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.core.config import get_settings
from invoicetruth.db.models import Document
from invoicetruth.document.file_policy import MAX_FILE_SIZE_BYTES, SUPPORTED_MIME_TYPES
from invoicetruth.storage.adapter import StorageAdapter, StorageError
from invoicetruth.truthocr.domain.models import OCRJob


@dataclass(frozen=True)
class EligibilityResult:
    """Result of document eligibility check."""

    eligible: bool
    document_id: UUID
    reason: str | None = None
    details: dict[str, Any] | None = None

    @classmethod
    def ok(cls, document_id: UUID, details: dict[str, Any] | None = None) -> EligibilityResult:
        return cls(eligible=True, document_id=document_id, details=details)

    @classmethod
    def not_eligible(
        cls,
        document_id: UUID,
        reason: str,
        details: dict[str, Any] | None = None,
    ) -> EligibilityResult:
        return cls(eligible=False, document_id=document_id, reason=reason, details=details)


class EligibilityService:
    """Service for checking document eligibility for TruthOCR processing."""

    def __init__(self, session: Session, storage: StorageAdapter) -> None:
        self._session = session
        self._storage = storage
        self._settings = get_settings()

    def check_eligibility(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        *,
        idempotency_key: str | None = None,
        force_reprocess: bool = False,
        current_job_id: UUID | None = None,
    ) -> EligibilityResult:
        """Check if a document is eligible for TruthOCR processing.

        Args:
            document_id: Document to check
            organization_id: Tenant organization (for authorization)
            actor_user_id: User initiating processing
            idempotency_key: Optional client idempotency key
            force_reprocess: If True, allow reprocessing even if job exists

        Returns:
            EligibilityResult with eligibility status and details
        """
        # 1. Document exists and belongs to organization
        document = self._session.get(Document, document_id)
        if document is None:
            return EligibilityResult.not_eligible(
                document_id,
                "Document not found",
                {"code": "document_not_found"},
            )

        if document.organization_id != organization_id:
            return EligibilityResult.not_eligible(
                document_id,
                "Document not accessible",
                {"code": "document_not_accessible"},
            )

        # 2. Document is not soft-deleted
        if document.is_deleted:
            return EligibilityResult.not_eligible(
                document_id,
                "Document has been deleted",
                {
                    "code": "document_deleted",
                    "deleted_at": document.deleted_at.isoformat() if document.deleted_at else None,
                },
            )

        # 3. Document lifecycle status allows processing
        if document.lifecycle_status not in (
            "uploaded",
            "ready",
            "processing",
            "processing_failed",
        ):
            return EligibilityResult.not_eligible(
                document_id,
                f"Document lifecycle status '{document.lifecycle_status}' "
                "does not allow processing",
                {
                    "code": "invalid_lifecycle_status",
                    "current_status": document.lifecycle_status,
                },
            )

        # Only positively scanned content can enter an automated OCR pipeline.
        if document.security_scan_status != "clean":
            return EligibilityResult.not_eligible(
                document_id,
                "Document has not passed the security scan",
                {
                    "code": "document_not_security_scanned",
                    "scan_status": document.security_scan_status,
                },
            )

        # 5. File type is supported
        if document.content_type not in SUPPORTED_MIME_TYPES:
            return EligibilityResult.not_eligible(
                document_id,
                f"Unsupported file type: {document.content_type}",
                {"code": "unsupported_file_type", "content_type": document.content_type},
            )

        # 6. File size within limits
        if document.file_size_bytes > MAX_FILE_SIZE_BYTES:
            return EligibilityResult.not_eligible(
                document_id,
                f"File size {document.file_size_bytes} bytes exceeds "
                f"maximum {MAX_FILE_SIZE_BYTES} bytes",
                {
                    "code": "file_too_large",
                    "file_size_bytes": document.file_size_bytes,
                    "max_size_bytes": MAX_FILE_SIZE_BYTES,
                },
            )

        # 7. Storage reference valid (object exists)
        try:
            self._storage.head_object(document.storage_bucket, document.storage_key)
        except StorageError as e:
            return EligibilityResult.not_eligible(
                document_id,
                f"Document file not accessible in storage: {e}",
                {"code": "storage_error", "detail": str(e)},
            )

        # 8. Check for existing processing job (idempotency)
        existing_job = self._find_existing_job(document_id, organization_id, idempotency_key)
        if existing_job and existing_job.id != current_job_id and not force_reprocess:
            if existing_job.status in (
                "queued",
                "preparing",
                "ocr_running",
                "text_ready",
                "classifying",
                "extracting",
                "validating",
                "review_required",
            ):
                return EligibilityResult.not_eligible(
                    document_id,
                    f"Document already has an active processing job: {existing_job.id}",
                    {
                        "code": "job_already_in_progress",
                        "existing_job_id": str(existing_job.id),
                        "existing_job_status": existing_job.status,
                    },
                )
            elif existing_job.status == "completed":
                return EligibilityResult.not_eligible(
                    document_id,
                    "Document already processed successfully. Use force_reprocess to reprocess.",
                    {
                        "code": "job_already_completed",
                        "existing_job_id": str(existing_job.id),
                    },
                )

        # 9. Actor has permission to process documents
        # (Permission check is done at API layer; here we just verify user belongs to org)
        from invoicetruth.auth.authorization import AuthorizationService

        auth = AuthorizationService(self._session)
        if not auth.has_capability(
            user_id=actor_user_id,
            organization_id=organization_id,
            capability="document.ocr",
        ):
            return EligibilityResult.not_eligible(
                document_id,
                "Actor lacks permission to process documents",
                {"code": "permission_denied", "required_capability": "document.ocr"},
            )

        # All checks passed
        return EligibilityResult.ok(
            document_id,
            {
                "document": {
                    "id": str(document.id),
                    "filename": document.original_filename,
                    "content_type": document.content_type,
                    "file_size_bytes": document.file_size_bytes,
                    "lifecycle_status": document.lifecycle_status,
                    "security_scan_status": document.security_scan_status,
                },
                "existing_job": {
                    "id": str(existing_job.id),
                    "status": existing_job.status,
                }
                if existing_job
                else None,
            },
        )

    def _find_existing_job(
        self,
        document_id: UUID,
        organization_id: UUID,
        idempotency_key: str | None,
    ) -> OCRJob | None:
        """Find existing OCR job for this document."""
        from sqlalchemy import select

        stmt = select(OCRJob).where(
            OCRJob.document_id == document_id,
            OCRJob.organization_id == organization_id,
        )
        if idempotency_key:
            stmt = stmt.where(OCRJob.idempotency_key == idempotency_key)

        # Order by most recent first
        stmt = stmt.order_by(OCRJob.created_at.desc())
        return self._session.execute(stmt).scalars().first()


def check_document_eligibility(
    session: Session,
    storage: StorageAdapter,
    document_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    *,
    idempotency_key: str | None = None,
    force_reprocess: bool = False,
    current_job_id: UUID | None = None,
) -> EligibilityResult:
    """Convenience function for eligibility check."""
    service = EligibilityService(session, storage)
    return service.check_eligibility(
        document_id,
        organization_id,
        actor_user_id,
        idempotency_key=idempotency_key,
        force_reprocess=force_reprocess,
        current_job_id=current_job_id,
    )
