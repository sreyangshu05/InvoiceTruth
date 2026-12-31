"""BusinessPulse Dashboard API Routes.

P15-006 — Executive Dashboard Architecture.

REST API for dashboard configurations, widgets, and real-time data.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.businesspulse.service.dashboards import DashboardService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-dashboards"])


# =============================================================================
# SCHEMAS
# =============================================================================


class DashboardCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    layout_type: str = Field(default="grid", pattern="^(grid|flex|canvas)$")
    layout_config: dict[str, Any] | None = None
    global_filters: dict[str, Any] | None = None
    default_currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    is_default: bool = False
    is_shared: bool = False
    shared_with: list[dict[str, Any]] | None = None


class DashboardUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    layout_type: str | None = Field(default=None, pattern="^(grid|flex|canvas)$")
    layout_config: dict[str, Any] | None = None
    global_filters: dict[str, Any] | None = None
    default_currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")
    is_default: bool | None = None
    is_shared: bool | None = None
    shared_with: list[dict[str, Any]] | None = None
    is_active: bool | None = None


class DashboardResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    name: str
    description: str | None
    layout_type: str
    layout_config: dict[str, Any] | None
    global_filters: dict[str, Any] | None
    default_currency: str | None
    is_default: bool
    is_shared: bool
    shared_with: list[dict[str, Any]] | None
    tags: list[str] | None
    is_active: bool
    is_deleted: bool
    created_by_user_id: UUID
    updated_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DashboardListResponse(BaseModel):
    dashboards: list[DashboardResponse]
    total: int


class WidgetCreateRequest(BaseModel):
    widget_type: str = Field(
        ...,
        pattern="^(metric|line_chart|bar_chart|stacked_chart|area_chart|pie_chart|waterfall_chart|table|kpi|aging|trend|gauge|heatmap)$",
    )
    metric_definition_id: UUID | None = None
    visualization_config: dict[str, Any] | None = None
    visualization_scale: str = Field(default="linear", pattern="^(linear|log|percentage)$")
    filters: dict[str, Any] | None = None
    group_by_dimensions: list[str] | None = None
    title: str | None = None
    subtitle: str | None = None
    position_x: int = Field(default=0, ge=0)
    position_y: int = Field(default=0, ge=0)
    width: int = Field(default=4, ge=1)
    height: int = Field(default=3, ge=1)
    min_width: int | None = None
    min_height: int | None = None
    is_enabled: bool = True
    refresh_interval_seconds: int | None = Field(default=None, ge=10)
    drill_down_dashboard_id: UUID | None = None
    drill_down_filters: dict[str, Any] | None = None


class WidgetUpdateRequest(BaseModel):
    widget_type: str | None = Field(
        default=None,
        pattern="^(metric|line_chart|bar_chart|stacked_chart|area_chart|pie_chart|waterfall_chart|table|kpi|aging|trend|gauge|heatmap)$",
    )
    metric_definition_id: UUID | None = None
    visualization_config: dict[str, Any] | None = None
    visualization_scale: str | None = Field(default=None, pattern="^(linear|log|percentage)$")
    filters: dict[str, Any] | None = None
    group_by_dimensions: list[str] | None = None
    title: str | None = None
    subtitle: str | None = None
    position_x: int | None = Field(default=None, ge=0)
    position_y: int | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)
    min_width: int | None = None
    min_height: int | None = None
    is_enabled: bool | None = None
    refresh_interval_seconds: int | None = Field(default=None, ge=10)
    drill_down_dashboard_id: UUID | None = None
    drill_down_filters: dict[str, Any] | None = None


class WidgetResponse(BaseModel):
    id: UUID
    dashboard_configuration_id: UUID
    widget_type: str
    metric_definition_id: UUID | None
    visualization_config: dict[str, Any] | None
    visualization_scale: str
    filters: dict[str, Any] | None
    group_by_dimensions: list[str] | None
    title: str | None
    subtitle: str | None
    position_x: int
    position_y: int
    width: int
    height: int
    min_width: int | None
    min_height: int | None
    is_enabled: bool
    refresh_interval_seconds: int | None
    drill_down_dashboard_id: UUID | None
    drill_down_filters: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WidgetDataResponse(BaseModel):
    enabled: bool
    widget_id: UUID
    widget_type: str
    metric_code: str | None
    metric_name: str | None
    title: str | None
    subtitle: str | None
    visualization: dict[str, Any]
    data: dict[str, Any]
    period: dict[str, str]
    currency: str
    drill_down: dict[str, Any] | None
    error: str | None = None


class DashboardDataResponse(BaseModel):
    dashboard_id: UUID
    dashboard_name: str
    layout: dict[str, Any]
    global_filters: dict[str, Any] | None
    default_currency: str | None
    widgets: list[dict[str, Any]]
    as_of: datetime


class WidgetReorderRequest(BaseModel):
    widget_orders: list[
        dict[str, Any]
    ]  # [{"id": uuid, "x": int, "y": int, "width": int, "height": int}]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_dashboard_service(
    db: Session = Depends(get_session),
) -> DashboardService:
    return DashboardService(db)


# =============================================================================
# DASHBOARD CONFIGURATION ROUTES
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/dashboards",
    response_model=DashboardResponse,
    status_code=201,
)
def create_dashboard(
    organization_id: UUID,
    request: Request,
    payload: DashboardCreateRequest,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    """Create a new dashboard configuration."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.dashboard.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create dashboards",
        )

    dashboard = dashboard_service.create_dashboard(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        name=payload.name,
        description=payload.description,
        layout_type=payload.layout_type,
        layout_config=payload.layout_config,
        global_filters=payload.global_filters,
        default_currency=payload.default_currency,
        is_default=payload.is_default,
        is_shared=payload.is_shared,
        shared_with=payload.shared_with,
    )
    return DashboardResponse.model_validate(dashboard)


@router.get(
    "/{organization_id}/businesspulse/dashboards",
    response_model=DashboardListResponse,
)
def list_dashboards(
    organization_id: UUID,
    request: Request,
    include_shared: bool = Query(True),
    include_templates: bool = Query(False),
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardListResponse:
    """List dashboards accessible to the user."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.dashboard.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list dashboards",
        )

    dashboards = dashboard_service.list_dashboards(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        include_shared=include_shared,
        include_templates=include_templates,
    )
    return DashboardListResponse(
        dashboards=[DashboardResponse.model_validate(d) for d in dashboards],
        total=len(dashboards),
    )


@router.get(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}",
    response_model=DashboardResponse,
)
def get_dashboard(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    """Get a dashboard configuration by ID."""
    tenant = _tenant_context(request, db, organization_id)
    dashboard = dashboard_service.get_dashboard(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
    )
    return DashboardResponse.model_validate(dashboard)


@router.patch(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}",
    response_model=DashboardResponse,
)
def update_dashboard(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    payload: DashboardUpdateRequest,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    """Update a dashboard configuration."""
    tenant = _tenant_context(request, db, organization_id)
    dashboard = dashboard_service.update_dashboard(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return DashboardResponse.model_validate(dashboard)


@router.delete(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}",
    status_code=204,
)
def delete_dashboard(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> None:
    """Soft delete a dashboard."""
    tenant = _tenant_context(request, db, organization_id)
    dashboard_service.delete_dashboard(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
    )


@router.post(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/clone",
    response_model=DashboardResponse,
    status_code=201,
)
def clone_dashboard(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    new_name: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardResponse:
    """Clone a dashboard with all widgets."""
    tenant = _tenant_context(request, db, organization_id)
    dashboard = dashboard_service.clone_dashboard(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
        new_name=new_name,
    )
    return DashboardResponse.model_validate(dashboard)


# =============================================================================
# WIDGET ROUTES
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/widgets",
    response_model=WidgetResponse,
    status_code=201,
)
def add_widget(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    payload: WidgetCreateRequest,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> WidgetResponse:
    """Add a widget to a dashboard."""
    tenant = _tenant_context(request, db, organization_id)
    widget = dashboard_service.add_widget(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
        **payload.model_dump(),
    )
    return WidgetResponse.model_validate(widget)


@router.patch(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/widgets/{widget_id}",
    response_model=WidgetResponse,
)
def update_widget(
    organization_id: UUID,
    dashboard_id: UUID,
    widget_id: UUID,
    request: Request,
    payload: WidgetUpdateRequest,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> WidgetResponse:
    """Update a widget."""
    tenant = _tenant_context(request, db, organization_id)
    widget = dashboard_service.update_widget(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        widget_id=widget_id,
        user_id=tenant.user_id,
        **payload.model_dump(exclude_unset=True),
    )
    return WidgetResponse.model_validate(widget)


@router.delete(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/widgets/{widget_id}",
    status_code=204,
)
def delete_widget(
    organization_id: UUID,
    dashboard_id: UUID,
    widget_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> None:
    """Delete a widget."""
    tenant = _tenant_context(request, db, organization_id)
    dashboard_service.delete_widget(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        widget_id=widget_id,
        user_id=tenant.user_id,
    )


@router.post(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/widgets/reorder",
    response_model=list[WidgetResponse],
)
def reorder_widgets(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    payload: WidgetReorderRequest,
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> list[WidgetResponse]:
    """Reorder/resize multiple widgets in one transaction."""
    tenant = _tenant_context(request, db, organization_id)
    widgets = dashboard_service.reorder_widgets(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
        widget_orders=payload.widget_orders,
    )
    return [WidgetResponse.model_validate(w) for w in widgets]


# =============================================================================
# REAL-TIME DATA ROUTES
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/data",
    response_model=DashboardDataResponse,
)
def get_dashboard_data(
    organization_id: UUID,
    dashboard_id: UUID,
    request: Request,
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
    currency: str | None = Query(None, pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> DashboardDataResponse:
    """Get real-time data for all widgets in a dashboard."""
    tenant = _tenant_context(request, db, organization_id)
    data = dashboard_service.get_dashboard_data(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )
    return DashboardDataResponse(**data)


@router.get(
    "/{organization_id}/businesspulse/dashboards/{dashboard_id}/widgets/{widget_id}/data",
    response_model=WidgetDataResponse,
)
def get_widget_data(
    organization_id: UUID,
    dashboard_id: UUID,
    widget_id: UUID,
    request: Request,
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
    currency: str | None = Query(None, pattern="^[A-Z]{3}$"),
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> WidgetDataResponse:
    """Get real-time data for a single widget."""
    tenant = _tenant_context(request, db, organization_id)
    data = dashboard_service.get_widget_data(
        organization_id=tenant.organization_id,
        dashboard_id=dashboard_id,
        widget_id=widget_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
    )
    return WidgetDataResponse(**data)


# =============================================================================
# P15-040 — MAIN DASHBOARD & NAVIGATION
# =============================================================================


@router.get(
    "/{organization_id}/businesspulse/dashboard",
    response_model=dict,
)
def get_main_dashboard(
    organization_id: UUID,
    request: Request,
    period_start: date | None = Query(None),
    period_end: date | None = Query(None),
    currency: str = Query("USD", pattern="^[A-Z]{3}$"),
    business_unit: str | None = Query(None),
    db: Session = Depends(get_session),
    dashboard_service: DashboardService = Depends(get_dashboard_service),
) -> dict[str, Any]:
    """Get the main BusinessPulse dashboard with aggregated data from all domains."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.dashboard.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access main dashboard",
        )

    return dashboard_service.get_main_dashboard(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        period_start=period_start,
        period_end=period_end,
        currency=currency,
        business_unit=business_unit,
    )
