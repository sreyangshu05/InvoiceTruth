"""Billing Coupons API Routes.

P19-009 — Pricing Page & Public Plan Comparison Interface.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.coupon_service import CouponService
from invoicetruth.billing.service.discount_service import DiscountService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-coupons"])


# =============================================================================
# SCHEMAS
# =============================================================================


class CouponResponse(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    discount_type: str
    discount_value: str
    currency: str | None
    duration: str
    duration_months: int | None
    max_redemptions: int | None
    redemption_count: int
    applies_to: str
    plan_ids: list[str] | None
    first_payment_only: bool
    minimum_amount: str | None
    valid_from: str
    valid_until: str | None
    is_active: bool
    created_at: str
    updated_at: str


class CouponCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=50, pattern="^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    discount_type: str = Field(pattern="^(percentage|fixed_amount|free_trial_extension)$")
    discount_value: Decimal = Field(gt=0)
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    duration: str = Field(default="forever", pattern="^(once|repeating|forever)$")
    duration_months: int | None = Field(default=None, ge=1)
    max_redemptions: int | None = Field(default=None, ge=1)
    applies_to: str = Field(
        default="all_plans", pattern="^(all_plans|specific_plans|all_products)$"
    )
    plan_ids: list[UUID] | None = None
    first_payment_only: bool = False
    minimum_amount: Decimal | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    description: str | None = None


class CouponUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    discount_value: Decimal | None = Field(default=None, gt=0)
    duration: str | None = Field(default=None, pattern="^(once|repeating|forever)$")
    duration_months: int | None = None
    max_redemptions: int | None = None
    applies_to: str | None = Field(
        default=None, pattern="^(all_plans|specific_plans|all_products)$"
    )
    plan_ids: list[UUID] | None = None
    is_active: bool | None = None
    valid_until: datetime | None = None


class DiscountResponse(BaseModel):
    id: UUID
    subscription_id: UUID
    coupon_id: UUID | None
    discount_type: str
    discount_value: str
    currency: str | None
    duration: str
    duration_months: int | None
    start_date: str
    end_date: str | None
    is_active: bool
    created_at: str
    updated_at: str


class DiscountCreateRequest(BaseModel):
    subscription_id: UUID
    discount_type: str = Field(pattern="^(percentage|fixed_amount|free_trial_extension)$")
    discount_value: Decimal = Field(gt=0)
    currency: str | None = None
    duration: str = Field(default="forever", pattern="^(once|repeating|forever)$")
    duration_months: int | None = None
    start_date: date | None = None
    end_date: date | None = None


class DiscountUpdateRequest(BaseModel):
    discount_value: Decimal | None = Field(default=None, gt=0)
    duration: str | None = Field(default=None, pattern="^(once|repeating|forever)$")
    duration_months: int | None = None
    end_date: date | None = None
    is_active: bool | None = None


class CouponStatsResponse(BaseModel):
    coupon_id: str
    code: str
    name: str
    total_redemptions: int
    max_redemptions: int | None
    remaining_redemptions: int | None
    total_discount_given: str
    is_active: bool
    valid_from: str
    valid_until: str | None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_coupon_service(
    db: Session = Depends(get_session),
) -> CouponService:
    return CouponService(db)


def get_discount_service(
    db: Session = Depends(get_session),
) -> DiscountService:
    return DiscountService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# COUPON ENDPOINTS
# =========================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-coupons"])


@router.post("/coupons", response_model=CouponResponse, status_code=201)
def create_coupon(
    request: Request,
    coupon_data: CouponCreateRequest,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponResponse:
    """Create a new coupon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create coupons",
        )

    coupon = coupon_service.create_coupon(
        code=coupon_data.code,
        name=coupon_data.name,
        discount_type=coupon_data.discount_type,
        discount_value=coupon_data.discount_value,
        currency=coupon_data.currency,
        duration=coupon_data.duration,
        duration_months=coupon_data.duration_months,
        max_redemptions=coupon_data.max_redemptions,
        applies_to=coupon_data.applies_to,
        plan_ids=coupon_data.plan_ids,
        first_payment_only=coupon_data.first_payment_only,
        minimum_amount=coupon_data.minimum_amount,
        valid_from=coupon_data.valid_from,
        valid_until=coupon_data.valid_until,
        description=coupon_data.description,
        created_by=tenant.user_id,
    )

    return CouponResponse(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        description=coupon.description,
        discount_type=coupon.discount_type,
        discount_value=str(coupon.discount_value),
        currency=coupon.currency,
        duration=coupon.duration,
        duration_months=coupon.duration_months,
        max_redemptions=coupon.max_redemptions,
        redemption_count=coupon.redemption_count,
        applies_to=coupon.applies_to,
        plan_ids=[str(p) for p in coupon.plan_ids] if coupon.plan_ids else None,
        first_payment_only=coupon.first_payment_only,
        minimum_amount=str(coupon.minimum_amount) if coupon.minimum_amount else None,
        valid_from=coupon.valid_from.isoformat(),
        valid_until=coupon.valid_until.isoformat() if coupon.valid_until else None,
        is_active=coupon.is_active,
        created_at=coupon.created_at.isoformat(),
        updated_at=coupon.updated_at.isoformat(),
    )


@router.get("/coupons", response_model=list[CouponResponse])
def list_coupons(
    request: Request,
    is_active: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[CouponResponse]:
    """List coupons."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupons",
        )

    coupons = coupon_service.list_coupons(
        is_active=is_active,
        limit=limit,
        offset=offset,
    )

    return [
        CouponResponse(
            id=c.id,
            code=c.code,
            name=c.name,
            description=c.description,
            discount_type=c.discount_type,
            discount_value=str(c.discount_value),
            currency=c.currency,
            duration=c.duration,
            duration_months=c.duration_months,
            max_redemptions=c.max_redemptions,
            redemption_count=c.redemption_count,
            applies_to=c.applies_to,
            plan_ids=[str(p) for p in c.plan_ids] if c.plan_ids else None,
            first_payment_only=c.first_payment_only,
            minimum_amount=str(c.minimum_amount) if c.minimum_amount else None,
            valid_from=c.valid_from.isoformat(),
            valid_until=c.valid_until.isoformat() if c.valid_until else None,
            is_active=c.is_active,
            created_at=c.created_at.isoformat(),
            updated_at=c.updated_at.isoformat(),
        )
        for c in coupons
    ]


@router.get("/coupons/{coupon_id}", response_model=CouponResponse)
def get_coupon(
    coupon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponResponse:
    """Get a coupon by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupons",
        )

    coupon = coupon_service.get_coupon(coupon_id)
    if not coupon:
        raise AppError(
            status=404,
            code="coupon_not_found",
            title="Coupon not found",
            detail="Coupon not found",
        )

    return CouponResponse(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        description=coupon.description,
        discount_type=coupon.discount_type,
        discount_value=str(coupon.discount_value),
        currency=coupon.currency,
        duration=coupon.duration,
        duration_months=coupon.duration_months,
        max_redemptions=coupon.max_redemptions,
        redemption_count=coupon.redemption_count,
        applies_to=coupon.applies_to,
        plan_ids=[str(p) for p in coupon.plan_ids] if coupon.plan_ids else None,
        first_payment_only=coupon.first_payment_only,
        minimum_amount=str(coupon.minimum_amount) if coupon.minimum_amount else None,
        valid_from=coupon.valid_from.isoformat(),
        valid_until=coupon.valid_until.isoformat() if coupon.valid_until else None,
        is_active=coupon.is_active,
        created_at=coupon.created_at.isoformat(),
        updated_at=coupon.updated_at.isoformat(),
    )


@router.get("/coupons/code/{code}", response_model=CouponResponse)
def get_coupon_by_code(
    code: str,
    request: Request,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponResponse:
    """Get a coupon by code."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupons",
        )

    coupon = coupon_service.get_coupon_by_code(code)
    if not coupon:
        raise AppError(
            status=404,
            code="coupon_not_found",
            title="Coupon not found",
            detail="Coupon not found",
        )

    return CouponResponse(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        description=coupon.description,
        discount_type=coupon.discount_type,
        discount_value=str(coupon.discount_value),
        currency=coupon.currency,
        duration=coupon.duration,
        duration_months=coupon.duration_months,
        max_redemptions=coupon.max_redemptions,
        redemption_count=coupon.redemption_count,
        applies_to=coupon.applies_to,
        plan_ids=[str(p) for p in coupon.plan_ids] if coupon.plan_ids else None,
        first_payment_only=coupon.first_payment_only,
        minimum_amount=str(coupon.minimum_amount) if coupon.minimum_amount else None,
        valid_from=coupon.valid_from.isoformat(),
        valid_until=coupon.valid_until.isoformat() if coupon.valid_until else None,
        is_active=coupon.is_active,
        created_at=coupon.created_at.isoformat(),
        updated_at=coupon.updated_at.isoformat(),
    )


@router.patch("/coupons/{coupon_id}", response_model=CouponResponse)
def update_coupon(
    coupon_id: UUID,
    request: Request,
    coupon_data: CouponUpdateRequest,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponResponse:
    """Update a coupon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update coupons",
        )

    coupon = coupon_service.update_coupon(
        coupon_id=coupon_id,
        name=coupon_data.name,
        description=coupon_data.description,
        discount_value=coupon_data.discount_value,
        duration=coupon_data.duration,
        duration_months=coupon_data.duration_months,
        max_redemptions=coupon_data.max_redemptions,
        applies_to=coupon_data.applies_to,
        plan_ids=coupon_data.plan_ids,
        is_active=coupon_data.is_active,
        valid_until=coupon_data.valid_until,
    )

    return CouponResponse(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        description=coupon.description,
        discount_type=coupon.discount_type,
        discount_value=str(coupon.discount_value),
        currency=coupon.currency,
        duration=coupon.duration,
        duration_months=coupon.duration_months,
        max_redemptions=coupon.max_redemptions,
        redemption_count=coupon.redemption_count,
        applies_to=coupon.applies_to,
        plan_ids=[str(p) for p in coupon.plan_ids] if coupon.plan_ids else None,
        first_payment_only=coupon.first_payment_only,
        minimum_amount=str(coupon.minimum_amount) if coupon.minimum_amount else None,
        valid_from=coupon.valid_from.isoformat(),
        valid_until=coupon.valid_until.isoformat() if coupon.valid_until else None,
        is_active=coupon.is_active,
        created_at=coupon.created_at.isoformat(),
        updated_at=coupon.updated_at.isoformat(),
    )


@router.post("/coupons/{coupon_id}/deactivate", response_model=CouponResponse)
def deactivate_coupon(
    coupon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponResponse:
    """Deactivate a coupon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot deactivate coupons",
        )

    coupon = coupon_service.deactivate_coupon(coupon_id)

    return CouponResponse(
        id=coupon.id,
        code=coupon.code,
        name=coupon.name,
        description=coupon.description,
        discount_type=coupon.discount_type,
        discount_value=str(coupon.discount_value),
        currency=coupon.currency,
        duration=coupon.duration,
        duration_months=coupon.duration_months,
        max_redemptions=coupon.max_redemptions,
        redemption_count=coupon.redemption_count,
        applies_to=coupon.applies_to,
        plan_ids=[str(p) for p in coupon.plan_ids] if coupon.plan_ids else None,
        first_payment_only=coupon.first_payment_only,
        minimum_amount=str(coupon.minimum_amount) if coupon.minimum_amount else None,
        valid_from=coupon.valid_from.isoformat(),
        valid_until=coupon.valid_until.isoformat() if coupon.valid_until else None,
        is_active=coupon.is_active,
        created_at=coupon.created_at.isoformat(),
        updated_at=coupon.updated_at.isoformat(),
    )


@router.delete("/coupons/{coupon_id}", response_model=dict[str, bool])
def delete_coupon(
    coupon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete a coupon (only if no redemptions)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot delete coupons",
        )

    deleted = coupon_service.delete_coupon(coupon_id)
    return {"deleted": deleted}


# =========================================================================
# COUPON REDEMPTION
# =========================================================================


@router.post("/coupons/redeem", response_model=dict[str, Any], status_code=201)
def redeem_coupon(
    request: Request,
    coupon_code: str = Query(...),
    subscription_id: UUID = Query(...),
    billing_account_id: UUID = Query(...),
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, Any]:
    """Redeem a coupon for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.redeem",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot redeem coupons",
        )

    coupon = coupon_service.validate_coupon(
        code=coupon_code,
        billing_account_id=tenant.organization_id,
        plan_id=None,  # Would need to get from subscription
        amount=None,
    )

    redemption = coupon_service.redeem_coupon(
        coupon_id=coupon.id,
        subscription_id=subscription_id,
        billing_account_id=tenant.organization_id,
    )

    return {"redeemed": True, "redemption_id": str(redemption.id)}


@router.get("/coupons/{coupon_id}/redemptions", response_model=list[dict[str, Any]])
def list_coupon_redemptions(
    coupon_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[dict[str, Any]]:
    """List redemptions for a coupon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupon redemptions",
        )

    redemptions = coupon_service.get_redemptions(
        coupon_id=coupon_id,
        limit=limit,
        offset=offset,
    )

    return [
        {
            "id": str(r.id),
            "coupon_id": str(r.coupon_id),
            "subscription_id": str(r.subscription_id),
            "billing_account_id": str(r.billing_account_id),
            "discount_amount": str(r.discount_amount),
            "invoice_id": str(r.invoice_id) if r.invoice_id else None,
            "redeemed_at": r.redeemed_at.isoformat(),
        }
        for r in redemptions
    ]


@router.get("/coupons/{coupon_id}/stats", response_model=CouponStatsResponse)
def get_coupon_stats(
    coupon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    coupon_service: CouponService = Depends(get_coupon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CouponStatsResponse:
    """Get coupon statistics."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.coupon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read coupon stats",
        )

    stats = coupon_service.get_coupon_stats(coupon_id)
    return CouponStatsResponse(**stats)


# =========================================================================
# DISCOUNT ENDPOINTS
# =========================================================================


@router.post("/discounts", response_model=DiscountResponse, status_code=201)
def create_discount(
    request: Request,
    discount_data: DiscountCreateRequest,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> DiscountResponse:
    """Create a discount for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.discount.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create discounts",
        )

    discount = discount_service.create_discount(
        subscription_id=discount_data.subscription_id,
        discount_type=discount_data.discount_type,
        discount_value=discount_data.discount_value,
        currency=discount_data.currency,
        duration=discount_data.duration,
        duration_months=discount_data.duration_months,
        start_date=discount_data.start_date,
        end_date=discount_data.end_date,
    )

    return DiscountResponse(
        id=discount.id,
        subscription_id=discount.subscription_id,
        coupon_id=discount.coupon_id,
        discount_type=discount.discount_type,
        discount_value=str(discount.discount_value),
        currency=discount.currency,
        duration=discount.duration,
        duration_months=discount.duration_months,
        start_date=discount.start_date.isoformat(),
        end_date=discount.end_date.isoformat() if discount.end_date else None,
        is_active=discount.is_active,
        created_at=discount.created_at.isoformat(),
        updated_at=discount.updated_at.isoformat(),
    )


@router.get("/subscriptions/{subscription_id}/discounts", response_model=list[DiscountResponse])
def list_subscription_discounts(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[DiscountResponse]:
    """List all discounts for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.discount.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read discounts",
        )

    discounts = discount_service.get_subscription_discounts(subscription_id)
    return [
        DiscountResponse(
            id=d.id,
            subscription_id=d.subscription_id,
            coupon_id=d.coupon_id,
            discount_type=d.discount_type,
            discount_value=str(d.discount_value),
            currency=d.currency,
            duration=d.duration,
            duration_months=d.duration_months,
            start_date=d.start_date.isoformat(),
            end_date=d.end_date.isoformat() if d.end_date else None,
            is_active=d.is_active,
            created_at=d.created_at.isoformat(),
            updated_at=d.updated_at.isoformat(),
        )
        for d in discounts
    ]


@router.patch("/discounts/{discount_id}", response_model=DiscountResponse)
def update_discount(
    discount_id: UUID,
    request: Request,
    discount_data: DiscountUpdateRequest,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> DiscountResponse:
    """Update a discount."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.discount.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update discounts",
        )

    discount = discount_service.update_discount(
        discount_id=discount_id,
        discount_value=discount_data.discount_value,
        duration=discount_data.duration,
        duration_months=discount_data.duration_months,
        end_date=discount_data.end_date,
        is_active=discount_data.is_active,
    )

    return DiscountResponse(
        id=discount.id,
        subscription_id=discount.subscription_id,
        coupon_id=discount.coupon_id,
        discount_type=discount.discount_type,
        discount_value=str(discount.discount_value),
        currency=discount.currency,
        duration=discount.duration,
        duration_months=discount.duration_months,
        start_date=discount.start_date.isoformat(),
        end_date=discount.end_date.isoformat() if discount.end_date else None,
        is_active=discount.is_active,
        created_at=discount.created_at.isoformat(),
        updated_at=discount.updated_at.isoformat(),
    )


@router.post("/discounts/{discount_id}/cancel", response_model=DiscountResponse)
def cancel_discount(
    discount_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> DiscountResponse:
    """Cancel a discount."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.discount.cancel",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot cancel discounts",
        )

    discount = discount_service.cancel_discount(discount_id)

    return DiscountResponse(
        id=discount.id,
        subscription_id=discount.subscription_id,
        coupon_id=discount.coupon_id,
        discount_type=discount.discount_type,
        discount_value=str(discount.discount_value),
        currency=discount.currency,
        duration=discount.duration,
        duration_months=discount.duration_months,
        start_date=discount.start_date.isoformat(),
        end_date=discount.end_date.isoformat() if discount.end_date else None,
        is_active=discount.is_active,
        created_at=discount.created_at.isoformat(),
        updated_at=discount.updated_at.isoformat(),
    )


@router.get(
    "/subscriptions/{subscription_id}/discounts/active", response_model=list[DiscountResponse]
)
def get_active_discounts(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[DiscountResponse]:
    """Get active discounts for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.discount.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read discounts",
        )

    discounts = discount_service.get_active_discounts_for_subscription(subscription_id)
    return [
        DiscountResponse(
            id=d.id,
            subscription_id=d.subscription_id,
            coupon_id=d.coupon_id,
            discount_type=d.discount_type,
            discount_value=str(d.discount_value),
            currency=d.currency,
            duration=d.duration,
            duration_months=d.duration_months,
            start_date=d.start_date.isoformat(),
            end_date=d.end_date.isoformat() if d.end_date else None,
            is_active=d.is_active,
            created_at=d.created_at.isoformat(),
            updated_at=d.updated_at.isoformat(),
        )
        for d in discounts
    ]


def get_coupon_service(
    db: Session = Depends(get_session),
) -> CouponService:
    return CouponService(db)


def get_discount_service(
    db: Session = Depends(get_session),
) -> DiscountService:
    return DiscountService(db)
