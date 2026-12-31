"""DiscrepancyIQ Taxonomy API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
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
from invoicetruth.discrepancyiq.schemas import (
    DiscrepancyCategoryCreate,
    DiscrepancyCategoryResponse,
    DiscrepancyCategoryUpdate,
    DiscrepancyTypeCreate,
    DiscrepancyTypeResponse,
    DiscrepancyTypeUpdate,
)
from invoicetruth.discrepancyiq.service import TaxonomyService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["discrepancyiq-taxonomy"])


def _authorized_context(request, db, capability: str):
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
            status=404,
            code="resource_unavailable",
            title="Resource unavailable",
            detail="The requested resource is unavailable.",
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


def _verify_csrf(request, db, context, settings):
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


@router.post(
    "/categories", response_model=DiscrepancyCategoryResponse, status_code=status.HTTP_201_CREATED
)
def create_category(
    request: Request,
    data: DiscrepancyCategoryCreate,
    db: Session = Depends(get_session),
) -> DiscrepancyCategoryResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TaxonomyService(db)
    category = service.create_category(data.model_dump(), UUID(context.user_id))
    return DiscrepancyCategoryResponse.model_validate(category)


@router.get("/categories", response_model=list[DiscrepancyCategoryResponse])
def list_categories(
    request: Request,
    is_active: bool | None = Query(None),
    parent_category_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
) -> list[DiscrepancyCategoryResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = TaxonomyService(db)
    categories = service.categories.list_categories(
        organization_id=organization_id,
        is_active=is_active,
        parent_category_id=parent_category_id,
    )
    return [DiscrepancyCategoryResponse.model_validate(c) for c in categories]


@router.get("/categories/tree", response_model=list[dict])
def get_category_tree(
    request: Request,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = TaxonomyService(db)
    return service.get_category_tree(organization_id)


@router.get("/categories/{category_id}", response_model=DiscrepancyCategoryResponse)
def get_category(
    request: Request,
    category_id: UUID,
    db: Session = Depends(get_session),
) -> DiscrepancyCategoryResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = TaxonomyService(db)
    category = service.categories.get_by_id(organization_id, category_id)
    if not category:
        raise AppError(
            status=404,
            code="category_not_found",
            title="Category not found",
            detail=f"Category {category_id} not found",
        )
    return DiscrepancyCategoryResponse.model_validate(category)


@router.patch("/categories/{category_id}", response_model=DiscrepancyCategoryResponse)
def update_category(
    request: Request,
    category_id: UUID,
    data: DiscrepancyCategoryUpdate,
    db: Session = Depends(get_session),
) -> DiscrepancyCategoryResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TaxonomyService(db)
    category = service.categories.get_by_id(organization_id, category_id)
    if not category:
        raise AppError(
            status=404,
            code="category_not_found",
            title="Category not found",
            detail=f"Category {category_id} not found",
        )

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(category, key, value)

    category = service.categories.update(category)
    return DiscrepancyCategoryResponse.model_validate(category)


@router.post("/types", response_model=DiscrepancyTypeResponse, status_code=status.HTTP_201_CREATED)
def create_type(
    request: Request,
    data: DiscrepancyTypeCreate,
    db: Session = Depends(get_session),
) -> DiscrepancyTypeResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TaxonomyService(db)
    dtype = service.create_type(data.model_dump(), UUID(context.user_id))
    return DiscrepancyTypeResponse.model_validate(dtype)


@router.get("/types", response_model=list[DiscrepancyTypeResponse])
def list_types(
    request: Request,
    category_id: UUID | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
) -> list[DiscrepancyTypeResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = TaxonomyService(db)
    types = service.types.list_types(
        organization_id=organization_id,
        category_id=category_id,
        is_active=is_active,
    )
    return [DiscrepancyTypeResponse.model_validate(t) for t in types]


@router.get("/types/{type_id}", response_model=DiscrepancyTypeResponse)
def get_type(
    request: Request,
    type_id: UUID,
    db: Session = Depends(get_session),
) -> DiscrepancyTypeResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.read")

    service = TaxonomyService(db)
    dtype = service.types.get_by_id(organization_id, type_id)
    if not dtype:
        raise AppError(
            status=404,
            code="type_not_found",
            title="Type not found",
            detail=f"Type {type_id} not found",
        )
    return DiscrepancyTypeResponse.model_validate(dtype)


@router.patch("/types/{type_id}", response_model=DiscrepancyTypeResponse)
def update_type(
    request: Request,
    type_id: UUID,
    data: DiscrepancyTypeUpdate,
    db: Session = Depends(get_session),
) -> DiscrepancyTypeResponse:
    context, tenant, organization_id = _authorized_context(request, db, "discrepancy.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TaxonomyService(db)
    dtype = service.types.get_by_id(organization_id, type_id)
    if not dtype:
        raise AppError(
            status=404,
            code="type_not_found",
            title="Type not found",
            detail=f"Type {type_id} not found",
        )

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(dtype, key, value)

    dtype = service.types.update(dtype)
    return DiscrepancyTypeResponse.model_validate(dtype)
