"""EvidenceVault Collection service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import (
    EvidenceBundle,
    EvidenceBundleItem,
    EvidenceCollection,
    EvidenceCollectionItem,
)
from invoicetruth.evidencevault.repository.collections import (
    EvidenceBundleItemRepository,
    EvidenceBundleRepository,
    EvidenceCollectionItemRepository,
    EvidenceCollectionRepository,
)


class CollectionService:
    """Service for evidence collections and bundles."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._collection_repo = EvidenceCollectionRepository(session)
        self._item_repo = EvidenceCollectionItemRepository(session)
        self._bundle_repo = EvidenceBundleRepository(session)
        self._bundle_item_repo = EvidenceBundleItemRepository(session)
        self._auth = AuthorizationService(session)

    # --- Collections ---

    def create_collection(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        description: str | None = None,
        collection_type: str = "manual",
        metadata: dict | None = None,
    ) -> EvidenceCollection:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create evidence collections",
            )

        collection = EvidenceCollection(
            organization_id=organization_id,
            name=name,
            description=description,
            collection_type=collection_type,
            metadata=metadata,
            created_by_user_id=user_id,
        )
        return self._collection_repo.create(collection)

    def get_collection(
        self, organization_id: UUID, collection_id: UUID, user_id: UUID
    ) -> EvidenceCollection:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence collections",
            )

        collection = self._collection_repo.get_by_id(organization_id, collection_id)
        if not collection:
            raise AppError(
                status=404,
                code="collection_not_found",
                title="Collection not found",
                detail="Evidence collection not found",
            )
        return collection

    def list_collections(
        self,
        organization_id: UUID,
        user_id: UUID,
        collection_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceCollection]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence collections",
            )

        return self._collection_repo.list_collections(
            organization_id, collection_type, limit, offset
        )

    def update_collection(
        self,
        collection_id: UUID,
        user_id: UUID,
        name: str | None = None,
        description: str | None = None,
        metadata: dict | None = None,
    ) -> EvidenceCollection:
        collection = self.get_collection(collection_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=collection.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update evidence collections",
            )

        if name is not None:
            collection.name = name
        if description is not None:
            collection.description = description
        if metadata is not None:
            collection.metadata = metadata

        return self._collection_repo.update(collection)

    def delete_collection(self, collection_id: UUID, user_id: UUID) -> None:
        collection = self.get_collection(collection_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=collection.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete evidence collections",
            )

        self._collection_repo.soft_delete(collection)

    def add_item_to_collection(
        self,
        collection_id: UUID,
        user_id: UUID,
        evidence_record_id: UUID,
        evidence_version_id: UUID | None = None,
        annotation: str | None = None,
    ) -> EvidenceCollectionItem:
        collection = self.get_collection(collection_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=collection.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot add items to collection",
            )

        item = EvidenceCollectionItem(
            collection_id=collection_id,
            evidence_record_id=evidence_record_id,
            evidence_version_id=evidence_version_id,
            annotation=annotation,
            added_by_user_id=user_id,
        )
        return self._item_repo.create(item)

    def remove_item_from_collection(
        self, collection_id: UUID, item_id: UUID, user_id: UUID
    ) -> None:
        collection = self.get_collection(collection_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=collection.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot remove items from collection",
            )

        item = self._item_repo.get_by_id(item_id)
        if not item or item.collection_id != collection_id:
            raise AppError(
                status=404,
                code="item_not_found",
                title="Item not found",
                detail="Collection item not found",
            )

        self._item_repo.remove_item(item)

    def get_collection_items(
        self, collection_id: UUID, user_id: UUID
    ) -> list[EvidenceCollectionItem]:
        self.get_collection(collection_id, user_id)
        return self._item_repo.list_by_collection(collection_id)

    # --- Bundles ---

    def create_bundle(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        description: str | None = None,
        bundle_type: str = "investigation",
        metadata: dict | None = None,
        export_id: UUID | None = None,
    ) -> EvidenceBundle:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create evidence bundles",
            )

        bundle = EvidenceBundle(
            organization_id=organization_id,
            name=name,
            description=description,
            bundle_type=bundle_type,
            metadata=metadata,
            export_id=export_id,
            created_by_user_id=user_id,
        )
        return self._bundle_repo.create(bundle)

    def get_bundle(self, organization_id: UUID, bundle_id: UUID, user_id: UUID) -> EvidenceBundle:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence bundles",
            )

        bundle = self._bundle_repo.get_by_id(organization_id, bundle_id)
        if not bundle:
            raise AppError(
                status=404,
                code="bundle_not_found",
                title="Bundle not found",
                detail="Evidence bundle not found",
            )
        return bundle

    def list_bundles(
        self,
        organization_id: UUID,
        user_id: UUID,
        bundle_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[EvidenceBundle]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence bundles",
            )

        return self._bundle_repo.list_bundles(organization_id, bundle_type, limit, offset)

    def add_item_to_bundle(
        self,
        bundle_id: UUID,
        user_id: UUID,
        evidence_record_id: UUID,
        evidence_version_id: UUID,
        role: str = "evidence",
        annotation: str | None = None,
    ) -> EvidenceBundleItem:
        bundle = self.get_bundle(bundle_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=bundle.organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot add items to bundle",
            )

        item = EvidenceBundleItem(
            bundle_id=bundle_id,
            evidence_record_id=evidence_record_id,
            evidence_version_id=evidence_version_id,
            role=role,
            annotation=annotation,
            added_by_user_id=user_id,
        )
        return self._bundle_item_repo.create(item)

    def get_bundle_items(self, bundle_id: UUID, user_id: UUID) -> list[EvidenceBundleItem]:
        self.get_bundle(bundle_id, user_id)
        return self._bundle_item_repo.list_by_bundle(bundle_id)
