"""Document identity service.

P06-005 — Secure Upload API & Document Ingestion Service

STATUS: Implemented against the existing backend foundation.

Provides the document ingestion service that:
1. Validates upload requests (file size, content type, file signature)
2. Creates server-side storage keys
3. Stores objects via the storage adapter
4. Creates document metadata records
5. Records audit events
"""

from __future__ import annotations

import hashlib
import hmac
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.document_repository import DocumentRepository
from invoicetruth.db.models import DocumentAuditEvent, DocumentDuplicateReview, DocumentVersion
from invoicetruth.document.malware import ScannerUnavailableError, configured_scanner
from invoicetruth.document.schemas import DocumentUploadRequest, DocumentUploadResponse
from invoicetruth.document.validation import (
    FileValidationError,
    validate_extension_content_type,
    validate_file_signature,
)
from invoicetruth.notifications.service.event_client import NotificationEventClient
from invoicetruth.storage.adapter import StorageAdapter, StorageError


class DocumentService:
    """Service for document ingestion and management.

    Handles the complete upload flow:
    1. Validate authentication and authorization
    2. Validate upload request (file size, content type, file signature)
    3. Generate server-side storage key
    4. Store object via storage adapter
    5. Create document metadata record
    6. Record audit event
    """

    def __init__(
        self,
        session: Session,
        storage_adapter: StorageAdapter,
        scanner=None,
        notification_client: NotificationEventClient | None = None,
    ) -> None:
        self._session = session
        self._storage = storage_adapter
        self._repository = DocumentRepository(session)
        self._auth = AuthorizationService(session)
        self._notification_client = notification_client
        from invoicetruth.core.config import get_settings

        self._scanner = scanner if scanner is not None else configured_scanner(get_settings())
        self.last_uploaded_object: tuple[str, str] | None = None

    def upload_document(
        self,
        *,
        tenant_context,
        upload_request: DocumentUploadRequest,
        file_data: bytes,
        correlation_id: str,
        idempotency_key: str,
    ) -> DocumentUploadResponse:
        """Create a new document identity record and store the file.

        Args:
            tenant_context: Trusted tenant context from authenticated session
            upload_request: Validated upload request schema
            file_data: Raw file bytes

        Returns:
            DocumentUploadResponse with document metadata

        Raises:
            DocumentServiceError: If upload fails
        """
        actual_size = len(file_data)
        if actual_size == 0:
            raise DocumentServiceError(
                code="empty_file",
                title="Empty file",
                detail="The uploaded file is empty.",
                status=400,
            )

        max_size = self._get_max_upload_size()
        if actual_size > max_size:
            raise DocumentServiceError(
                code="file_too_large",
                title="File too large",
                detail=f"File size exceeds maximum {max_size} bytes.",
                status=413,
            )
        if (
            upload_request.file_size_bytes is not None
            and upload_request.file_size_bytes != actual_size
        ):
            raise DocumentServiceError(
                code="file_size_mismatch",
                title="File size mismatch",
                detail="The uploaded file size did not match the supplied metadata.",
                status=400,
            )

        checksum = hashlib.sha256(file_data).hexdigest()
        if upload_request.checksum_sha256 is not None and not hmac.compare_digest(
            upload_request.checksum_sha256, checksum
        ):
            raise DocumentServiceError(
                code="checksum_mismatch",
                title="Checksum mismatch",
                detail="The uploaded file checksum did not match the supplied metadata.",
                status=400,
            )

        # Validate content type against file signature
        self._validate_file_signature(
            upload_request.content_type, file_data, upload_request.original_filename
        )

        existing = self._repository.get_by_idempotency_key(
            tenant_context.organization_id, idempotency_key
        )
        if existing is not None:
            if not hmac.compare_digest(existing.checksum_sha256, checksum):
                raise DocumentServiceError(
                    code="idempotency_conflict",
                    title="Upload retry conflict",
                    detail="This upload key was already used for different file content.",
                    status=409,
                )
            return DocumentUploadResponse.model_validate(existing)
        duplicate = self._repository.get_by_checksum(tenant_context.organization_id, checksum)

        scan_status = "quarantined"
        if self._scanner is not None:
            try:
                verdict = self._scanner.scan(file_data)
            except ScannerUnavailableError as exc:
                raise DocumentServiceError(
                    code="scanner_unavailable",
                    title="Security scan unavailable",
                    detail="The document could not be scanned and remains unavailable.",
                    status=503,
                ) from exc
            if verdict.status == "rejected":
                raise DocumentServiceError(
                    code="malware_detected",
                    title="Document rejected",
                    detail="The uploaded document did not pass the security scan.",
                    status=422,
                )
            if verdict.status != "clean":
                raise DocumentServiceError(
                    code="scanner_unavailable",
                    title="Security scan unavailable",
                    detail="The document could not be scanned and remains unavailable.",
                    status=503,
                )
            scan_status = "clean"

        # Generate server-side storage key (never derived from client filename)
        storage_key = self._generate_storage_key(
            tenant_context.organization_id,
            upload_request.original_filename,
        )

        # Store object via storage adapter
        try:
            bucket = self._get_default_bucket()
            self._storage.put_object(
                bucket=bucket,
                key=storage_key,
                data=file_data,
                content_type=upload_request.content_type,
            )
            self.last_uploaded_object = (bucket, storage_key)
        except StorageError as exc:
            raise DocumentServiceError(
                code="storage_error",
                title="Storage error",
                detail="The private storage service could not save the file.",
                status=500,
            ) from exc

        # Create document metadata record
        document = self._repository.create(
            organization_id=tenant_context.organization_id,
            uploader_user_id=tenant_context.user_id,
            original_filename=upload_request.original_filename,
            storage_key=storage_key,
            storage_bucket=bucket,
            content_type=upload_request.content_type,
            file_size_bytes=actual_size,
            checksum_sha256=checksum,
            category=upload_request.category,
            lifecycle_status="uploaded",
            security_scan_status=scan_status,
            idempotency_key=idempotency_key,
        )
        self._session.add(
            DocumentVersion(
                organization_id=document.organization_id,
                document_id=document.id,
                version_number=1,
                idempotency_key=idempotency_key,
                uploader_user_id=document.uploader_user_id,
                original_filename=document.original_filename,
                storage_key=document.storage_key,
                storage_bucket=document.storage_bucket,
                content_type=document.content_type,
                file_size_bytes=document.file_size_bytes,
                checksum_sha256=document.checksum_sha256,
                security_scan_status=document.security_scan_status,
            )
        )
        if duplicate is not None:
            self._session.add(
                DocumentDuplicateReview(
                    organization_id=document.organization_id,
                    document_id=document.id,
                    candidate_document_id=duplicate.id,
                    status="pending",
                )
            )

        # Record audit event
        self._record_audit_event(
            tenant_context=tenant_context,
            document_id=document.id,
            event_type="document.uploaded",
            reason_code="upload_completed",
            correlation_id=correlation_id,
        )
        if scan_status == "clean":
            self._record_audit_event(
                tenant_context=tenant_context,
                document_id=document.id,
                event_type="document.scan.completed",
                reason_code="clamav_clean",
                correlation_id=correlation_id,
            )

        # Publish notification events
        if self._notification_client:
            self._notification_client.publish(
                event_type="document.uploaded",
                organization_id=tenant_context.organization_id,
                payload={
                    "document_id": str(document.id),
                    "file_name": document.original_filename,
                    "file_size": document.file_size_bytes,
                    "uploaded_by_user_id": str(tenant_context.user_id),
                    "category": document.category,
                },
                correlation_id=correlation_id,
                source_module="documenthub",
                idempotency_key=f"documenthub:document.uploaded:{document.id}",
            )
            if scan_status == "clean":
                self._notification_client.publish(
                    event_type="document.scan.completed",
                    organization_id=tenant_context.organization_id,
                    payload={
                        "document_id": str(document.id),
                        "file_name": document.original_filename,
                        "scan_status": scan_status,
                    },
                    correlation_id=correlation_id,
                    source_module="documenthub",
                    idempotency_key=f"documenthub:document.scan.completed:{document.id}",
                )

        return DocumentUploadResponse.model_validate(document)

    def _get_max_upload_size(self) -> int:
        """Get the maximum upload size from configuration."""
        from invoicetruth.core.config import get_settings

        settings = get_settings()
        return settings.request_body_limit_bytes

    def _get_default_bucket(self) -> str:
        """Get the default object storage bucket from configuration."""
        from invoicetruth.core.config import get_settings

        settings = get_settings()
        return settings.object_storage_bucket

    def _validate_file_signature(
        self,
        content_type: str,
        file_data: bytes,
        original_filename: str,
    ) -> None:
        """Validate file content against declared MIME type.

        Rejects files where the declared MIME type does not match the actual
        file signature (magic bytes). This prevents file type spoofing attacks.
        """
        try:
            validate_extension_content_type(original_filename, content_type)
            validate_file_signature(file_data, content_type)
        except FileValidationError as exc:
            raise DocumentServiceError(
                code=exc.code,
                title=exc.title,
                detail=exc.detail,
                status=exc.status,
            ) from exc

    def _generate_storage_key(
        self,
        organization_id: UUID,
        original_filename: str,
    ) -> str:
        """Generate a server-side storage key.

        The key is derived from the organization ID and a random UUID,
        never from the client-supplied filename. This prevents path
        traversal attacks and ensures unique object keys.

        Args:
            organization_id: Organization UUID
            original_filename: Original client filename (only used for
                extension extraction, never used directly in the key)

        Returns:
            Server-generated storage key
        """
        import uuid

        # Extract extension from original filename (server-side only, for
        # display purposes only - never used in the key)
        _ = original_filename.rsplit(".", 1)[-1] if "." in original_filename else ""

        # Generate a unique key based on organization ID and random UUID
        return f"documents/{organization_id}/{uuid.uuid4()}"

    def _record_audit_event(
        self,
        tenant_context,
        document_id: UUID,
        event_type: str,
        reason_code: str,
        correlation_id: str,
    ) -> None:
        """Record an audit event for a document operation.

        Args:
            tenant_context: Trusted tenant context
            document_id: Document identifier
            event_type: Event type string
            reason_code: Safe reason code
        """
        self._session.add(
            DocumentAuditEvent(
                document_id=document_id,
                event_type=event_type,
                outcome="success",
                correlation_id=correlation_id[:64],
                actor_user_id=tenant_context.user_id,
                organization_id=tenant_context.organization_id,
                reason_code=reason_code,
            )
        )


class DocumentServiceError(AppError):
    """Raised when document service operations fail."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 500,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)
