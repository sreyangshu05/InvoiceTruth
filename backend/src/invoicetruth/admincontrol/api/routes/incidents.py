"""AdminControl Incidents API Routes.

P17-024 — Security Incident Management & Response API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.incident_service import IncidentService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-incidents"])


# =============================================================================
# SCHEMAS
# =============================================================================


class IncidentResponse(BaseModel):
    id: UUID
    incident_number: str
    title: str
    description: str
    severity: str
    category: str
    status: str
    affected_tenant_ids: list[str]
    affected_resources: list[dict[str, Any]] | None
    detected_at: datetime
    acknowledged_at: datetime | None
    contained_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    owner_user_id: UUID | None
    assigned_to_user_id: UUID | None
    evidence_summary: str | None
    resolution_summary: str | None
    root_cause: str | None
    remediation_steps: list[str] | None
    lessons_learned: str | None
    created_at: datetime
    updated_at: datetime


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=2048)
    severity: str = Field(pattern="^(info|low|medium|high|critical)$")
    category: str = Field(
        pattern="^(authentication|authorization|data_exposure|infrastructure|provider|data_integrity|compliance)$"
    )
    affected_tenant_ids: list[str] | None = None
    affected_resources: list[dict[str, Any]] | None = None
    owner_user_id: UUID | None = None
    assigned_to_user_id: UUID | None = None


class IncidentUpdateRequest(BaseModel):
    status: str | None = Field(
        default=None, pattern="^(open|investigating|contained|recovered|resolved|closed)$"
    )
    severity: str | None = Field(default=None, pattern="^(info|low|medium|high|critical)$")
    assigned_to_user_id: UUID | None = None
    resolution_summary: str | None = None
    root_cause: str | None = None
    remediation_steps: list[str] | None = None
    lessons_learned: str | None = None


class IncidentResolveRequest(BaseModel):
    resolution_summary: str = Field(min_length=1, max_length=2048)
    root_cause: str | None = None
    remediation_steps: list[str] | None = None
    lessons_learned: str | None = None


class IncidentStatisticsResponse(BaseModel):
    period_days: int
    total_incidents: int
    by_severity: dict[str, int]
    by_category: dict[str, int]
    by_status: dict[str, int]
    avg_resolution_hours: float | None


# =============================================================================
# DEPENDENCY
# =========================================================================


def get_incident_service(
    db: Session = Depends(get_session),
) -> IncidentService:
    return IncidentService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-incidents"])


@router.post(
    "/incidents",
    response_model=dict[str, Any],
    status_code=201,
)
def create_incident(
    request: Request,
    incident_data: dict[str, Any],
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Create a security incident."""
    tenant = _tenant_context(request)
    return incident_service.create_incident(
        actor_user_id=tenant.user_id,
        **incident_data,
    )


@router.get(
    "/incidents",
    response_model=list[dict[str, Any]],
)
def list_incidents(
    request: Request,
    status: str | None = Query(
        None, pattern="^(open|investigating|contained|recovered|resolved|closed)$"
    ),
    severity: str | None = Query(None, pattern="^(info|low|medium|high|critical)$"),
    category: str | None = Query(None),
    assigned_to_me: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> list[dict[str, Any]]:
    """List incidents with filters."""
    tenant = _tenant_context(request)
    return incident_service.list_incidents(
        actor_user_id=tenant.user_id,
        status=status,
        severity=severity,
        category=category,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/incidents/{incident_id}",
    response_model=dict[str, Any],
)
def get_incident(
    incident_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Get incident details."""
    tenant = _tenant_context(request)
    return incident_service.get_incident(
        actor_user_id=tenant.user_id,
        incident_id=incident_id,
    )


@router.patch(
    "/incidents/{incident_id}",
    response_model=dict[str, Any],
)
def update_incident(
    incident_id: UUID,
    request: Request,
    update_data: dict[str, Any],
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Update an incident."""
    tenant = _tenant_context(request)
    return incident_service.update_incident(
        actor_user_id=tenant.user_id,
        incident_id=incident_id,
        **update_data,
    )


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=dict[str, Any],
)
def resolve_incident(
    incident_id: UUID,
    request: Request,
    resolve_data: dict[str, Any],
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Resolve an incident."""
    tenant = _tenant_context(request)
    return incident_service.resolve_incident(
        actor_user_id=tenant.user_id,
        incident_id=incident_id,
        **resolve_data,
    )


@router.post(
    "/incidents/{incident_id}/close",
    response_model=dict[str, Any],
)
def close_incident(
    incident_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Close a resolved incident."""
    tenant = _tenant_context(request)
    return incident_service.close_incident(
        actor_user_id=tenant.user_id,
        incident_id=incident_id,
    )


@router.get(
    "/incidents/statistics",
    response_model=dict[str, Any],
)
def get_incident_statistics(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    incident_service: IncidentService = Depends(get_incident_service),
) -> dict[str, Any]:
    """Get incident statistics for the specified period."""
    tenant = _tenant_context(request)
    return incident_service.get_incident_statistics(
        actor_user_id=tenant.user_id,
        days=days,
    )


def get_incident_service(
    db: Session = Depends(get_session),
) -> IncidentService:
    return IncidentService(db)
