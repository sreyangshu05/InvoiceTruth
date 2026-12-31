"""EvidenceVault Collection & Bundle repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceBundle,
    EvidenceBundleItem,
    EvidenceCollection,
    EvidenceCollectionItem,
)


class EvidenceCollectionRepository:
    """Repository for evidence collections."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, collection: EvidenceCollection) -> EvidenceCollection:
        self._session.add(collection)
        self._session.flush()
        return collection

    def get_by_id(self, organization_id: UUID, collection_id: UUID) -> EvidenceCollection | None:
        stmt = select(EvidenceCollection).where(
            EvidenceCollection.id == collection_id,
            EvidenceCollection.organization_id == organization_id,
            EvidenceCollection.is_deleted.is_(False),
        )
        return self._session.scalar(stmt)

    def list_collections(
        self,
        organization_id: UUID,
        collection_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceCollection]:
        stmt = select(EvidenceCollection).where(
            EvidenceCollection.organization_id == organization_id,
            EvidenceCollection.is_deleted.is_(False),
        )
        if collection_type:
            stmt = stmt.where(EvidenceCollection.collection_type == collection_type)
        stmt = stmt.order_by(EvidenceCollection.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def update(self, collection: EvidenceCollection) -> EvidenceCollection:
        collection.updated_at = datetime.utcnow()
        self._session.add(collection)
        self._session.flush()
        return collection

    def soft_delete(self, collection: EvidenceCollection) -> None:
        collection.is_deleted = True
        collection.deleted_at = datetime.utcnow()
        self._session.add(collection)
        self._session.flush()


class EvidenceCollectionItemRepository:
    """Repository for collection items."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, item: EvidenceCollectionItem) -> EvidenceCollectionItem:
        self._session.add(item)
        self._session.flush()
        return item

    def get_by_id(self, item_id: UUID) -> EvidenceCollectionItem | None:
        return self._session.get(EvidenceCollectionItem, item_id)

    def list_by_collection(self, collection_id: UUID) -> list[EvidenceCollectionItem]:
        stmt = (
            select(EvidenceCollectionItem)
            .where(
                EvidenceCollectionItem.collection_id == collection_id,
            )
            .order_by(EvidenceCollectionItem.sort_order, EvidenceCollectionItem.added_at)
        )
        return list(self._session.scalars(stmt).all())

    def get_item(
        self, collection_id: UUID, evidence_record_id: UUID
    ) -> EvidenceCollectionItem | None:
        stmt = select(EvidenceCollectionItem).where(
            EvidenceCollectionItem.collection_id == collection_id,
            EvidenceCollectionItem.evidence_record_id == evidence_record_id,
        )
        return self._session.scalar(stmt)

    def remove_item(self, item: EvidenceCollectionItem) -> None:
        self._session.delete(item)
        self._session.flush()

    def list_by_record(self, evidence_record_id: UUID) -> list[EvidenceCollectionItem]:
        stmt = select(EvidenceCollectionItem).where(
            EvidenceCollectionItem.evidence_record_id == evidence_record_id,
        )
        return list(self._session.scalars(stmt).all())


class EvidenceBundleRepository:
    """Repository for evidence bundles."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, bundle: EvidenceBundle) -> EvidenceBundle:
        self._session.add(bundle)
        self._session.flush()
        return bundle

    def get_by_id(self, organization_id: UUID, bundle_id: UUID) -> EvidenceBundle | None:
        stmt = select(EvidenceBundle).where(
            EvidenceBundle.id == bundle_id,
            EvidenceBundle.organization_id == organization_id,
        )
        return self._session.scalar(stmt)

    def list_bundles(
        self,
        organization_id: UUID,
        bundle_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceBundle]:
        stmt = select(EvidenceBundle).where(
            EvidenceBundle.organization_id == organization_id,
        )
        if bundle_type:
            stmt = stmt.where(EvidenceBundle.bundle_type == bundle_type)
        stmt = stmt.order_by(EvidenceBundle.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_by_export(self, export_id: UUID) -> list[EvidenceBundle]:
        stmt = select(EvidenceBundle).where(
            EvidenceBundle.export_id == export_id,
        )
        return list(self._session.scalars(stmt).all())


class EvidenceBundleItemRepository:
    """Repository for bundle items."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, item: EvidenceBundleItem) -> EvidenceBundleItem:
        self._session.add(item)
        self._session.flush()
        return item

    def get_by_id(self, item_id: UUID) -> EvidenceBundleItem | None:
        return self._session.get(EvidenceBundleItem, item_id)

    def list_by_bundle(self, bundle_id: UUID) -> list[EvidenceBundleItem]:
        stmt = (
            select(EvidenceBundleItem)
            .where(
                EvidenceBundleItem.bundle_id == bundle_id,
            )
            .order_by(EvidenceBundleItem.added_at)
        )
        return list(self._session.scalars(stmt).all())

    def get_item(
        self, bundle_id: UUID, evidence_record_id: UUID, evidence_version_id: UUID
    ) -> EvidenceBundleItem | None:
        stmt = select(EvidenceBundleItem).where(
            EvidenceBundleItem.bundle_id == bundle_id,
            EvidenceBundleItem.evidence_record_id == evidence_record_id,
            EvidenceBundleItem.evidence_version_id == evidence_version_id,
        )
        return self._session.scalar(stmt)
