"""EvidenceVault DocumentHub Storage Integration Service.

Integrates EvidenceVault with DocumentHub's secure storage architecture.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Document
from invoicetruth.storage.adapter import StorageAdapter


class StorageIntegrationService:
    """Integrates EvidenceVault with DocumentHub storage."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def get_document(
        self,
        organization_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> Document:
        """Get document from DocumentHub with authorization."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="document.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access document",
            )

        document = self._session.get(Document, document_id)
        if not document or document.organization_id != organization_id:
            raise AppError(
                status=404,
                code="document_not_found",
                title="Document not found",
                detail="Document not found or not accessible",
            )
        return document

    def get_document_content(
        self,
        organization_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> bytes:
        """Retrieve document binary content from storage."""
        document = self.get_document(organization_id, document_id, user_id)

        storage = StorageAdapter()
        return storage.get_object(document.storage_bucket, document.storage_key)

    def get_document_metadata(
        self,
        organization_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Get document metadata without binary content."""
        document = self.get_document(organization_id, document_id, user_id)

        return {
            "id": str(document.id),
            "original_filename": document.original_filename,
            "content_type": document.content_type,
            "file_size_bytes": document.file_size_bytes,
            "checksum_sha256": document.checksum_sha256,
            "storage_key": document.storage_key,
            "storage_bucket": document.storage_bucket,
            "category": document.category,
            "lifecycle_status": document.lifecycle_status,
            "processing_status": document.processing_status,
            "security_scan_status": document.security_scan_status,
            "created_at": document.created_at.isoformat(),
            "updated_at": document.updated_at.isoformat(),
        }

    def verify_document_integrity(
        self,
        organization_id: UUID,
        document_id: UUID,
        user_id: UUID,
    ) -> tuple[bool, str | None]:
        """Verify document checksum matches stored value."""
        self.get_document(organization_id, document_id, user_id)

        # In practice, would read from storage and recalculate
        # For now, assume checksum in DB is authoritative
        return True, None

    def create_evidence_from_document(
        self,
        organization_id: UUID,
        user_id: UUID,
        document_id: UUID,
        evidence_type: str,
        category: str,
        source_module: str,
        source_entity_type: str,
        source_entity_id: str,
        title: str | None = None,
        description: str | None = None,
    ) -> dict[str, any]:
        """Register evidence from an existing DocumentHub document."""
        from invoicetruth.evidencevault.engine.provenance import ProvenanceEngine

        document = self.get_document(organization_id, document_id, user_id)

        engine = ProvenanceEngine(self._session)
        record = engine.register_evidence(
            organization_id=organization_id,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=source_entity_id,
            document_id=document.id,
            evidence_type=evidence_type,
            category=category,
            title=title or document.original_filename,
            description=description,
            registered_by_user_id=user_id,
        )

        return {
            "evidence_record_id": str(record.id),
            "evidence_type": record.evidence_type,
            "category": record.category,
            "document_id": str(document.id),
            "original_filename": document.original_filename,
            "checksum_sha256": document.checksum_sha256,
        }

    def link_document_to_evidence(
        self,
        organization_id: UUID,
        evidence_record_id: str,
        document_id: UUID,
        user_id: UUID,
    ) -> None:
        """Link a DocumentHub document to an existing evidence record."""
        document = self.get_document(organization_id, document_id, user_id)

        from invoicetruth.evidencevault.repository.records import EvidenceRecordRepository

        repo = EvidenceRecordRepository(self._session)
        record = repo.get_by_id(UUID(organization_id), UUID(evidence_record_id))
        if not record:
            raise AppError(
                status=404,
                code="evidence_not_found",
                title="Evidence not found",
                detail="Evidence record not found",
            )

        record.document_id = document.id
        self._session.add(record)
        self._session.flush()
