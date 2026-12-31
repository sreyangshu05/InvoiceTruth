"""TruthOCR secure document retrieval for OCR workers.

P07-006 — Secure Document Retrieval for OCR Workers

STATUS: Implemented against the existing backend foundation.

Implements secure document retrieval for the OCR processing service:

- Retrieves private files through the approved storage adapter
- Validates document ownership and processing authorization
- Uses temporary access only when necessary
- Avoids public permanent URLs
- Restricts worker access to required files
- Cleans temporary files after processing
- Prevents path traversal and unsafe file handling
- Protects against malicious or malformed documents
"""

from __future__ import annotations

import hashlib
import hmac
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.core.config import get_settings
from invoicetruth.db.models import Document
from invoicetruth.document.validation import (
    FileValidationError,
    validate_file_signature,
    validate_file_size,
)
from invoicetruth.storage.adapter import StorageAdapter, StorageError
from invoicetruth.truthocr.domain.errors import (
    DocumentNotEligibleError,
    DocumentTooLargeError,
    PreprocessingError,
    UnsupportedFormatError,
)
from invoicetruth.truthocr.pipeline.eligibility import check_document_eligibility


@dataclass(frozen=True)
class RetrievedDocument:
    """Container for a securely retrieved document."""

    document_id: UUID
    content_type: str
    file_size_bytes: int
    checksum_sha256: str
    _temp_path: Path | None = None
    _data: bytes | None = None

    @property
    def data(self) -> bytes:
        """Get document bytes (loads from temp file if needed)."""
        if self._data is not None:
            return self._data
        if self._temp_path and self._temp_path.exists():
            return self._temp_path.read_bytes()
        raise RuntimeError("Document data not available")

    @property
    def temp_path(self) -> Path | None:
        """Get temporary file path if using file-based storage."""
        return self._temp_path

    def cleanup(self) -> None:
        """Clean up temporary resources."""
        if self._temp_path and self._temp_path.exists():
            try:
                self._temp_path.unlink()
            except OSError:
                pass  # Best effort cleanup


class SecureDocumentRetriever:
    """Secure document retrieval service for OCR workers.

    Ensures that:
    - Only authorized documents are retrieved
    - Files are validated before processing
    - Temporary files are cleaned up
    - No path traversal or unsafe handling
    """

    def __init__(
        self,
        session: Session,
        storage: StorageAdapter,
        *,
        max_temp_file_size: int = 50 * 1024 * 1024,  # 50 MB
        use_temp_files: bool = True,
    ) -> None:
        self._session = session
        self._storage = storage
        self._settings = get_settings()
        self._max_temp_file_size = max_temp_file_size
        self._use_temp_files = use_temp_files
        self._temp_dir: Path | None = None

    def _get_temp_dir(self) -> Path:
        """Get or create temporary directory for document processing."""
        if self._temp_dir is None:
            self._temp_dir = Path(tempfile.mkdtemp(prefix="truthocr_"))
        return self._temp_dir

    def retrieve_document(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        *,
        validate_content: bool = True,
        expected_checksum: str | None = None,
        current_job_id: UUID | None = None,
    ) -> RetrievedDocument:
        """Retrieve a document securely for OCR processing.

        Args:
            document_id: Document to retrieve
            organization_id: Tenant organization (for authorization)
            actor_user_id: User/worker requesting access
            validate_content: Whether to validate file signature and size
            expected_checksum: Optional expected SHA-256 for integrity check
            current_job_id: Optional current OCR job ID to exclude from active job check

        Returns:
            RetrievedDocument with content and metadata

        Raises:
            DocumentNotEligibleError: If document fails eligibility checks
            StorageError: If storage retrieval fails
            PreprocessingError: If content validation fails
        """
        # Check eligibility (includes ownership, lifecycle, security scan, format, size)
        eligibility = check_document_eligibility(
            self._session,
            self._storage,
            document_id,
            organization_id,
            actor_user_id,
            current_job_id=current_job_id,
        )

        if not eligibility.eligible:
            raise DocumentNotEligibleError(
                code=eligibility.details.get("code", "not_eligible")
                if eligibility.details
                else "not_eligible",
                title="Document not eligible for retrieval",
                detail=eligibility.reason or "Document failed eligibility checks",
                status=409,
            )

        # Get document record
        document = self._session.get(Document, document_id)
        if not document:
            raise DocumentNotEligibleError(
                code="document_not_found",
                title="Document not found",
                detail="Document record not found",
                status=404,
            )

        # Retrieve from storage
        try:
            file_data = self._storage.get_object(
                bucket=document.storage_bucket,
                key=document.storage_key,
            )
        except StorageError as e:
            raise StorageError(f"Failed to retrieve document from storage: {e}") from e

        # Verify checksum
        actual_checksum = hashlib.sha256(file_data).hexdigest()
        if expected_checksum and not hmac.compare_digest(actual_checksum, expected_checksum):
            raise PreprocessingError(
                code="checksum_mismatch",
                title="Document integrity check failed",
                detail=f"Checksum mismatch: expected {expected_checksum}, got {actual_checksum}",
                document_id=str(document_id),
                stage="retrieval",
                status=400,
            )

        if document.checksum_sha256 and not hmac.compare_digest(
            actual_checksum, document.checksum_sha256
        ):
            raise PreprocessingError(
                code="checksum_mismatch",
                title="Document integrity check failed",
                detail="Retrieved document does not match stored checksum",
                document_id=str(document_id),
                stage="retrieval",
                status=400,
            )

        # Validate file size
        if validate_content:
            try:
                validate_file_size(len(file_data))
            except FileValidationError as e:
                raise DocumentTooLargeError(
                    file_size_bytes=len(file_data),
                    max_size_bytes=10 * 1024 * 1024,
                    document_id=str(document_id),
                ) from e

        # Validate file signature (magic bytes)
        if validate_content:
            try:
                validate_file_signature(file_data, document.content_type)
            except FileValidationError as e:
                raise UnsupportedFormatError(
                    content_type=document.content_type,
                    document_id=str(document_id),
                ) from e

        # Store in temp file if large, otherwise keep in memory
        temp_path = None
        data = file_data

        if self._use_temp_files and len(file_data) > 1024 * 1024:  # > 1 MB
            if len(file_data) > self._max_temp_file_size:
                raise DocumentTooLargeError(
                    file_size_bytes=len(file_data),
                    max_size_bytes=self._max_temp_file_size,
                    document_id=str(document_id),
                )

            temp_dir = self._get_temp_dir()
            # Use document ID in filename for traceability (sanitized)
            safe_name = f"{document_id.hex[:16]}.tmp"
            temp_path = temp_dir / safe_name
            temp_path.write_bytes(file_data)
            data = None  # Don't keep in memory

        return RetrievedDocument(
            document_id=document_id,
            content_type=document.content_type,
            file_size_bytes=len(file_data),
            checksum_sha256=actual_checksum,
            _temp_path=temp_path,
            _data=data,
        )

    @contextmanager
    def retrieve_as_file(
        self,
        document_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID,
        *,
        validate_content: bool = True,
    ):
        """Context manager for retrieving document as a temporary file.

        Ensures cleanup after use.

        Usage:
            with retriever.retrieve_as_file(doc_id, org_id, user_id) as temp_path:
                # Process temp_path
                pass
            # Automatically cleaned up
        """
        retrieved = self.retrieve_document(
            document_id,
            organization_id,
            actor_user_id,
            validate_content=validate_content,
        )
        try:
            # If data is in memory, write to temp file
            if retrieved._data is not None:
                temp_dir = self._get_temp_dir()
                safe_name = f"{document_id.hex[:16]}.tmp"
                temp_path = temp_dir / safe_name
                temp_path.write_bytes(retrieved._data)
                retrieved = RetrievedDocument(
                    document_id=retrieved.document_id,
                    content_type=retrieved.content_type,
                    file_size_bytes=retrieved.file_size_bytes,
                    checksum_sha256=retrieved.checksum_sha256,
                    _temp_path=temp_path,
                    _data=None,
                )

            yield retrieved.temp_path
        finally:
            retrieved.cleanup()

    def cleanup_temp_files(self) -> None:
        """Clean up all temporary files created by this retriever."""
        if self._temp_dir and self._temp_dir.exists():
            for temp_file in self._temp_dir.iterdir():
                try:
                    temp_file.unlink()
                except OSError:
                    pass
            try:
                self._temp_dir.rmdir()
            except OSError:
                pass
            self._temp_dir = None

    def __enter__(self) -> SecureDocumentRetriever:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.cleanup_temp_files()


def create_retriever(session: Session, storage: StorageAdapter) -> SecureDocumentRetriever:
    """Factory function to create a SecureDocumentRetriever."""
    return SecureDocumentRetriever(session, storage)


@contextmanager
def retrieve_document_for_ocr(
    session: Session,
    storage: StorageAdapter,
    document_id: UUID,
    organization_id: UUID,
    actor_user_id: UUID,
    *,
    validate_content: bool = True,
):
    """Convenience context manager for OCR document retrieval.

    Usage:
        with retrieve_document_for_ocr(session, storage, doc_id, org_id, user_id) as doc:
            # doc is RetrievedDocument
            data = doc.data
            # Process...
        # Cleanup automatic
    """
    retriever = SecureDocumentRetriever(session, storage)
    try:
        doc = retriever.retrieve_document(
            document_id,
            organization_id,
            actor_user_id,
            validate_content=validate_content,
        )
        yield doc
    finally:
        retriever.cleanup_temp_files()
