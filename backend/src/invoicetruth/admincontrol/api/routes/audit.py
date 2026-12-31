"""AdminControl Audit API Routes.

P17-025 — Administrative Audit Explorer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.audit_service import AuditService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-audit"])


# =============================================================================
# SCHEMAS
# =============================================================================


class AuditEventResponse(BaseModel):
    id: UUID
    organization_id: UUID | None
    event_type: str
    outcome: str
    actor_user_id: UUID | None
    actor_type: str
    resource_type: str | None
    resource_id: UUID | None
    details: dict[str, Any] | None
    correlation_id: str
    reason_code: str | None
    occurred_at: datetime


class AuditStatisticsResponse(BaseModel):
    period_days: int
    total_events: int
    by_event_type: dict[str, int]
    by_outcome: dict[str, int]
    daily_counts: dict[str, int]


class ExportRequest(BaseModel):
    organization_id: UUID | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    format: str = Field(default="json", pattern="^(json|csv)$")


class ExportResponse(BaseModel):
    export_id: UUID
    format: str
    filters: dict[str, Any]
    status: str
    message: str
    created_at: datetime


class CorrelationEventsResponse(BaseModel):
    correlation_id: str
    total_events: int
    events: list[dict[str, Any]]


# =============================================================================
# DEPENDENCY
# =============================================================================


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-audit"])


@router.get(
    "/audit/events",
    response_model=list[dict[str, Any]],
)
def query_audit_events(
    request: Request,
    organization_id: UUID | None = Query(None),
    event_type: str | None = Query(None),
    outcome: str | None = Query(None),
    actor_user_id: UUID | None = Query(None),
    actor_type: str | None = Query(None),
    resource_type: str | None = Query(None),
    resource_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    correlation_id: str | None = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> list[dict[str, Any]]:
    """Query administrative audit events with filters."""
    tenant = _tenant_context(request)
    return audit_service.query_events(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        event_type=event_type,
        outcome=outcome,
        actor_user_id_filter=actor_user_id,
        actor_type=actor_type,
        resource_type=resource_type,
        resource_id=resource_id,
        start_date=start_date,
        end_date=end_date,
        correlation_id=correlation_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/audit/events/{event_id}",
    response_model=dict[str, Any],
)
def get_audit_event(
    event_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> dict[str, Any]:
    """Get a specific audit event by ID."""
    tenant = _tenant_context(request)
    return audit_service.get_event(
        actor_user_id=tenant.user_id,
        event_id=event_id,
    )


@router.get(
    "/audit/statistics",
    response_model=dict[str, Any],
)
def get_audit_statistics(
    request: Request,
    organization_id: UUID | None = Query(None),
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> dict[str, Any]:
    """Get audit event statistics for the specified period."""
    tenant = _tenant_context(request)
    return audit_service.get_event_statistics(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        days=days,
    )


@router.get(
    "/audit/event-types",
    response_model=list[str],
)
def get_event_types(
    request: Request,
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> list[str]:
    """Get list of all event types in the audit log."""
    tenant = _tenant_context(request)
    return audit_service.get_event_types(
        actor_user_id=tenant.user_id,
    )


@router.get(
    "/audit/actor-types",
    response_model=list[str],
)
def get_actor_types(
    request: Request,
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> list[str]:
    """Get list of all actor types in the audit log."""
    tenant = _tenant_context(request)
    return audit_service.get_actor_types(
        actor_user_id=tenant.user_id,
    )


@router.post(
    "/audit/export",
    response_model=dict[str, Any],
)
def export_audit_events(
    request: Request,
    export_data: dict[str, Any],
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> dict[str, Any]:
    """Export audit events for compliance reporting."""
    tenant = _tenant_context(request)
    return audit_service.export_events(
        actor_user_id=tenant.user_id,
        **export_data,
    )


@router.get(
    "/audit/correlation/{correlation_id}",
    response_model=dict[str, Any],
)
def get_correlation_events(
    correlation_id: str,
    request: Request,
    db: Session = Depends(get_session),
    audit_service: AuditService = Depends(lambda db=Depends(get_session): AuditService(db)),
) -> dict[str, Any]:
    """Get all events related to a correlation ID."""
    tenant = _tenant_context(request)
    return audit_service.get_event_summary(
        actor_user_id=tenant.user_id,
        correlation_id=correlation_id,
    )


def get_audit_service(
    db: Session = Depends(get_session),
) -> AuditService:
    return AuditService(db)
