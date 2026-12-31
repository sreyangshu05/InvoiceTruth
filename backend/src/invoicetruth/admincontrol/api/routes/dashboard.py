"""AdminControl Dashboard API Routes.

P17-037 to P17-041 — AdminControl Dashboard & Workspaces.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.admin_service import AdminService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-dashboard"])


# =============================================================================
# SCHEMAS
# =============================================================================


class DashboardResponse(BaseModel):
    total_organizations: int
    active_tenants: int
    suspended_tenants: int
    active_users: int
    admin_sessions: int
    platform_health: str
    security_alerts: int
    failed_background_jobs: int
    integration_failures: int
    storage_usage_gb: float
    backup_status: str
    active_incidents: int


class NavigationItem(BaseModel):
    id: str
    label: str
    path: str
    icon: str | None = None
    children: list[NavigationItem] | None = None


class NavigationResponse(BaseModel):
    sections: list[dict[str, Any]]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_admin_service(
    db: Session = Depends(get_session),
) -> AdminService:
    return AdminService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-dashboard"])


@router.get(
    "/dashboard",
    response_model=dict[str, Any],
)
def get_main_dashboard(
    request: Request,
    db: Session = Depends(get_session),
    admin_service: AdminService = Depends(get_admin_service),
) -> dict[str, Any]:
    """Get the main BusinessPulse dashboard with aggregated data from all domains."""
    tenant = _tenant_context(request)
    return admin_service.get_main_dashboard(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
    )


@router.get(
    "/navigation",
    response_model=NavigationResponse,
)
def get_navigation(
    request: Request,
    db: Session = Depends(get_session),
    admin_service: AdminService = Depends(get_admin_service),
) -> NavigationResponse:
    """Get navigation structure for AdminControl."""
    tenant = _tenant_context(request)
    return admin_service.get_navigation(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
    )


def get_admin_service(
    db: Session = Depends(get_session),
) -> AdminService:
    return AdminService(db)
