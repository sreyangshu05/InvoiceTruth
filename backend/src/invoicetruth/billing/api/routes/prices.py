"""Billing Prices API Routes.

P19-007 — Pricing & Price Version Management.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.pricing_service import PricingService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-prices"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PriceResponse(BaseModel):
    id: UUID
    plan_id: UUID
    currency: str
    amount: str
    billing_interval: str
    interval_count: int
    type: str
    billing_scheme: str
    tiers: list[dict[str, Any]] | None
    usage_type: str | None
    usage_unit: str | None
    included_units: int | None
    overage_price: str | None
    tax_behavior: str
    tax_code: str | None
    effective_from: str
    effective_to: str | None
    version: int
    status: str
    created_at: str
    updated_at: str


class PriceCreateRequest(BaseModel):
    plan_id: UUID
    currency: str = Field(pattern="^[A-Z]{3}$")
    amount: Decimal = Field(ge=0)
    billing_interval: str = Field(pattern="^(day|week|month|year)$")
    interval_count: int = Field(default=1, ge=1)
    type: str = Field(default="recurring", pattern="^(recurring|usage|one_time|custom)$")
    billing_scheme: str = Field(
        default="per_unit", pattern="^(per_unit|per_seat|tiered|volume|graduated|flat|custom)$"
    )
    tiers: list[dict[str, Any]] | None = None
    usage_type: str | None = Field(default=None, pattern="^(licensed|metered)$")
    usage_unit: str | None = None
    included_units: int | None = None
    overage_price: Decimal | None = None
    tax_behavior: str = Field(default="exclusive", pattern="^(exclusive|inclusive|unspecified)$")
    tax_code: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class PriceUpdateRequest(BaseModel):
    amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    billing_interval: str | None = Field(default=None, pattern="^(day|week|month|year)$")
    interval_count: int | None = Field(default=None, ge=1)
    billing_scheme: str | None = Field(
        default=None, pattern="^(per_unit|per_seat|tiered|volume|graduated|flat|custom)$"
    )
    tiers: list[dict[str, Any]] | None = None
    usage_type: str | None = Field(default=None, pattern="^(licensed|metered)$")
    usage_unit: str | None = None
    included_units: int | None = None
    overage_price: Decimal | None = None
    tax_behavior: str | None = Field(default=None, pattern="^(exclusive|inclusive|unspecified)$")
    tax_code: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    status: str | None = Field(default=None, pattern="^(draft|active|inactive|archived)$")


class PriceTierResponse(BaseModel):
    id: UUID
    price_id: UUID
    up_to: int | None
    unit_price: str
    sort_order: int


class PriceTierCreateRequest(BaseModel):
    up_to: int | None = None
    unit_price: Decimal = Field(ge=0)
    sort_order: int = 0


class PriceVersionResponse(BaseModel):
    id: UUID
    price_id: UUID
    version: int
    currency: str
    amount: str
    billing_interval: str
    interval_count: int
    type: str
    billing_scheme: str
    tiers: list[dict[str, Any]] | None
    usage_type: str | None
    usage_unit: str | None
    included_units: int | None
    overage_price: str | None
    tax_behavior: str
    tax_code: str | None
    effective_from: str
    effective_to: str | None
    created_at: str
    created_by: UUID


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_pricing_service(
    db: Session = Depends(get_session),
) -> PricingService:
    return PricingService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# PRICE ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-prices"])


@router.post("/prices", response_model=PriceResponse, status_code=201)
def create_price(
    request: Request,
    price_data: PriceCreateRequest,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse:
    """Create a new price for a plan."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create prices",
        )

    price = pricing_service.create_price(
        plan_id=price_data.plan_id,
        currency=price_data.currency,
        amount=price_data.amount,
        billing_interval=price_data.billing_interval,
        interval_count=price_data.interval_count,
        type=price_data.type,
        billing_scheme=price_data.billing_scheme,
        tiers=price_data.tiers,
        usage_type=price_data.usage_type,
        usage_unit=price_data.usage_unit,
        included_units=price_data.included_units,
        overage_price=price_data.overage_price,
        tax_behavior=price_data.tax_behavior,
        tax_code=price_data.tax_code,
        effective_from=price_data.effective_from,
        effective_to=price_data.effective_to,
        created_by=tenant.user_id,
    )

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


@router.get("/prices", response_model=list[PriceResponse])
def list_prices(
    request: Request,
    plan_id: UUID | None = Query(None),
    currency: str | None = Query(None, pattern="^[A-Z]{3}$"),
    status: str | None = Query(None, pattern="^(draft|active|inactive|archived)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PriceResponse]:
    """List prices."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read prices",
        )

    prices = pricing_service.list_prices(
        plan_id=plan_id,
        currency=currency,
        status=status,
        limit=limit,
        offset=offset,
    )

    return [
        PriceResponse(
            id=p.id,
            plan_id=p.plan_id,
            currency=p.currency,
            amount=str(p.amount),
            billing_interval=p.billing_interval,
            interval_count=p.interval_count,
            type=p.type,
            billing_scheme=p.billing_scheme,
            tiers=p.tiers,
            usage_type=p.usage_type,
            usage_unit=p.usage_unit,
            included_units=p.included_units,
            overage_price=str(p.overage_price) if p.overage_price else None,
            tax_behavior=p.tax_behavior,
            tax_code=p.tax_code,
            effective_from=p.effective_from.isoformat(),
            effective_to=p.effective_to.isoformat() if p.effective_to else None,
            version=p.version,
            status=p.status,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in prices
    ]


@router.get("/prices/{price_id}", response_model=PriceResponse)
def get_price(
    price_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse:
    """Get a price by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read prices",
        )

    price = pricing_service.get_price(price_id)
    if not price:
        raise AppError(
            status=404,
            code="price_not_found",
            title="Price not found",
            detail="Price not found",
        )

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


@router.get("/plans/{plan_id}/prices/active", response_model=PriceResponse | None)
def get_active_price(
    plan_id: UUID,
    request: Request,
    currency: str = Query(..., pattern="^[A-Z]{3}$"),
    billing_interval: str = Query(..., pattern="^(day|week|month|year)$"),
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse | None:
    """Get active price for a plan by currency and interval."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read prices",
        )

    price = pricing_service.get_price_by_key(plan_id, currency.upper(), billing_interval)
    if not price:
        return None

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


@router.patch("/prices/{price_id}", response_model=PriceResponse)
def update_price(
    price_id: UUID,
    request: Request,
    price_data: PriceUpdateRequest,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse:
    """Update a price (creates new version)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update prices",
        )

    price = pricing_service.update_price(
        price_id=price_id,
        amount=price_data.amount,
        currency=price_data.currency,
        billing_interval=price_data.billing_interval,
        interval_count=price_data.interval_count,
        billing_scheme=price_data.billing_scheme,
        tiers=price_data.tiers,
        usage_type=price_data.usage_type,
        usage_unit=price_data.usage_unit,
        included_units=price_data.included_units,
        overage_price=price_data.overage_price,
        tax_behavior=price_data.tax_behavior,
        tax_code=price_data.tax_code,
        effective_from=price_data.effective_from,
        effective_to=price_data.effective_to,
        status=price_data.status,
        created_by=tenant.user_id,
    )

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


@router.post("/prices/{price_id}/activate", response_model=PriceResponse)
def activate_price(
    price_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse:
    """Activate a price."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot activate prices",
        )

    price = pricing_service.activate_price(price_id)

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


@router.post("/prices/{price_id}/archive", response_model=PriceResponse)
def archive_price(
    price_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceResponse:
    """Archive a price."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot archive prices",
        )

    price = pricing_service.archive_price(price_id)

    return PriceResponse(
        id=price.id,
        plan_id=price.plan_id,
        currency=price.currency,
        amount=str(price.amount),
        billing_interval=price.billing_interval,
        interval_count=price.interval_count,
        type=price.type,
        billing_scheme=price.billing_scheme,
        tiers=price.tiers,
        usage_type=price.usage_type,
        usage_unit=price.usage_unit,
        included_units=price.included_units,
        overage_price=str(price.overage_price) if price.overage_price else None,
        tax_behavior=price.tax_behavior,
        tax_code=price.tax_code,
        effective_from=price.effective_from.isoformat(),
        effective_to=price.effective_to.isoformat() if price.effective_to else None,
        version=price.version,
        status=price.status,
        created_at=price.created_at.isoformat(),
        updated_at=price.updated_at.isoformat(),
    )


# =========================================================================
# PRICE TIERS
# =========================================================================


@router.post("/prices/{price_id}/tiers", response_model=list[PriceTierResponse], status_code=201)
def create_price_tiers(
    price_id: UUID,
    request: Request,
    tiers_data: list[PriceTierCreateRequest],
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PriceTierResponse]:
    """Create or replace tier definitions for a price."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update price tiers",
        )

    tiers = pricing_service.create_price_tiers(
        price_id=price_id,
        tiers=[t.model_dump() for t in tiers_data],
    )

    return [
        PriceTierResponse(
            id=t.id,
            price_id=t.price_id,
            up_to=t.up_to,
            unit_price=str(t.unit_price),
            sort_order=t.sort_order,
        )
        for t in tiers
    ]


@router.get("/prices/{price_id}/tiers", response_model=list[PriceTierResponse])
def get_price_tiers(
    price_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PriceTierResponse]:
    """Get all tiers for a price."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read price tiers",
        )

    tiers = pricing_service.get_price_tiers(price_id)
    return [
        PriceTierResponse(
            id=t.id,
            price_id=t.price_id,
            up_to=t.up_to,
            unit_price=str(t.unit_price),
            sort_order=t.sort_order,
        )
        for t in tiers
    ]


# =========================================================================
# PRICE VERSIONS
# =========================================================================


@router.get("/prices/{price_id}/versions", response_model=list[PriceVersionResponse])
def list_price_versions(
    price_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PriceVersionResponse]:
    """List all versions of a price."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read price versions",
        )

    versions = pricing_service.get_price_versions(price_id)
    return [
        PriceVersionResponse(
            id=v.id,
            price_id=v.price_id,
            version=v.version,
            currency=v.currency,
            amount=str(v.amount),
            billing_interval=v.billing_interval,
            interval_count=v.interval_count,
            type=v.type,
            billing_scheme=v.billing_scheme,
            tiers=v.tiers,
            usage_type=v.usage_type,
            usage_unit=v.usage_unit,
            included_units=v.included_units,
            overage_price=str(v.overage_price) if v.overage_price else None,
            tax_behavior=v.tax_behavior,
            tax_code=v.tax_code,
            effective_from=v.effective_from.isoformat(),
            effective_to=v.effective_to.isoformat() if v.effective_to else None,
            created_at=v.created_at.isoformat(),
            created_by=v.created_by,
        )
        for v in versions
    ]


@router.get("/prices/{price_id}/versions/{version}", response_model=PriceVersionResponse)
def get_price_version(
    price_id: UUID,
    version: int,
    request: Request,
    db: Session = Depends(get_session),
    pricing_service: PricingService = Depends(get_pricing_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PriceVersionResponse:
    """Get a specific price version."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.price.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read price versions",
        )

    price_version = pricing_service.get_price_version(price_id, version)
    if not price_version:
        raise AppError(
            status=404,
            code="version_not_found",
            title="Version not found",
            detail="Price version not found",
        )

    return PriceVersionResponse(
        id=price_version.id,
        price_id=price_version.price_id,
        version=price_version.version,
        currency=price_version.currency,
        amount=str(price_version.amount),
        billing_interval=price_version.billing_interval,
        interval_count=price_version.interval_count,
        type=price_version.type,
        billing_scheme=price_version.billing_scheme,
        tiers=price_version.tiers,
        usage_type=price_version.usage_type,
        usage_unit=price_version.usage_unit,
        included_units=price_version.included_units,
        overage_price=str(price_version.overage_price) if price_version.overage_price else None,
        tax_behavior=price_version.tax_behavior,
        tax_code=price_version.tax_code,
        effective_from=price_version.effective_from.isoformat(),
        effective_to=price_version.effective_to.isoformat() if price_version.effective_to else None,
        created_at=price_version.created_at.isoformat(),
        created_by=price_version.created_by,
    )


def get_pricing_service(
    db: Session = Depends(get_session),
) -> PricingService:
    return PricingService(db)
