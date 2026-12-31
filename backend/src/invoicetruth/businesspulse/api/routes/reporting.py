"""BusinessPulse Reporting Engine API Routes.

P15-036 — BusinessPulse Reporting Engine
P15-037 — Custom Report Builder & Saved Reports
P15-039 — Scheduled Reports, Export & Distribution

REST API for report definitions, execution, custom reports, scheduling, and exports.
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
from invoicetruth.businesspulse.service.reporting import ReportingEngine
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/organizations", tags=["businesspulse-reporting"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ReportDefinitionCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=64, pattern="^[a-z0-9_]+$")
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    report_type: str = Field(
        ...,
        pattern="^(financial|procurement|supplier|payment|reconciliation|delivery|discrepancy|custom)$",
    )
    data_sources: list[str] = Field(..., min_length=1)
    dimensions: list[str] = Field(default_factory=list)
    metrics: list[dict[str, Any]] = Field(default_factory=list)
    filters: list[dict[str, Any]] | None = None
    grouping: list[str] | None = None
    sorting: list[dict[str, Any]] | None = None
    show_totals: bool = True
    show_subtotals: bool = False
    subtotal_dimensions: list[str] | None = None
    page_size: int = Field(50, ge=1, le=1000)
    max_page_size: int = Field(1000, ge=1, le=5000)
    available_formats: list[str] | None = None
    required_capability: str | None = None
    is_template: bool = False


class ReportDefinitionUpdateRequest(BaseModel):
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


class ReportDefinitionResponse(BaseModel):
    id: UUID
    organization_id: UUID
    code: str
    name: str
    description: str | None
    report_type: str
    data_sources: list[str]
    dimensions: list[str]
    metrics: list[dict[str, Any]]
    filters: list[dict[str, Any]] | None
    grouping: list[str] | None
    sorting: list[dict[str, Any]] | None
    show_totals: bool
    show_subtotals: bool
    subtotal_dimensions: list[str] | None
    page_size: int
    max_page_size: int
    available_formats: list[str]
    required_capability: str | None
    is_template: bool
    is_deleted: bool
    created_by_user_id: UUID
    updated_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ReportDefinitionListResponse(BaseModel):
    reports: list[ReportDefinitionResponse]
    total: int


class ReportExecutionRequest(BaseModel):
    parameters: dict[str, Any] | None = None
    output_format: str = Field("json", pattern="^(json|csv|xlsx|pdf)$")


class ReportExecutionResponse(BaseModel):
    execution_id: UUID
    status: str
    row_count: int
    execution_duration_ms: int
    data: dict[str, Any] | None
    export: dict[str, Any] | None
    as_of: datetime


class ReportExecutionListResponse(BaseModel):
    executions: list[dict[str, Any]]
    total: int


class CustomReportRequest(BaseModel):
    data_sources: list[str] = Field(..., min_length=1)
    dimensions: list[str] = Field(default_factory=list)
    metrics: list[dict[str, Any]] = Field(default_factory=list)
    filters: dict[str, Any] | None = None
    grouping: list[str] | None = None
    sorting: list[dict[str, Any]] | None = None
    period_start: date | None = None
    period_end: date | None = None
    currency: str = Field("USD", pattern="^[A-Z]{3}$")
    output_format: str = Field("json", pattern="^(json|csv|xlsx|pdf)$")


class CustomReportResponse(BaseModel):
    headers: list[str]
    rows: list[list[Any]]
    totals: dict[str, Any] | None
    metadata: dict[str, Any] | None
    as_of: datetime


class SaveCustomReportRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    data_sources: list[str] = Field(..., min_length=1)
    dimensions: list[str] = Field(default_factory=list)
    metrics: list[dict[str, Any]] = Field(default_factory=list)
    filters: dict[str, Any] | None = None
    grouping: list[str] | None = None
    sorting: list[dict[str, Any]] | None = None


class ScheduleReportRequest(BaseModel):
    report_definition_id: UUID = Field()
    schedule_cron: str = Field(
        ...,
        pattern=(
            "^(\\*|([0-9]|1[0-9]|2[0-9]|3[0-9]|4[0-9]|5[0-"
            "9])|(\\*\\/[0-9]+)) (\\*|([0-9]|1[0-9]|2[0-3])) "
            "(\\*|([1-9]|1[0-2])) "
            "(\\*|([1-9]|[12][0-9]|3[01])) (\\*|[0-6])$"
        ),
    )
    timezone: str = Field("UTC", pattern="^(UTC|[A-Z]{3,4})$")
    output_format: str = Field("xlsx", pattern="^(pdf|csv|xlsx|json)$")
    recipients: list[dict[str, Any]] | None = None
    parameters: dict[str, Any] | None = None


class ScheduledReportResponse(BaseModel):
    id: UUID
    report_execution_id: UUID | None
    organization_id: UUID
    file_path: str
    file_size_bytes: int
    checksum_sha256: str
    format: str
    status: str
    expires_at: datetime | None
    download_count: int
    max_downloads: int | None
    allowed_user_ids: list[UUID] | None
    allowed_role_ids: list[UUID] | None
    requested_by_user_id: UUID
    created_at: datetime
    completed_at: datetime | None
    manifest: dict[str, Any] | None

    class Config:
        from_attributes = True


class ExportDownloadResponse(BaseModel):
    export_id: UUID
    file_path: str
    file_size_bytes: int
    checksum_sha256: str
    format: str
    expires_at: datetime | None


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_reporting_engine(
    db: Session = Depends(get_session),
) -> ReportingEngine:
    return ReportingEngine(db)


# =============================================================================
# REPORT DEFINITION ROUTES
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/reports",
    response_model=ReportDefinitionResponse,
    status_code=201,
)
def create_report_definition(
    organization_id: UUID,
    request: Request,
    payload: ReportDefinitionCreateRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionResponse:
    """Create a new report definition."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.report.manage",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create reports",
        )

    report = reporting_engine.create_report_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        **payload.model_dump(),
    )
    return ReportDefinitionResponse.model_validate(report)


@router.get(
    "/{organization_id}/businesspulse/reports",
    response_model=ReportDefinitionListResponse,
)
def list_report_definitions(
    organization_id: UUID,
    request: Request,
    report_type: str | None = Query(None),
    is_template: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionListResponse:
    """List report definitions."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="analytics.report.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list reports",
        )

    reports = reporting_engine.list_report_definitions(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        report_type=report_type,
        is_template=is_template,
        limit=limit,
        offset=offset,
    )
    return ReportDefinitionListResponse(
        reports=[ReportDefinitionResponse.model_validate(r) for r in reports],
        total=len(reports),
    )


@router.get(
    "/{organization_id}/businesspulse/reports/{report_id}",
    response_model=ReportDefinitionResponse,
)
def get_report_definition(
    organization_id: UUID,
    report_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionResponse:
    """Get a report definition by ID."""
    tenant = _tenant_context(request, db, organization_id)
    report = reporting_engine.get_report_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        report_id=report_id,
    )
    return ReportDefinitionResponse.model_validate(report)


@router.patch(
    "/{organization_id}/businesspulse/reports/{report_id}",
    response_model=ReportDefinitionResponse,
)
def update_report_definition(
    organization_id: UUID,
    report_id: UUID,
    request: Request,
    payload: ReportDefinitionUpdateRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionResponse:
    """Update a report definition."""
    tenant = _tenant_context(request, db, organization_id)
    report = reporting_engine.update_report_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        report_id=report_id,
        **payload.model_dump(exclude_unset=True),
    )
    return ReportDefinitionResponse.model_validate(report)


@router.delete(
    "/{organization_id}/businesspulse/reports/{report_id}",
    status_code=204,
)
def delete_report_definition(
    organization_id: UUID,
    report_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> None:
    """Soft delete a report definition."""
    tenant = _tenant_context(request, db, organization_id)
    reporting_engine.delete_report_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        report_id=report_id,
    )


@router.post(
    "/{organization_id}/businesspulse/reports/{report_id}/clone",
    response_model=ReportDefinitionResponse,
    status_code=201,
)
def clone_report_definition(
    organization_id: UUID,
    report_id: UUID,
    request: Request,
    new_name: str = Query(..., min_length=1, max_length=255),
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionResponse:
    """Clone a report definition."""
    tenant = _tenant_context(request, db, organization_id)
    report = reporting_engine.clone_report_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        source_report_id=report_id,
        new_name=new_name,
    )
    return ReportDefinitionResponse.model_validate(report)


# =============================================================================
# REPORT EXECUTION ROUTES
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/reports/{report_id}/execute",
    response_model=ReportExecutionResponse,
)
def execute_report(
    organization_id: UUID,
    report_id: UUID,
    request: Request,
    payload: ReportExecutionRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportExecutionResponse:
    """Execute a report definition."""
    tenant = _tenant_context(request, db, organization_id)
    result = reporting_engine.execute_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        report_definition_id=report_id,
        parameters=payload.parameters,
        output_format=payload.output_format,
    )
    return ReportExecutionResponse(**result)


@router.get(
    "/{organization_id}/businesspulse/reports/executions",
    response_model=ReportExecutionListResponse,
)
def list_report_executions(
    organization_id: UUID,
    request: Request,
    report_definition_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportExecutionListResponse:
    """List report executions."""
    _tenant_context(request, db, organization_id)
    # This would query ReportExecution table
    return ReportExecutionListResponse(executions=[], total=0)


# =============================================================================
# CUSTOM REPORT BUILDER ROUTES (P15-037)
# =============================================================================


@router.post(
    "/{organization_id}/businesspulse/reports/custom",
    response_model=CustomReportResponse,
)
def build_custom_report(
    organization_id: UUID,
    request: Request,
    payload: CustomReportRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> CustomReportResponse:
    """Build and execute an ad-hoc custom report."""
    tenant = _tenant_context(request, db, organization_id)
    data = reporting_engine.build_custom_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        **payload.model_dump(),
    )
    return CustomReportResponse(**data)


@router.post(
    "/{organization_id}/businesspulse/reports/custom/save",
    response_model=ReportDefinitionResponse,
    status_code=201,
)
def save_custom_report(
    organization_id: UUID,
    request: Request,
    payload: SaveCustomReportRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportDefinitionResponse:
    """Save a custom report as a reusable definition."""
    tenant = _tenant_context(request, db, organization_id)
    report = reporting_engine.save_custom_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        **payload.model_dump(),
    )
    return ReportDefinitionResponse.model_validate(report)


# =========================================================================
# SCHEDULED REPORTS & EXPORTS (P15-039)
# =========================================================================


@router.post(
    "/{organization_id}/businesspulse/reports/schedule",
    response_model=ScheduledReportResponse,
    status_code=201,
)
def schedule_report(
    organization_id: UUID,
    request: Request,
    payload: ScheduleReportRequest,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ScheduledReportResponse:
    """Schedule a report for recurring execution."""
    tenant = _tenant_context(request, db, organization_id)
    export = reporting_engine.schedule_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        **payload.model_dump(),
    )
    return ScheduledReportResponse.model_validate(export)


@router.get(
    "/{organization_id}/businesspulse/reports/scheduled",
    response_model=list[ScheduledReportResponse],
)
def list_scheduled_reports(
    organization_id: UUID,
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> list[ScheduledReportResponse]:
    """List scheduled reports."""
    tenant = _tenant_context(request, db, organization_id)
    exports = reporting_engine.list_scheduled_reports(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [ScheduledReportResponse.model_validate(e) for e in exports]


@router.get(
    "/{organization_id}/businesspulse/reports/exports/{export_id}",
    response_model=ExportDownloadResponse,
)
def download_export(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ExportDownloadResponse:
    """Download an exported report file."""
    tenant = _tenant_context(request, db, organization_id)
    export_info = reporting_engine.download_export(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return ExportDownloadResponse(**export_info)


# =========================================================================
# SCHEDULED REPORT MANAGEMENT (P15-039 ENHANCEMENTS)
# =========================================================================


@router.post(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}/cancel",
    response_model=ScheduledReportResponse,
)
def cancel_scheduled_report(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ScheduledReportResponse:
    """Cancel a scheduled report."""
    tenant = _tenant_context(request, db, organization_id)
    export = reporting_engine.cancel_scheduled_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return ScheduledReportResponse.model_validate(export)


@router.post(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}/pause",
    response_model=ScheduledReportResponse,
)
def pause_scheduled_report(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ScheduledReportResponse:
    """Pause a scheduled report."""
    tenant = _tenant_context(request, db, organization_id)
    export = reporting_engine.pause_scheduled_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return ScheduledReportResponse.model_validate(export)


@router.post(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}/resume",
    response_model=ScheduledReportResponse,
)
def resume_scheduled_report(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ScheduledReportResponse:
    """Resume a paused scheduled report."""
    tenant = _tenant_context(request, db, organization_id)
    export = reporting_engine.resume_scheduled_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return ScheduledReportResponse.model_validate(export)


@router.post(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}/trigger",
    response_model=ReportExecutionResponse,
)
def trigger_scheduled_report(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> ReportExecutionResponse:
    """Manually trigger a scheduled report execution."""
    tenant = _tenant_context(request, db, organization_id)
    execution = reporting_engine.trigger_scheduled_report(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return ReportExecutionResponse(**execution)


@router.get(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}",
    response_model=dict,
)
def get_scheduled_report_details(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> dict[str, Any]:
    """Get detailed information about a scheduled report."""
    tenant = _tenant_context(request, db, organization_id)
    details = reporting_engine.get_scheduled_report_details(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
    )
    return details


@router.get(
    "/{organization_id}/businesspulse/reports/scheduled/{export_id}/executions",
    response_model=list[dict[str, Any]],
)
def get_scheduled_report_execution_history(
    organization_id: UUID,
    export_id: UUID,
    request: Request,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    reporting_engine: ReportingEngine = Depends(
        lambda db=Depends(get_session): ReportingEngine(db)
    ),
) -> list[dict[str, Any]]:
    """Get execution history for a scheduled report."""
    tenant = _tenant_context(request, db, organization_id)
    history = reporting_engine.get_scheduled_report_execution_history(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        export_id=export_id,
        limit=limit,
        offset=offset,
    )
    return history
