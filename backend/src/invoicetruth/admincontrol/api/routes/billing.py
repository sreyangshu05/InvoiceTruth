"""AdminControl Billing Admin API Routes.

P17-033 to P17-036 — Subscription, Usage, Billing Controls & Analytics.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.billing_admin_service import BillingAdminService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-billing"])


# =============================================================================
# SCHEMAS
# =============================================================================


class OrganizationSubscriptionResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    subscription: dict[str, Any]
    usage: dict[str, Any]
    limits: dict[str, Any]


class SubscriptionUpdateRequest(BaseModel):
    plan: str | None = None
    billing_cycle: str | None = None
    trial_ends_at: datetime | None = None


class CancelSubscriptionRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)
    immediate: bool = False


class UsageResponse(BaseModel):
    organization_id: UUID
    period: dict[str, str]
    usage: dict[str, Any]
    limits: dict[str, Any]
    overages: dict[str, Any]


class UsageLimitsRequest(BaseModel):
    documents_per_month: int | None = Field(default=None, ge=0)
    api_calls_per_month: int | None = Field(default=None, ge=0)
    storage_gb: int | None = Field(default=None, ge=0)
    max_users: int | None = Field(default=None, ge=0)
    ocr_pages_per_month: int | None = Field(default=None, ge=0)


class PlatformAnalyticsResponse(BaseModel):
    period_days: int
    organizations: dict[str, int]
    users: dict[str, int]
    activity: dict[str, int]
    module_adoption: dict[str, dict[str, int]]


class ModuleAdoptionResponse(BaseModel):
    period_days: int
    modules: dict[str, dict[str, int]]


class OrganizationAdoptionResponse(BaseModel):
    organization_id: UUID
    organization_name: str
    modules: dict[str, dict[str, Any]]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_billing_service(
    db: Session = Depends(get_session),
) -> BillingAdminService:
    return BillingAdminService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-billing"])


# =============================================================================
# SUBSCRIPTION ADMINISTRATION
# =========================================================================


@router.get(
    "/connections/{connection_id}/billing/subscription",
    response_model=dict[str, Any],
)
def get_organization_subscription(
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get organization subscription status."""
    tenant = _tenant_context(request)
    return billing_service.get_organization_subscription(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
    )


@router.get(
    "/billing/subscriptions",
    response_model=list[dict[str, Any]],
)
def list_organization_subscriptions(
    request: Request,
    status: str | None = Query(None),
    plan: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> list[dict[str, Any]]:
    """List all organization subscriptions."""
    tenant = _tenant_context(request)
    return billing_service.list_organization_subscriptions(
        actor_user_id=tenant.user_id,
        status=status,
        plan=plan,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/connections/{connection_id}/billing/subscription",
    response_model=dict[str, Any],
)
def update_subscription(
    connection_id: UUID,
    request: Request,
    update_data: dict[str, Any],
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Update organization subscription (admin override)."""
    tenant = _tenant_context(request)
    return billing_service.update_subscription(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        **update_data,
    )


@router.post(
    "/connections/{connection_id}/billing/subscription/cancel",
    response_model=dict[str, Any],
)
def cancel_subscription(
    connection_id: UUID,
    request: Request,
    cancel_data: dict[str, Any],
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Cancel an organization's subscription."""
    tenant = _tenant_context(request)
    return billing_service.cancel_subscription(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        **cancel_data,
    )


# =============================================================================
# USAGE & RESOURCE LIMIT ADMINISTRATION
# =========================================================================


@router.get(
    "/connections/{connection_id}/billing/usage",
    response_model=dict[str, Any],
)
def get_organization_usage(
    connection_id: UUID,
    request: Request,
    period_start: datetime | None = Query(None),
    period_end: datetime | None = Query(None),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get organization usage for a period."""
    tenant = _tenant_context(request)
    return billing_service.get_organization_usage(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        period_start=period_start,
        period_end=period_end,
    )


@router.get(
    "/billing/usage/summary",
    response_model=dict[str, Any],
)
def get_platform_usage_summary(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get platform-wide usage summary."""
    tenant = _tenant_context(request)
    return billing_service.get_platform_usage_summary(
        actor_user_id=tenant.user_id,
        days=days,
    )


@router.post(
    "/connections/{connection_id}/billing/limits",
    response_model=dict[str, Any],
)
def set_usage_limits(
    connection_id: UUID,
    request: Request,
    limits_data: dict[str, Any],
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Set usage limits for an organization."""
    tenant = _tenant_context(request)
    return billing_service.set_usage_limits(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        limits=limits_data,
    )


@router.get(
    "/billing/usage/over-limit",
    response_model=list[dict[str, Any]],
)
def get_organizations_over_limit(
    request: Request,
    limit_type: str | None = Query(None),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> list[dict[str, Any]]:
    """Get organizations exceeding their usage limits."""
    tenant = _tenant_context(request)
    return billing_service.get_organizations_over_limit(
        actor_user_id=tenant.user_id,
        limit_type=limit_type,
    )


# =============================================================================
# PLATFORM USAGE & OPERATIONAL ANALYTICS
# =========================================================================


@router.get(
    "/analytics/platform",
    response_model=dict[str, Any],
)
def get_platform_analytics(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get platform-wide operational analytics."""
    tenant = _tenant_context(request)
    return billing_service.get_platform_analytics(
        actor_user_id=tenant.user_id,
        days=days,
    )


@router.get(
    "/analytics/module-adoption",
    response_model=dict[str, Any],
)
def get_module_adoption(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get module adoption metrics."""
    tenant = _tenant_context(request)
    return billing_service.get_module_adoption(
        actor_user_id=tenant.user_id,
        days=days,
    )


@router.get(
    "/connections/{connection_id}/analytics/adoption",
    response_model=dict[str, Any],
)
def get_organization_adoption(
    connection_id: UUID,
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    billing_service: BillingAdminService = Depends(get_billing_service),
) -> dict[str, Any]:
    """Get module adoption for a specific organization."""
    tenant = _tenant_context(request)
    return billing_service.get_organization_adoption(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        days=days,
    )


def get_billing_service(
    db: Session = Depends(get_session),
) -> BillingAdminService:
    return BillingAdminService(db)
