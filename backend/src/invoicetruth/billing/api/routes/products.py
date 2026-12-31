"""Billing Products API Routes.

P19-006 — SaaS Product & Plan Management Engine.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.product_service import ProductService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-products"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ProductResponse(BaseModel):
    id: UUID
    name: str
    type: str
    description: str | None
    status: str
    metadata: dict[str, Any] | None
    created_at: str
    updated_at: str


class ProductCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    type: str = Field(pattern="^(saas|usage|feature|addon)$")
    description: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] | None = None


class ProductUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    metadata: dict[str, Any] | None = None
    status: str | None = Field(default=None, pattern="^(active|archived|deprecated)$")


class PlanResponse(BaseModel):
    id: UUID
    product_id: UUID
    name: str
    description: str | None
    interval: str
    interval_count: int
    trial_days: int
    features: dict[str, Any]
    limits: dict[str, Any]
    version: int
    parent_plan_id: UUID | None
    is_public: bool
    sort_order: int
    status: str
    created_at: str
    updated_at: str


class PlanCreateRequest(BaseModel):
    product_id: UUID
    name: str = Field(min_length=1, max_length=255)
    interval: str = Field(pattern="^(day|week|month|year|custom)$")
    interval_count: int = Field(default=1, ge=1)
    trial_days: int = Field(default=0, ge=0)
    features: dict[str, Any] = Field(default_factory=dict)
    limits: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
    is_public: bool = True
    sort_order: int = 0


class PlanUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    features: dict[str, Any] | None = None
    limits: dict[str, Any] | None = None
    trial_days: int | None = Field(default=None, ge=0)
    is_public: bool | None = None
    sort_order: int | None = None
    status: str | None = Field(default=None, pattern="^(draft|active|inactive|archived)$")


class PlanFeatureResponse(BaseModel):
    id: UUID
    plan_id: UUID
    feature_key: str
    name: str
    description: str | None
    included: bool
    limit_value: int | None
    limit_unit: str | None
    sort_order: int


class PlanFeatureCreateRequest(BaseModel):
    feature_key: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    included: bool = True
    limit_value: int | None = None
    limit_unit: str | None = None
    sort_order: int = 0


class PlanLimitResponse(BaseModel):
    id: UUID
    plan_id: UUID
    limit_key: str
    name: str
    description: str | None
    limit_value: int | None
    limit_unit: str | None
    soft_limit: int | None
    hard_limit: int | None
    overage_enabled: bool
    overage_price: str | None
    overage_unit: str | None


class PlanLimitCreateRequest(BaseModel):
    limit_key: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    limit_value: int | None = None
    limit_unit: str | None = None
    soft_limit: int | None = None
    hard_limit: int | None = None
    overage_enabled: bool = True
    overage_price: Decimal | None = None
    overage_unit: str | None = None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_product_service(
    db: Session = Depends(get_session),
) -> ProductService:
    return ProductService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# PRODUCT ENDPOINTS
# =============================================================================


@router.post("/products", response_model=ProductResponse, status_code=201)
def create_product(
    request: Request,
    product_data: ProductCreateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProductResponse:
    """Create a new product."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.product.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create products",
        )

    product = product_service.create_product(
        name=product_data.name,
        type=product_data.type,
        description=product_data.description,
        metadata=product_data.metadata,
    )

    return ProductResponse(
        id=product.id,
        name=product.name,
        type=product.type,
        description=product.description,
        status=product.status,
        metadata=product.metadata,
        created_at=product.created_at.isoformat(),
        updated_at=product.updated_at.isoformat(),
    )


@router.get("/products", response_model=list[ProductResponse])
def list_products(
    request: Request,
    status: str | None = Query(None, pattern="^(active|archived|deprecated)$"),
    type: str | None = Query(None, pattern="^(saas|usage|feature|addon)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[ProductResponse]:
    """List products."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.product.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read products",
        )

    products = product_service.list_products(
        status=status,
        type=type,
        limit=limit,
        offset=offset,
    )

    return [
        ProductResponse(
            id=p.id,
            name=p.name,
            type=p.type,
            description=p.description,
            status=p.status,
            metadata=p.metadata,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in products
    ]


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProductResponse:
    """Get a product by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.product.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read products",
        )

    product = product_service.get_product(product_id)
    if not product:
        raise AppError(
            status=404,
            code="product_not_found",
            title="Product not found",
            detail="Product not found",
        )

    return ProductResponse(
        id=product.id,
        name=product.name,
        type=product.type,
        description=product.description,
        status=product.status,
        metadata=product.metadata,
        created_at=product.created_at.isoformat(),
        updated_at=product.updated_at.isoformat(),
    )


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: UUID,
    request: Request,
    product_data: ProductUpdateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProductResponse:
    """Update a product."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.product.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update products",
        )

    product = product_service.update_product(
        product_id=product_id,
        name=product_data.name,
        description=product_data.description,
        metadata=product_data.metadata,
        status=product_data.status,
    )

    return ProductResponse(
        id=product.id,
        name=product.name,
        type=product.type,
        description=product.description,
        status=product.status,
        metadata=product.metadata,
        created_at=product.created_at.isoformat(),
        updated_at=product.updated_at.isoformat(),
    )


@router.post("/products/{product_id}/archive", response_model=ProductResponse)
def archive_product(
    product_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProductResponse:
    """Archive a product."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.product.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot archive products",
        )

    product = product_service.archive_product(product_id)

    return ProductResponse(
        id=product.id,
        name=product.name,
        type=product.type,
        description=product.description,
        status=product.status,
        metadata=product.metadata,
        created_at=product.created_at.isoformat(),
        updated_at=product.updated_at.isoformat(),
    )


# =============================================================================
# PLAN ENDPOINTS
# =============================================================================


@router.post("/products/{product_id}/plans", response_model=PlanResponse, status_code=201)
def create_plan(
    product_id: UUID,
    request: Request,
    plan_data: PlanCreateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanResponse:
    """Create a new plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create plans",
        )

    plan = product_service.create_plan(
        product_id=product_id,
        name=plan_data.name,
        interval=plan_data.interval,
        interval_count=plan_data.interval_count,
        trial_days=plan_data.trial_days,
        features=plan_data.features,
        limits=plan_data.limits,
        description=plan_data.description,
        is_public=plan_data.is_public,
        sort_order=plan_data.sort_order,
        created_by=tenant.user_id,
    )

    return PlanResponse(
        id=plan.id,
        product_id=plan.product_id,
        name=plan.name,
        description=plan.description,
        interval=plan.interval,
        interval_count=plan.interval_count,
        trial_days=plan.trial_days,
        features=plan.features,
        limits=plan.limits,
        version=plan.version,
        parent_plan_id=plan.parent_plan_id,
        is_public=plan.is_public,
        sort_order=plan.sort_order,
        status=plan.status,
        created_at=plan.created_at.isoformat(),
        updated_at=plan.updated_at.isoformat(),
    )


@router.get("/plans", response_model=list[PlanResponse])
def list_plans(
    request: Request,
    product_id: UUID | None = Query(None),
    status: str | None = Query(None, pattern="^(draft|active|inactive|archived)$"),
    is_public: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PlanResponse]:
    """List plans."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read plans",
        )

    plans = product_service.list_plans(
        product_id=product_id,
        status=status,
        is_public=is_public,
        limit=limit,
        offset=offset,
    )

    return [
        PlanResponse(
            id=p.id,
            product_id=p.product_id,
            name=p.name,
            description=p.description,
            interval=p.interval,
            interval_count=p.interval_count,
            trial_days=p.trial_days,
            features=p.features,
            limits=p.limits,
            version=p.version,
            parent_plan_id=p.parent_plan_id,
            is_public=p.is_public,
            sort_order=p.sort_order,
            status=p.status,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in plans
    ]


@router.get("/plans/{plan_id}", response_model=PlanResponse)
def get_plan(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanResponse:
    """Get a plan by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read plans",
        )

    plan = product_service.get_plan(plan_id)
    if not plan:
        raise AppError(
            status=404,
            code="plan_not_found",
            title="Plan not found",
            detail="Plan not found",
        )

    return PlanResponse(
        id=plan.id,
        product_id=plan.product_id,
        name=plan.name,
        description=plan.description,
        interval=plan.interval,
        interval_count=plan.interval_count,
        trial_days=plan.trial_days,
        features=plan.features,
        limits=plan.limits,
        version=plan.version,
        parent_plan_id=plan.parent_plan_id,
        is_public=plan.is_public,
        sort_order=plan.sort_order,
        status=plan.status,
        created_at=plan.created_at.isoformat(),
        updated_at=plan.updated_at.isoformat(),
    )


@router.patch("/plans/{plan_id}", response_model=PlanResponse)
def update_plan(
    plan_id: UUID,
    request: Request,
    plan_data: PlanUpdateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanResponse:
    """Update a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update plans",
        )

    plan = product_service.update_plan(
        plan_id=plan_id,
        name=plan_data.name,
        description=plan_data.description,
        features=plan_data.features,
        limits=plan_data.limits,
        trial_days=plan_data.trial_days,
        is_public=plan_data.is_public,
        sort_order=plan_data.sort_order,
        status=plan_data.status,
    )

    return PlanResponse(
        id=plan.id,
        product_id=plan.product_id,
        name=plan.name,
        description=plan.description,
        interval=plan.interval,
        interval_count=plan.interval_count,
        trial_days=plan.trial_days,
        features=plan.features,
        limits=plan.limits,
        version=plan.version,
        parent_plan_id=plan.parent_plan_id,
        is_public=plan.is_public,
        sort_order=plan.sort_order,
        status=plan.status,
        created_at=plan.created_at.isoformat(),
        updated_at=plan.updated_at.isoformat(),
    )


@router.post("/plans/{plan_id}/activate", response_model=PlanResponse)
def activate_plan(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanResponse:
    """Activate a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot activate plans",
        )

    plan = product_service.activate_plan(plan_id)

    return PlanResponse(
        id=plan.id,
        product_id=plan.product_id,
        name=plan.name,
        description=plan.description,
        interval=plan.interval,
        interval_count=plan.interval_count,
        trial_days=plan.trial_days,
        features=plan.features,
        limits=plan.limits,
        version=plan.version,
        parent_plan_id=plan.parent_plan_id,
        is_public=plan.is_public,
        sort_order=plan.sort_order,
        status=plan.status,
        created_at=plan.created_at.isoformat(),
        updated_at=plan.updated_at.isoformat(),
    )


@router.post("/plans/{plan_id}/archive", response_model=PlanResponse)
def archive_plan(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanResponse:
    """Archive a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot archive plans",
        )

    plan = product_service.archive_plan(plan_id)

    return PlanResponse(
        id=plan.id,
        product_id=plan.product_id,
        name=plan.name,
        description=plan.description,
        interval=plan.interval,
        interval_count=plan.interval_count,
        trial_days=plan.trial_days,
        features=plan.features,
        limits=plan.limits,
        version=plan.version,
        parent_plan_id=plan.parent_plan_id,
        is_public=plan.is_public,
        sort_order=plan.sort_order,
        status=plan.status,
        created_at=plan.created_at.isoformat(),
        updated_at=plan.updated_at.isoformat(),
    )


@router.post("/plans/{plan_id}/features", response_model=PlanFeatureResponse, status_code=201)
def add_plan_feature(
    plan_id: UUID,
    request: Request,
    feature_data: PlanFeatureCreateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanFeatureResponse:
    """Add a feature to a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot add plan features",
        )

    feature = product_service.add_plan_feature(
        plan_id=plan_id,
        feature_key=feature_data.feature_key,
        name=feature_data.name,
        description=feature_data.description,
        included=feature_data.included,
        limit_value=feature_data.limit_value,
        limit_unit=feature_data.limit_unit,
        sort_order=feature_data.sort_order,
    )

    return PlanFeatureResponse(
        id=feature.id,
        plan_id=feature.plan_id,
        feature_key=feature.feature_key,
        name=feature.name,
        description=feature.description,
        included=feature.included,
        limit_value=feature.limit_value,
        limit_unit=feature.limit_unit,
        sort_order=feature.sort_order,
    )


@router.post("/plans/{plan_id}/limits", response_model=PlanLimitResponse, status_code=201)
def add_plan_limit(
    plan_id: UUID,
    request: Request,
    limit_data: PlanLimitCreateRequest,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PlanLimitResponse:
    """Add a limit to a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot add plan limits",
        )

    limit = product_service.add_plan_limit(
        plan_id=plan_id,
        limit_key=limit_data.limit_key,
        name=limit_data.name,
        description=limit_data.description,
        limit_value=limit_data.limit_value,
        limit_unit=limit_data.limit_unit,
        soft_limit=limit_data.soft_limit,
        hard_limit=limit_data.hard_limit,
        overage_enabled=limit_data.overage_enabled,
        overage_price=limit_data.overage_price,
        overage_unit=limit_data.overage_unit,
    )

    return PlanLimitResponse(
        id=limit.id,
        plan_id=limit.plan_id,
        limit_key=limit.limit_key,
        name=limit.name,
        description=limit.description,
        limit_value=limit.limit_value,
        limit_unit=limit.limit_unit,
        soft_limit=limit.soft_limit,
        hard_limit=limit.hard_limit,
        overage_enabled=limit.overage_enabled,
        overage_price=str(limit.overage_price) if limit.overage_price else None,
        overage_unit=limit.overage_unit,
    )


@router.get("/plans/{plan_id}/features", response_model=list[PlanFeatureResponse])
def list_plan_features(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PlanFeatureResponse]:
    """Get all features for a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read plan features",
        )

    features = product_service.get_plan_features(plan_id)
    return [
        PlanFeatureResponse(
            id=f.id,
            plan_id=f.plan_id,
            feature_key=f.feature_key,
            name=f.name,
            description=f.description,
            included=f.included,
            limit_value=f.limit_value,
            limit_unit=f.limit_unit,
            sort_order=f.sort_order,
        )
        for f in features
    ]


@router.get("/plans/{plan_id}/limits", response_model=list[PlanLimitResponse])
def list_plan_limits(
    plan_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    product_service: ProductService = Depends(get_product_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PlanLimitResponse]:
    """Get all limits for a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.plan.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read plan limits",
        )

    limits = product_service.get_plan_limits(plan_id)
    return [
        PlanLimitResponse(
            id=limit.id,
            plan_id=limit.plan_id,
            limit_key=limit.limit_key,
            name=limit.name,
            description=limit.description,
            limit_value=limit.limit_value,
            limit_unit=limit.limit_unit,
            soft_limit=limit.soft_limit,
            hard_limit=limit.hard_limit,
            overage_enabled=limit.overage_enabled,
            overage_price=str(limit.overage_price) if limit.overage_price else None,
            overage_unit=limit.overage_unit,
        )
        for limit in limits
    ]


def get_product_service(
    db: Session = Depends(get_session),
) -> ProductService:
    return ProductService(db)
