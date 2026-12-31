"""Billing Discounts API Routes.

P19-009 — Pricing Page & Public Plan Comparison Interface.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.discount_service import DiscountService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-discounts"])


# =============================================================================
# SCHEMAS
# =============================================================================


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
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    duration: str = Field(default="forever", pattern="^(once|repeating|forever)$")
    duration_months: int | None = Field(default=None, ge=1)
    start_date: date | None = None
    end_date: date | None = None


class DiscountUpdateRequest(BaseModel):
    discount_value: Decimal | None = Field(default=None, gt=0)
    duration: str | None = Field(default=None, pattern="^(once|repeating|forever)$")
    duration_months: int | None = None
    end_date: date | None = None
    is_active: bool | None = None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_discount_service(
    db: Session = Depends(get_session),
) -> DiscountService:
    return DiscountService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# DISCOUNT ENDPOINTS
# =========================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-discounts"])


@router.post("/discounts", response_model=dict, status_code=201)
def create_discount(
    request: Request,
    discount_data: DiscountCreateRequest,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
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

    return {
        "id": str(discount.id),
        "subscription_id": str(discount.subscription_id),
        "coupon_id": str(discount.coupon_id) if discount.coupon_id else None,
        "discount_type": discount.discount_type,
        "discount_value": str(discount.discount_value),
        "currency": discount.currency,
        "duration": discount.duration,
        "duration_months": discount.duration_months,
        "start_date": discount.start_date.isoformat(),
        "end_date": discount.end_date.isoformat() if discount.end_date else None,
        "is_active": discount.is_active,
        "created_at": discount.created_at.isoformat(),
        "updated_at": discount.updated_at.isoformat(),
    }


@router.get("/subscriptions/{subscription_id}/discounts", response_model=list[dict])
def list_subscription_discounts(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[dict]:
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
        {
            "id": str(d.id),
            "subscription_id": str(d.subscription_id),
            "coupon_id": str(d.coupon_id) if d.coupon_id else None,
            "discount_type": d.discount_type,
            "discount_value": str(d.discount_value),
            "currency": d.currency,
            "duration": d.duration,
            "duration_months": d.duration_months,
            "start_date": d.start_date.isoformat(),
            "end_date": d.end_date.isoformat() if d.end_date else None,
            "is_active": d.is_active,
            "created_at": d.created_at.isoformat(),
            "updated_at": d.updated_at.isoformat(),
        }
        for d in discounts
    ]


@router.patch("/discounts/{discount_id}", response_model=dict)
def update_discount(
    discount_id: UUID,
    request: Request,
    discount_data: DiscountUpdateRequest,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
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

    return {
        "id": str(discount.id),
        "subscription_id": str(discount.subscription_id),
        "coupon_id": str(discount.coupon_id) if discount.coupon_id else None,
        "discount_type": discount.discount_type,
        "discount_value": str(discount.discount_value),
        "currency": discount.currency,
        "duration": discount.duration,
        "duration_months": discount.duration_months,
        "start_date": discount.start_date.isoformat(),
        "end_date": discount.end_date.isoformat() if discount.end_date else None,
        "is_active": discount.is_active,
        "created_at": discount.created_at.isoformat(),
        "updated_at": discount.updated_at.isoformat(),
    }


@router.post("/discounts/{discount_id}/cancel", response_model=dict)
def cancel_discount(
    discount_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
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

    return {
        "id": str(discount.id),
        "subscription_id": str(discount.subscription_id),
        "coupon_id": str(discount.coupon_id) if discount.coupon_id else None,
        "discount_type": discount.discount_type,
        "discount_value": str(discount.discount_value),
        "currency": discount.currency,
        "duration": discount.duration,
        "duration_months": discount.duration_months,
        "start_date": discount.start_date.isoformat(),
        "end_date": discount.end_date.isoformat() if discount.end_date else None,
        "is_active": discount.is_active,
        "created_at": discount.created_at.isoformat(),
        "updated_at": discount.updated_at.isoformat(),
    }


@router.get("/subscriptions/{subscription_id}/discounts/active", response_model=list[dict])
def get_active_discounts(
    subscription_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    discount_service: DiscountService = Depends(get_discount_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[dict]:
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
        {
            "id": str(d.id),
            "subscription_id": str(d.subscription_id),
            "coupon_id": str(d.coupon_id) if d.coupon_id else None,
            "discount_type": d.discount_type,
            "discount_value": str(d.discount_value),
            "currency": d.currency,
            "duration": d.duration,
            "duration_months": d.duration_months,
            "start_date": d.start_date.isoformat(),
            "end_date": d.end_date.isoformat() if d.end_date else None,
            "is_active": d.is_active,
            "created_at": d.created_at.isoformat(),
            "updated_at": d.updated_at.isoformat(),
        }
        for d in discounts
    ]


def get_discount_service(
    db: Session = Depends(get_session),
) -> DiscountService:
    return DiscountService(db)
