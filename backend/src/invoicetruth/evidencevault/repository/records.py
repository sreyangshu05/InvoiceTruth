"""EvidenceVault Record repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceDerivative,
    EvidenceRecord,
    EvidenceReference,
    EvidenceVersion,
)


class EvidenceRecordRepository:
    """Repository for evidence records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, record: EvidenceRecord) -> EvidenceRecord:
        self._session.add(record)
        self._session.flush()
        return record

    def get_by_id(self, organization_id: UUID, record_id: UUID) -> EvidenceRecord | None:
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.id == record_id,
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        return self._session.scalar(stmt)

    def get_by_source(
        self,
        organization_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
    ) -> EvidenceRecord | None:
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.source_module == source_module,
            EvidenceRecord.source_entity_type == source_entity_type,
            EvidenceRecord.source_entity_id == source_entity_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        return self._session.scalar(stmt)

    def list_records(
        self,
        organization_id: UUID,
        status: str | None = None,
        category: str | None = None,
        source_module: str | None = None,
        evidence_type: str | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceRecord]:
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(EvidenceRecord.status == status)
        if category:
            stmt = stmt.where(EvidenceRecord.category == category)
        if source_module:
            stmt = stmt.where(EvidenceRecord.source_module == source_module)
        if evidence_type:
            stmt = stmt.where(EvidenceRecord.evidence_type == evidence_type)
        if related_entity_type:
            stmt = stmt.where(EvidenceRecord.related_entity_type == related_entity_type)
        if related_entity_id:
            stmt = stmt.where(EvidenceRecord.related_entity_id == related_entity_id)
        stmt = stmt.order_by(EvidenceRecord.registered_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_records_by_document(
        self, organization_id: UUID, document_id: UUID
    ) -> list[EvidenceRecord]:
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.organization_id == organization_id,
            EvidenceRecord.document_id == document_id,
            EvidenceRecord.is_deleted.is_(False),
        )
        return list(self._session.scalars(stmt).all())

    def update(self, record: EvidenceRecord) -> EvidenceRecord:
        record.updated_at = (
            datetime.now(record.registered_at.tzinfo)
            if record.registered_at.tzinfo
            else datetime.utcnow()
        )
        self._session.add(record)
        self._session.flush()
        return record

    def soft_delete(self, record: EvidenceRecord) -> None:
        record.is_deleted = True
        record.deleted_at = datetime.utcnow()
        self._session.add(record)
        self._session.flush()


class EvidenceReferenceRepository:
    """Repository for evidence references."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, reference: EvidenceReference) -> EvidenceReference:
        self._session.add(reference)
        self._session.flush()
        return reference

    def get_by_id(self, reference_id: UUID) -> EvidenceReference | None:
        return self._session.get(EvidenceReference, reference_id)

    def list_by_record(self, evidence_record_id: UUID) -> list[EvidenceReference]:
        stmt = select(EvidenceReference).where(
            EvidenceReference.evidence_record_id == evidence_record_id,
        )
        return list(self._session.scalars(stmt).all())

    def get_by_source(
        self,
        evidence_record_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
    ) -> EvidenceReference | None:
        stmt = select(EvidenceReference).where(
            EvidenceReference.evidence_record_id == evidence_record_id,
            EvidenceReference.source_module == source_module,
            EvidenceReference.source_entity_type == source_entity_type,
            EvidenceReference.source_entity_id == source_entity_id,
        )
        return self._session.scalar(stmt)


class EvidenceVersionRepository:
    """Repository for evidence versions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, version: EvidenceVersion) -> EvidenceVersion:
        self._session.add(version)
        self._session.flush()
        return version

    def get_by_id(self, version_id: UUID) -> EvidenceVersion | None:
        return self._session.get(EvidenceVersion, version_id)

    def get_by_record_and_number(
        self, evidence_record_id: UUID, version_number: int
    ) -> EvidenceVersion | None:
        stmt = select(EvidenceVersion).where(
            EvidenceVersion.evidence_record_id == evidence_record_id,
            EvidenceVersion.version_number == version_number,
        )
        return self._session.scalar(stmt)

    def get_current_version(self, evidence_record_id: UUID) -> EvidenceVersion | None:
        stmt = (
            select(EvidenceVersion)
            .where(
                EvidenceVersion.evidence_record_id == evidence_record_id,
            )
            .order_by(EvidenceVersion.version_number.desc())
        )
        return self._session.scalar(stmt)

    def list_versions(self, evidence_record_id: UUID) -> list[EvidenceVersion]:
        stmt = (
            select(EvidenceVersion)
            .where(
                EvidenceVersion.evidence_record_id == evidence_record_id,
            )
            .order_by(EvidenceVersion.version_number.desc())
        )
        return list(self._session.scalars(stmt).all())

    def get_derivatives(self, version_id: UUID) -> list[EvidenceDerivative]:
        # This would be in EvidenceDerivativeRepository
        pass


class EvidenceDerivativeRepository:
    """Repository for evidence derivatives."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, derivative: EvidenceDerivative) -> EvidenceDerivative:
        self._session.add(derivative)
        self._session.flush()
        return derivative

    def get_by_id(self, derivative_id: UUID) -> EvidenceDerivative | None:
        return self._session.get(EvidenceDerivative, derivative_id)

    def list_by_parent_version(self, parent_version_id: UUID) -> list[EvidenceDerivative]:
        stmt = select(EvidenceDerivative).where(
            EvidenceDerivative.parent_version_id == parent_version_id,
        )
        return list(self._session.scalars(stmt).all())

    def list_by_record(self, evidence_record_id: UUID) -> list[EvidenceDerivative]:
        stmt = select(EvidenceDerivative).where(
            EvidenceDerivative.evidence_record_id == evidence_record_id,
        )
        return list(self._session.scalars(stmt).all())
