"""AdminControl Tenant API Routes.

P17-006 to P17-009 — Tenant Management API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.tenant_service import TenantService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-tenants"])


# =============================================================================
# SCHEMAS
# =============================================================================


class TenantResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    status: str
    country: str | None
    timezone: str | None
    default_currency: str | None
    member_count: int
    created_at: datetime
    updated_at: datetime


class TenantDetailResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    status: str
    country: str | None
    timezone: str | None
    default_currency: str | None
    created_at: datetime
    updated_at: datetime
    member_count: int
    members: list[dict[str, Any]]
    admin_history: list[dict[str, Any]]


class TenantSuspendRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)
    restrict_instead: bool = False


class TenantReactivateRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class TenantCloseRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)
    archive: bool = True


class TenantMetadataUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    country: str | None = Field(default=None, pattern="^[A-Z]{2}$")
    timezone: str | None = Field(default=None, max_length=64)
    default_currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")


class TenantIsolationReport(BaseModel):
    overall_passed: bool
    checks: dict[str, Any]
    checked_at: datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_tenant_service(
    db: Session = Depends(get_session),
) -> TenantService:
    return TenantService(db)


# =============================================================================
# TENANT LISTING & DISCOVERY
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-tenants"])


@router.get(
    "/tenants",
    response_model=list[TenantResponse],
)
def list_tenants(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> list[TenantResponse]:
    """List all tenants (organizations) with platform-level visibility."""
    tenant = _tenant_context(request)
    tenants = tenant_service.list_tenants(
        actor_user_id=tenant.user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [TenantResponse(**t) for t in tenants]


@router.get(
    "/tenants/{organization_id}",
    response_model=TenantDetailResponse,
)
def get_tenant_details(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> TenantDetailResponse:
    """Get detailed tenant information."""
    tenant = _tenant_context(request)
    details = tenant_service.get_tenant_details(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
    )
    return TenantDetailResponse(**details)


# =============================================================================
# ORGANIZATION LIFECYCLE MANAGEMENT
# =========================================================================


@router.post(
    "/tenants/{organization_id}/suspend",
    response_model=dict[str, Any],
)
def suspend_tenant(
    organization_id: UUID,
    request: Request,
    suspend_data: TenantSuspendRequest,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> dict[str, Any]:
    """Suspend or restrict an organization."""
    tenant = _tenant_context(request)
    return tenant_service.suspend_organization(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        reason=suspend_data.reason,
        restrict_instead=suspend_data.restrict_instead,
    )


@router.post(
    "/tenants/{organization_id}/reactivate",
    response_model=dict[str, Any],
)
def reactivate_tenant(
    organization_id: UUID,
    request: Request,
    reactivate_data: TenantReactivateRequest,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> dict[str, Any]:
    """Reactivate a suspended/restricted organization."""
    tenant = _tenant_context(request)
    return tenant_service.reactivate_organization(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        reason=reactivate_data.reason,
    )


@router.post(
    "/tenants/{organization_id}/close",
    response_model=dict[str, Any],
)
def close_tenant(
    organization_id: UUID,
    request: Request,
    close_data: TenantCloseRequest,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> dict[str, Any]:
    """Close an organization (soft delete with optional archive)."""
    tenant = _tenant_context(request)
    return tenant_service.close_organization(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        reason=close_data.reason,
        archive=close_data.archive,
    )


@router.patch(
    "/tenants/{organization_id}",
    response_model=dict[str, Any],
)
def update_tenant_metadata(
    organization_id: UUID,
    request: Request,
    update_data: TenantMetadataUpdateRequest,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> dict[str, Any]:
    """Update organization metadata."""
    tenant = _tenant_context(request)
    return tenant_service.update_organization_metadata(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        name=update_data.name,
        country=update_data.country,
        timezone=update_data.timezone,
        default_currency=update_data.default_currency,
    )


# =============================================================================
# TENANT ISOLATION MONITORING
# =========================================================================


@router.get(
    "/tenants/isolation/verify",
    response_model=TenantIsolationReport,
)
def verify_tenant_isolation(
    request: Request,
    db: Session = Depends(get_session),
    tenant_service: TenantService = Depends(get_tenant_service),
) -> TenantIsolationReport:
    """Run tenant isolation verification checks."""
    tenant = _tenant_context(request)
    return tenant_service.verify_tenant_isolation(
        actor_user_id=tenant.user_id,
    )
