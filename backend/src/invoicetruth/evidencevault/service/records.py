"""EvidenceVault Record service."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Document
from invoicetruth.evidencevault.domain.models import (
    EvidenceRecord,
    EvidenceReference,
    EvidenceVersion,
)
from invoicetruth.evidencevault.engine.checksum import ChecksumEngine
from invoicetruth.evidencevault.engine.provenance import ProvenanceEngine
from invoicetruth.evidencevault.repository.records import (
    EvidenceDerivativeRepository,
    EvidenceRecordRepository,
    EvidenceReferenceRepository,
    EvidenceVersionRepository,
)


class RecordService:
    """Service for evidence record management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._record_repo = EvidenceRecordRepository(session)
        self._reference_repo = EvidenceReferenceRepository(session)
        self._version_repo = EvidenceVersionRepository(session)
        self._derivative_repo = EvidenceDerivativeRepository(session)
        self._checksum = ChecksumEngine(session)
        self._provenance = ProvenanceEngine(session)
        self._auth = AuthorizationService(session)

    def register_evidence(
        self,
        organization_id: UUID,
        user_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
        document_id: UUID | None,
        evidence_type: str,
        category: str,
        title: str | None = None,
        description: str | None = None,
        financial_period: str | None = None,
        related_transaction_id: UUID | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
    ) -> EvidenceRecord:
        """Register new evidence in the central registry."""
        # Check permissions
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.register",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot register evidence",
            )

        # Check if document exists and belongs to organization
        if document_id:
            document = self._session.get(Document, document_id)
            if not document or document.organization_id != organization_id:
                raise AppError(
                    status=404,
                    code="document_not_found",
                    title="Document not found",
                    detail="Referenced document not found",
                )

        # Check for existing record
        existing = self._record_repo.get_by_source(
            organization_id, source_module, source_entity_type, source_entity_id
        )
        if existing:
            raise AppError(
                status=409,
                code="evidence_already_registered",
                title="Evidence already registered",
                detail=f"Evidence from {source_module} already registered",
            )

        record = EvidenceRecord(
            organization_id=organization_id,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=source_entity_id,
            document_id=document_id,
            evidence_type=evidence_type,
            category=category,
            title=title,
            description=description,
            financial_period=financial_period,
            related_transaction_id=related_transaction_id,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            registered_by_user_id=user_id,
        )
        return self._record_repo.create(record)

    def get_record(self, organization_id: UUID, record_id: UUID, user_id: UUID) -> EvidenceRecord:
        """Get evidence record by ID."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence",
            )

        record = self._record_repo.get_by_id(organization_id, record_id)
        if not record:
            raise AppError(
                status=404,
                code="evidence_not_found",
                title="Evidence not found",
                detail="Evidence record not found",
            )
        return record

    def list_records(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        category: str | None = None,
        source_module: str | None = None,
        evidence_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceRecord]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence",
            )

        return self._record_repo.list_records(
            organization_id=organization_id,
            status=status,
            category=category,
            source_module=source_module,
            evidence_type=evidence_type,
            limit=limit,
            offset=offset,
        )

    def update_record(
        self,
        organization_id: UUID,
        record_id: UUID,
        user_id: UUID,
        title: str | None = None,
        description: str | None = None,
        category: str | None = None,
        status: str | None = None,
    ) -> EvidenceRecord:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,  # Need to get org from record first
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update evidence",
            )

        record = self._record_repo.get_by_id(organization_id, record_id)
        if not record:
            raise AppError(
                status=404,
                code="evidence_not_found",
                title="Evidence not found",
                detail="Evidence record not found",
            )

        # Check permissions again with correct org
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=record.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update evidence",
            )

        if title is not None:
            record.title = title
        if description is not None:
            record.description = description
        if category is not None:
            record.category = category
        if status is not None:
            record.status = status

        return self._record_repo.update(record)

    def create_version(
        self,
        record_id: UUID,
        user_id: UUID,
        document_id: UUID,
        version_type: str = "revised",
        change_summary: str | None = None,
        change_reason: str | None = None,
    ) -> EvidenceVersion:
        """Create a new version of evidence."""
        # Get record
        record = self._session.get(EvidenceRecord, record_id)
        if not record:
            raise AppError(
                status=404,
                code="evidence_not_found",
                title="Evidence not found",
                detail="Evidence record not found",
            )

        # Check permissions
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=record.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create evidence version",
            )

        # Verify document
        document = self._session.get(Document, document_id)
        if not document or document.organization_id != record.organization_id:
            raise AppError(
                status=404,
                code="document_not_found",
                title="Document not found",
                detail="Referenced document not found",
            )

        # Get current version
        current = self._version_repo.get_current_version(record_id)
        version_number = (current.version_number + 1) if current else 1

        # Calculate checksum from document
        checksum = document.checksum_sha256

        version = EvidenceVersion(
            evidence_record_id=record_id,
            version_number=version_number,
            version_type="original" if version_number == 1 else "revised",
            document_id=document_id,
            checksum_sha256=checksum,
            change_summary=change_summary,
            change_reason=change_reason,
            file_size_bytes=document.file_size_bytes,
            mime_type=document.content_type,
            registered_by_user_id=user_id,
        )

        self._session.add(version)
        self._session.flush()
        return version

    def add_reference(
        self,
        record_id: UUID,
        user_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
        reference_key: str,
        reference_metadata: dict | None = None,
    ) -> EvidenceReference:
        """Add an additional reference from a source module."""
        record = self._session.get(EvidenceRecord, record_id)
        if not record:
            raise AppError(
                status=404,
                code="evidence_not_found",
                title="Evidence not found",
                detail="Evidence record not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=record.organization_id,
            capability="evidence.register",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot add evidence reference",
            )

        # Check for existing reference
        existing = self._reference_repo.get_by_source(
            record_id,
            source_module,
            "entity",
            "id",  # Simplified
        )
        if existing:
            raise AppError(
                status=409,
                code="reference_exists",
                title="Reference already exists",
                detail="Reference from this module already exists",
            )

        reference = EvidenceReference(
            evidence_record_id=record_id,
            source_module=source_module,
            source_entity_type="entity",
            source_entity_id=source_entity_id,
            reference_key=reference_key,
            reference_metadata=reference_metadata,
            created_by_user_id=user_id,
        )
        return self._reference_repo.create(reference)

    def get_provenance(
        self, organization_id: UUID, record_id: UUID, user_id: UUID
    ) -> dict[str, Any]:
        """Get complete provenance for evidence."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence provenance",
            )

        return self._provenance.get_complete_provenance(organization_id, record_id)

    def trace_field_to_source(
        self, organization_id: UUID, record_id: UUID, user_id: UUID
    ) -> dict[str, Any]:
        """Trace evidence back to source document location."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot trace evidence",
            )

        return self._provenance.trace_field_to_source(organization_id, record_id, user_id)
