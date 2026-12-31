"""Billing Addons API Routes.

P19-010 — Feature Flag & Controlled Rollout Engine.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.addon_service import AddonService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-addons"])


# =============================================================================
# SCHEMAS
# =============================================================================


class AddonResponse(BaseModel):
    id: UUID
    key: str
    name: str
    description: str | None
    compatible_plans: list[str]
    price_id: UUID
    is_active: bool
    metadata: dict[str, Any] | None
    created_at: str
    updated_at: str


class AddonCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=100, pattern="^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    compatible_plans: list[str] | None = None
    price_id: UUID
    is_active: bool = True
    metadata: dict[str, Any] | None = None


class AddonUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    compatible_plans: list[str] | None = None
    is_active: bool | None = None
    metadata: dict[str, Any] | None = None


class SubscriptionAddonResponse(BaseModel):
    id: UUID
    subscription_id: UUID
    addon_id: UUID
    price_id: UUID
    price_version: int
    quantity: int
    status: str
    current_period_start: str
    current_period_end: str
    cancelled_at: str | None
    created_at: str
    updated_at: str


class SubscriptionAddonCreateRequest(BaseModel):
    addon_id: UUID
    quantity: int = Field(default=1, ge=1)


class SubscriptionAddonUpdateRequest(BaseModel):
    quantity: int = Field(ge=1)


class AddonUsageStatsResponse(BaseModel):
    addon_id: str
    active_subscriptions: int
    total_subscriptions: int
    cancelled_subscriptions: int
    churn_rate: float


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_addon_service(
    db: Session = Depends(get_session),
) -> AddonService:
    return AddonService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# ADDON ENDPOINTS
# =========================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-addons"])


@router.post("/addons", response_model=dict, status_code=201)
def create_addon(
    request: Request,
    addon_data: AddonCreateRequest,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Create a new addon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create addons",
        )

    addon = addon_service.create_addon(
        key=addon_data.key,
        name=addon_data.name,
        description=addon_data.description,
        compatible_plans=addon_data.compatible_plans,
        price_id=addon_data.price_id,
        is_active=addon_data.is_active,
        metadata=addon_data.metadata,
    )

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "description": addon.description,
        "compatible_plans": addon.compatible_plans,
        "price_id": str(addon.price_id),
        "is_active": addon.is_active,
        "metadata": addon.metadata,
        "created_at": addon.created_at.isoformat(),
        "updated_at": addon.updated_at.isoformat(),
    }


@router.get("/addons", response_model=list[dict])
def list_addons(
    request: Request,
    is_active: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[dict]:
    """List addons."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read addons",
        )

    addons = addon_service.list_addons(
        is_active=is_active,
        limit=limit,
        offset=offset,
    )

    return [
        {
            "id": str(a.id),
            "key": a.key,
            "name": a.name,
            "description": a.description,
            "compatible_plans": a.compatible_plans,
            "price_id": str(a.price_id),
            "is_active": a.is_active,
            "metadata": a.metadata,
            "created_at": a.created_at.isoformat(),
            "updated_at": a.updated_at.isoformat(),
        }
        for a in addons
    ]


@router.get("/addons/{addon_id}", response_model=dict)
def get_addon(
    addon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Get an addon by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read addon",
        )

    addon = addon_service.get_addon(addon_id)
    if not addon:
        raise AppError(
            status=404,
            code="addon_not_found",
            title="Addon not found",
            detail="Addon not found",
        )

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "description": addon.description,
        "compatible_plans": addon.compatible_plans,
        "price_id": str(addon.price_id),
        "is_active": addon.is_active,
        "metadata": addon.metadata,
        "created_at": addon.created_at.isoformat(),
        "updated_at": addon.updated_at.isoformat(),
    }


@router.get("/addons/key/{key}", response_model=dict)
def get_addon_by_key(
    key: str,
    request: Request,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Get an addon by key."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read addon",
        )

    addon = addon_service.get_addon_by_key(key)
    if not addon:
        raise AppError(
            status=404,
            code="addon_not_found",
            title="Addon not found",
            detail="Addon not found",
        )

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "description": addon.description,
        "compatible_plans": addon.compatible_plans,
        "price_id": str(addon.price_id),
        "is_active": addon.is_active,
        "metadata": addon.metadata,
        "created_at": addon.created_at.isoformat(),
        "updated_at": addon.updated_at.isoformat(),
    }


@router.patch("/addons/{addon_id}", response_model=dict)
def update_addon(
    addon_id: UUID,
    request: Request,
    addon_data: AddonUpdateRequest,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Update an addon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update addons",
        )

    addon = addon_service.update_addon(
        addon_id=addon_id,
        name=addon_data.name,
        description=addon_data.description,
        compatible_plans=addon_data.compatible_plans,
        is_active=addon_data.is_active,
        metadata=addon_data.metadata,
    )

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "description": addon.description,
        "compatible_plans": addon.compatible_plans,
        "price_id": str(addon.price_id),
        "is_active": addon.is_active,
        "metadata": addon.metadata,
        "created_at": addon.created_at.isoformat(),
        "updated_at": addon.updated_at.isoformat(),
    }


@router.post("/addons/{addon_id}/deactivate", response_model=dict)
def deactivate_addon(
    addon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Deactivate an addon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot deactivate addons",
        )

    addon = addon_service.deactivate_addon(addon_id)

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "is_active": addon.is_active,
        "updated_at": addon.updated_at.isoformat(),
    }


@router.post("/addons/{addon_id}/activate", response_model=dict)
def activate_addon(
    addon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Activate an addon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot activate addons",
        )

    addon = addon_service.activate_addon(addon_id)

    return {
        "id": str(addon.id),
        "key": addon.key,
        "name": addon.name,
        "is_active": addon.is_active,
        "updated_at": addon.updated_at.isoformat(),
    }


@router.delete("/addons/{addon_id}", response_model=dict[str, bool])
def delete_addon(
    addon_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete an addon (only if no active subscriptions)."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot delete addons",
        )

    deleted = addon_service.delete_addon(addon_id)
    return {"deleted": deleted}


# =========================================================================
# SUBSCRIPTION ADDON ENDPOINTS
# =========================================================================


@router.post("/subscriptions/{subscription_id}/addons", response_model=dict, status_code=201)
def attach_addon(
    subscription_id: UUID,
    request: Request,
    addon_data: dict,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Attach an addon to a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.addon.attach",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot attach addon to subscription",
        )

    addon_id = UUID(addon_data["addon_id"])
    quantity = addon_data.get("quantity", 1)

    sub_addon = addon_service.attach_addon(
        subscription_id=subscription_id,
        addon_id=addon_id,
        quantity=quantity,
    )

    return {
        "id": str(sub_addon.id),
        "subscription_id": str(sub_addon.subscription_id),
        "addon_id": str(sub_addon.addon_id),
        "price_id": str(sub_addon.price_id),
        "price_version": sub_addon.price_version,
        "quantity": sub_addon.quantity,
        "status": sub_addon.status,
        "current_period_start": sub_addon.current_period_start.isoformat(),
        "current_period_end": sub_addon.current_period_end.isoformat(),
        "created_at": sub_addon.created_at.isoformat(),
        "updated_at": sub_addon.updated_at.isoformat(),
    }


@router.delete("/subscriptions/{subscription_id}/addons/{addon_id}", response_model=dict)
def detach_addon(
    subscription_id: UUID,
    addon_id: UUID,
    request: Request,
    immediate: bool = Query(False),
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Detach an addon from a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.addon.detach",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot detach addon from subscription",
        )

    sub_addon = addon_service.detach_addon(
        subscription_id=subscription_id,
        addon_id=addon_id,
        immediate=immediate,
    )

    return {
        "id": str(sub_addon.id),
        "subscription_id": str(sub_addon.subscription_id),
        "addon_id": str(sub_addon.addon_id),
        "status": sub_addon.status,
        "cancelled_at": sub_addon.cancelled_at.isoformat() if sub_addon.cancelled_at else None,
        "current_period_end": sub_addon.current_period_end.isoformat(),
    }


@router.patch("/subscriptions/{subscription_id}/addons/{addon_id}", response_model=dict)
def update_subscription_addon(
    subscription_id: UUID,
    addon_id: UUID,
    request: Request,
    addon_data: SubscriptionAddonUpdateRequest,
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Update subscription addon quantity."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.addon.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update subscription addon",
        )

    sub_addon = addon_service.update_addon_quantity(
        subscription_id=subscription_id,
        addon_id=addon_id,
        quantity=addon_data.quantity,
    )

    return {
        "id": str(sub_addon.id),
        "subscription_id": str(sub_addon.subscription_id),
        "addon_id": str(sub_addon.addon_id),
        "quantity": sub_addon.quantity,
        "status": sub_addon.status,
        "current_period_start": sub_addon.current_period_start.isoformat(),
        "current_period_end": sub_addon.current_period_end.isoformat(),
        "updated_at": sub_addon.updated_at.isoformat(),
    }


@router.get("/subscriptions/{subscription_id}/addons", response_model=list[dict])
def list_subscription_addons(
    subscription_id: UUID,
    request: Request,
    status: str | None = Query(None, pattern="^(active|cancelled|pending)$"),
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[dict]:
    """List addons for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.subscription.addon.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list subscription addons",
        )

    addons = addon_service.get_subscription_addons(
        subscription_id=subscription_id,
        status=status,
    )

    return [
        {
            "id": str(a.id),
            "subscription_id": str(a.subscription_id),
            "addon_id": str(a.addon_id),
            "price_id": str(a.price_id),
            "price_version": a.price_version,
            "quantity": a.quantity,
            "status": a.status,
            "current_period_start": a.current_period_start.isoformat(),
            "current_period_end": a.current_period_end.isoformat(),
            "cancelled_at": a.cancelled_at.isoformat() if a.cancelled_at else None,
            "created_at": a.created_at.isoformat(),
            "updated_at": a.updated_at.isoformat(),
        }
        for a in addons
    ]


@router.get("/addons/{addon_id}/usage", response_model=dict)
def get_addon_usage_stats(
    addon_id: UUID,
    request: Request,
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    db: Session = Depends(get_session),
    addon_service: AddonService = Depends(get_addon_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict:
    """Get usage statistics for an addon."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.addon.analytics",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot view addon usage stats",
        )

    if start_date is None:
        start_date = datetime.now(UTC) - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now(UTC)

    stats = addon_service.get_addon_usage(addon_id, start_date, end_date)
    return stats


def get_addon_service(
    db: Session = Depends(get_session),
) -> AddonService:
    return AddonService(db)
