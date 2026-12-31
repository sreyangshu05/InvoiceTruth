"""AdminControl Security API Routes.

P17-023 to P17-026 — Security Monitoring, Incidents, Audit, Policy Enforcement.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.security_service import SecurityService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-security"])


# =============================================================================
# SCHEMAS
# =============================================================================


class SecurityDashboardResponse(BaseModel):
    active_incidents: int
    critical_incidents: int
    high_incidents: int
    recent_incidents: list[dict[str, Any]]
    policy_violations: list[dict[str, Any]]
    failed_logins_24h: int
    recent_admin_actions: list[dict[str, Any]]


class ThreatIndicatorsResponse(BaseModel):
    period_hours: int
    failed_logins: int
    denied_admin_actions: int
    cross_tenant_attempts: int
    privilege_escalation_attempts: int
    risk_score: float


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


class SecurityPolicyResponse(BaseModel):
    id: UUID
    name: str
    policy_type: str
    description: str | None
    rules: dict[str, Any]
    enforcement_mode: str
    applies_to_all_tenants: bool
    target_tenant_ids: list[str] | None
    excluded_tenant_ids: list[str] | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SecurityPolicyCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    policy_type: str = Field(
        pattern="^(mfa|session|password|api_access|tenant_isolation|data_retention|export_control|privileged_access|support_access|export_authorization)$"
    )
    description: str | None = None
    rules: dict[str, Any] = Field(default_factory=dict)
    enforcement_mode: str = Field(default="enforce", pattern="^(monitor|warn|enforce|block)$")
    applies_to_all_tenants: bool = True
    target_tenant_ids: list[str] | None = None
    excluded_tenant_ids: list[str] | None = None


class SecurityPolicyUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    rules: dict[str, Any] | None = None
    enforcement_mode: str | None = Field(default=None, pattern="^(monitor|warn|enforce|block)$")
    is_active: bool | None = None
    applies_to_all_tenants: bool | None = None
    target_tenant_ids: list[str] | None = None
    excluded_tenant_ids: list[str] | None = None


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_security_service(
    db: Session = Depends(get_session),
) -> SecurityService:
    return SecurityService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-security"])


@router.get(
    "/security/dashboard",
    response_model=SecurityDashboardResponse,
)
def get_security_dashboard(
    request: Request,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> SecurityDashboardResponse:
    """Get security monitoring dashboard data."""
    tenant = _tenant_context(request)
    return security_service.get_security_dashboard(
        actor_user_id=tenant.user_id,
    )


@router.get(
    "/security/threats",
    response_model=ThreatIndicatorsResponse,
)
def get_threat_indicators(
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> ThreatIndicatorsResponse:
    """Get threat indicators for the specified time period."""
    tenant = _tenant_context(request)
    return security_service.get_threat_indicators(
        actor_user_id=tenant.user_id,
        hours=hours,
    )


# =============================================================================
# INCIDENT MANAGEMENT
# =========================================================================


@router.post(
    "/incidents",
    response_model=dict[str, Any],
    status_code=201,
)
def create_incident(
    request: Request,
    incident_data: IncidentCreateRequest,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Create a security incident."""
    tenant = _tenant_context(request)
    return security_service.create_incident(
        actor_user_id=tenant.user_id,
        **incident_data.model_dump(),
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
    security_service: SecurityService = Depends(get_security_service),
) -> list[dict[str, Any]]:
    """List incidents with filters."""
    tenant = _tenant_context(request)
    return security_service.list_incidents(
        actor_user_id=tenant.user_id,
        status=status,
        severity=severity,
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Get incident details."""
    tenant = _tenant_context(request)
    return security_service.get_incident(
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
    update_data: IncidentUpdateRequest,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Update an incident."""
    tenant = _tenant_context(request)
    return security_service.update_incident(
        actor_user_id=tenant.user_id,
        incident_id=incident_id,
        **update_data.model_dump(exclude_unset=True),
    )


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=dict[str, Any],
)
def resolve_incident(
    incident_id: UUID,
    request: Request,
    resolve_data: IncidentResolveRequest,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Resolve an incident."""
    tenant = _tenant_context(request)
    return security_service.resolve_incident(
        actor_user_id=tenant.user_id,
        **resolve_data.model_dump(),
    )


@router.post(
    "/incidents/{incident_id}/close",
    response_model=dict[str, Any],
)
def close_incident(
    incident_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Close a resolved incident."""
    tenant = _tenant_context(request)
    return security_service.close_incident(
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Get incident statistics for the specified period."""
    tenant = _tenant_context(request)
    return security_service.get_incident_statistics(
        actor_user_id=tenant.user_id,
        days=days,
    )


# =============================================================================
# AUDIT EXPLORER
# =========================================================================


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
    security_service: SecurityService = Depends(get_security_service),
) -> list[dict[str, Any]]:
    """Query administrative audit events with filters."""
    tenant = _tenant_context(request)
    return security_service.query_audit_events(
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Get a specific audit event by ID."""
    tenant = _tenant_context(request)
    return security_service.get_audit_event(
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Get audit event statistics for the specified period."""
    tenant = _tenant_context(request)
    return security_service.get_audit_statistics(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        days=days,
    )


@router.get(
    "/audit/event-types",
    response_model=list[str],
)
def get_audit_event_types(
    request: Request,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> list[str]:
    """Get list of all event types in the audit log."""
    tenant = _tenant_context(request)
    return security_service.get_event_types(
        actor_user_id=tenant.user_id,
    )


@router.get(
    "/audit/actor-types",
    response_model=list[str],
)
def get_audit_actor_types(
    request: Request,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> list[str]:
    """Get list of all actor types in the audit log."""
    tenant = _tenant_context(request)
    return security_service.get_actor_types(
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Export audit events for compliance reporting."""
    tenant = _tenant_context(request)
    return security_service.export_audit_events(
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
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Get all events related to a correlation ID."""
    tenant = _tenant_context(request)
    return security_service.get_event_summary(
        actor_user_id=tenant.user_id,
        correlation_id=correlation_id,
    )


# =============================================================================
# SECURITY POLICY ENFORCEMENT
# =========================================================================


@router.get(
    "/security/policies",
    response_model=list[dict[str, Any]],
)
def list_security_policies(
    request: Request,
    policy_type: str | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> list[dict[str, Any]]:
    """List security policies."""
    tenant = _tenant_context(request)
    return security_service.list_policies(
        actor_user_id=tenant.user_id,
        policy_type=policy_type,
        is_active=is_active,
    )


@router.post(
    "/security/policies",
    response_model=dict[str, Any],
    status_code=201,
)
def create_security_policy(
    request: Request,
    policy_data: SecurityPolicyCreateRequest,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Create a security policy."""
    tenant = _tenant_context(request)
    return security_service.create_policy(
        actor_user_id=tenant.user_id,
        **policy_data.model_dump(),
    )


@router.patch(
    "/security/policies/{policy_id}",
    response_model=dict[str, Any],
)
def update_security_policy(
    policy_id: UUID,
    request: Request,
    policy_data: SecurityPolicyUpdateRequest,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Update a security policy."""
    tenant = _tenant_context(request)
    return security_service.update_policy(
        actor_user_id=tenant.user_id,
        policy_id=policy_id,
        **policy_data.model_dump(exclude_unset=True),
    )


@router.delete(
    "/security/policies/{policy_id}",
    status_code=204,
)
def delete_security_policy(
    policy_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> None:
    """Delete a security policy."""
    tenant = _tenant_context(request)
    security_service.delete_policy(
        actor_user_id=tenant.user_id,
        policy_id=policy_id,
    )


@router.post(
    "/security/policies/evaluate",
    response_model=dict[str, Any],
)
def evaluate_policies(
    request: Request,
    eval_data: dict[str, Any],
    db: Session = Depends(get_session),
    security_service: SecurityService = Depends(get_security_service),
) -> dict[str, Any]:
    """Evaluate all applicable security policies for a context."""
    tenant = _tenant_context(request)
    return security_service.evaluate_policies(
        actor_user_id=tenant.user_id,
        **eval_data,
    )


def get_security_service(
    db: Session = Depends(get_session),
) -> SecurityService:
    return SecurityService(db)
