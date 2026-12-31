"""EvidenceVault Collections & Bundles API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.schemas.collections import (
    EvidenceBundleCreate,
    EvidenceBundleItemCreate,
    EvidenceBundleItemResponse,
    EvidenceBundleResponse,
    EvidenceCollectionCreate,
    EvidenceCollectionItemCreate,
    EvidenceCollectionItemResponse,
    EvidenceCollectionResponse,
    EvidenceCollectionUpdate,
)
from invoicetruth.evidencevault.service.collections import CollectionService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-collections"])


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, organization_id


def _verify_csrf(request: Request, db: Session, context, settings):
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


# --- Collections ---


@router.post("", response_model=EvidenceCollectionResponse, status_code=status.HTTP_201_CREATED)
def create_collection(
    request: Request,
    data: EvidenceCollectionCreate,
    db: Session = Depends(get_session),
) -> EvidenceCollectionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    collection = service.create_collection(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        name=data.name,
        description=data.description,
        collection_type=data.collection_type,
        metadata=data.metadata,
    )
    return EvidenceCollectionResponse.model_validate(collection)


@router.get("", response_model=list[EvidenceCollectionResponse])
def list_collections(
    request: Request,
    collection_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[EvidenceCollectionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    collections = service.list_collections(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        collection_type=collection_type,
        limit=limit,
        offset=offset,
    )
    return [EvidenceCollectionResponse.model_validate(c) for c in collections]


@router.get("/{collection_id}", response_model=EvidenceCollectionResponse)
def get_collection(
    request: Request,
    collection_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceCollectionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    collection = service.get_collection(organization_id, collection_id, UUID(context.user_id))
    return EvidenceCollectionResponse.model_validate(collection)


@router.patch("/{collection_id}", response_model=EvidenceCollectionResponse)
def update_collection(
    request: Request,
    collection_id: UUID,
    data: EvidenceCollectionUpdate,
    db: Session = Depends(get_session),
) -> EvidenceCollectionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    collection = service.update_collection(
        collection_id=collection_id,
        user_id=UUID(context.user_id),
        name=data.name,
        description=data.description,
        metadata=data.metadata,
    )
    return EvidenceCollectionResponse.model_validate(collection)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(
    request: Request,
    collection_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    service.delete_collection(collection_id, UUID(context.user_id))


@router.post(
    "/{collection_id}/items",
    response_model=EvidenceCollectionItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_collection_item(
    request: Request,
    collection_id: UUID,
    data: EvidenceCollectionItemCreate,
    db: Session = Depends(get_session),
) -> EvidenceCollectionItemResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    item = service.add_item_to_collection(
        collection_id=collection_id,
        user_id=UUID(context.user_id),
        evidence_record_id=data.evidence_record_id,
        evidence_version_id=data.evidence_version_id,
        annotation=data.annotation,
    )
    return EvidenceCollectionItemResponse.model_validate(item)


@router.get("/{collection_id}/items", response_model=list[EvidenceCollectionItemResponse])
def list_collection_items(
    request: Request,
    collection_id: UUID,
    db: Session = Depends(get_session),
) -> list[EvidenceCollectionItemResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    items = service.get_collection_items(collection_id, UUID(context.user_id))
    return [EvidenceCollectionItemResponse.model_validate(i) for i in items]


@router.delete("/{collection_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_collection_item(
    request: Request,
    collection_id: UUID,
    item_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    service.remove_item_from_collection(collection_id, item_id, UUID(context.user_id))


# --- Bundles ---


@router.post("/bundles", response_model=EvidenceBundleResponse, status_code=status.HTTP_201_CREATED)
def create_bundle(
    request: Request,
    data: EvidenceBundleCreate,
    db: Session = Depends(get_session),
) -> EvidenceBundleResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    bundle = service.create_bundle(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        name=data.name,
        description=data.description,
        bundle_type=data.bundle_type,
        metadata=data.metadata,
        export_id=data.export_id,
    )
    return EvidenceBundleResponse.model_validate(bundle)


@router.get("/bundles", response_model=list[EvidenceBundleResponse])
def list_bundles(
    request: Request,
    bundle_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[EvidenceBundleResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    bundles = service.list_bundles(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        bundle_type=bundle_type,
        limit=limit,
        offset=offset,
    )
    return [EvidenceBundleResponse.model_validate(b) for b in bundles]


@router.get("/bundles/{bundle_id}", response_model=EvidenceBundleResponse)
def get_bundle(
    request: Request,
    bundle_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceBundleResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    bundle = service.get_bundle(organization_id, bundle_id, UUID(context.user_id))
    return EvidenceBundleResponse.model_validate(bundle)


@router.post(
    "/bundles/{bundle_id}/items",
    response_model=EvidenceBundleItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_bundle_item(
    request: Request,
    bundle_id: UUID,
    data: EvidenceBundleItemCreate,
    db: Session = Depends(get_session),
) -> EvidenceBundleItemResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = CollectionService(db)
    item = service.add_item_to_bundle(
        bundle_id=bundle_id,
        user_id=UUID(context.user_id),
        evidence_record_id=data.evidence_record_id,
        evidence_version_id=data.evidence_version_id,
        role=data.role,
        annotation=data.annotation,
    )
    return EvidenceBundleItemResponse.model_validate(item)


@router.get("/bundles/{bundle_id}/items", response_model=list[EvidenceBundleItemResponse])
def list_bundle_items(
    request: Request,
    bundle_id: UUID,
    db: Session = Depends(get_session),
) -> list[EvidenceBundleItemResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = CollectionService(db)
    items = service.get_bundle_items(bundle_id, UUID(context.user_id))
    return [EvidenceBundleItemResponse.model_validate(i) for i in items]
