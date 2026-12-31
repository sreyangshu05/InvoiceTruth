"""EvidenceVault Export repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceExport,
    EvidenceExportItem,
)


class EvidenceExportRepository:
    """Repository for evidence exports."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, export: EvidenceExport) -> EvidenceExport:
        self._session.add(export)
        self._session.flush()
        return export

    def get_by_id(self, organization_id: UUID, export_id: UUID) -> EvidenceExport | None:
        stmt = select(EvidenceExport).where(
            EvidenceExport.id == export_id,
            EvidenceExport.organization_id == organization_id,
        )
        return self._session.scalar(stmt)

    def list_exports(
        self,
        organization_id: UUID,
        status: str | None = None,
        export_type: str | None = None,
        requested_by_user_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceExport]:
        stmt = select(EvidenceExport).where(
            EvidenceExport.organization_id == organization_id,
        )
        if status:
            stmt = stmt.where(EvidenceExport.status == status)
        if export_type:
            stmt = stmt.where(EvidenceExport.export_type == export_type)
        if requested_by_user_id:
            stmt = stmt.where(EvidenceExport.requested_by_user_id == requested_by_user_id)
        stmt = stmt.order_by(EvidenceExport.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_pending_exports(self, organization_id: UUID, limit: int = 50) -> list[EvidenceExport]:
        stmt = (
            select(EvidenceExport)
            .where(
                EvidenceExport.organization_id == organization_id,
                EvidenceExport.status.in_(["pending", "generating"]),
            )
            .order_by(EvidenceExport.created_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def get_expired_exports(self, organization_id: UUID) -> list[EvidenceExport]:
        from datetime import datetime

        stmt = select(EvidenceExport).where(
            EvidenceExport.organization_id == organization_id,
            EvidenceExport.status == "completed",
            EvidenceExport.expires_at.is_not(None),
            EvidenceExport.expires_at <= datetime.utcnow(),
        )
        return list(self._session.scalars(stmt).all())

    def update(self, export: EvidenceExport) -> EvidenceExport:
        export.updated_at = datetime.utcnow()
        self._session.add(export)
        self._session.flush()
        return export

    def mark_generating(self, export: EvidenceExport) -> EvidenceExport:
        export.status = "generating"
        export.generated_at = datetime.utcnow()
        self._session.add(export)
        self._session.flush()
        return export

    def mark_completed(
        self,
        export: EvidenceExport,
        manifest_checksum: str,
        storage_key: str,
        storage_bucket: str,
        file_size_bytes: int,
    ) -> EvidenceExport:
        export.status = "completed"
        export.completed_at = datetime.utcnow()
        export.manifest_checksum = manifest_checksum
        export.storage_key = storage_key
        export.storage_bucket = storage_bucket
        export.file_size_bytes = file_size_bytes
        self._session.add(export)
        self._session.flush()
        return export

    def mark_failed(self, export: EvidenceExport, error_message: str) -> EvidenceExport:
        export.status = "failed"
        export.error_message = error_message
        self._session.add(export)
        self._session.flush()
        return export


class EvidenceExportItemRepository:
    """Repository for evidence export items."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, item: EvidenceExportItem) -> EvidenceExportItem:
        self._session.add(item)
        self._session.flush()
        return item

    def create_batch(self, items: list[EvidenceExportItem]) -> list[EvidenceExportItem]:
        for item in items:
            self._session.add(item)
        self._session.flush()
        return items

    def get_by_id(self, item_id: UUID) -> EvidenceExportItem | None:
        return self._session.get(EvidenceExportItem, item_id)

    def list_by_export(self, export_id: UUID) -> list[EvidenceExportItem]:
        stmt = (
            select(EvidenceExportItem)
            .where(
                EvidenceExportItem.export_id == export_id,
            )
            .order_by(EvidenceExportItem.manifest_sequence.asc())
        )
        return list(self._session.scalars(stmt).all())

    def get_item(
        self, export_id: UUID, evidence_record_id: UUID, evidence_version_id: UUID
    ) -> EvidenceExportItem | None:
        stmt = select(EvidenceExportItem).where(
            EvidenceExportItem.export_id == export_id,
            EvidenceExportItem.evidence_record_id == evidence_record_id,
            EvidenceExportItem.evidence_version_id == evidence_version_id,
        )
        return self._session.scalar(stmt)

    def count_by_export(self, export_id: UUID) -> int:
        from sqlalchemy import func

        stmt = select(func.count(EvidenceExportItem.id)).where(
            EvidenceExportItem.export_id == export_id,
        )
        return self._session.scalar(stmt) or 0
