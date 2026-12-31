"""AdminControl Support API Routes.

P17-015 to P17-018 — Support Access & Diagnostic API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.support_service import SupportService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-support"])


# =============================================================================
# SCHEMAS
# =============================================================================


class SupportAccessRequestResponse(BaseModel):
    id: UUID
    organization_id: UUID
    requested_by_user_id: UUID
    reason: str
    requested_permissions: list[str]
    requested_resources: list[str] | None
    customer_consent_required: bool
    customer_consent_given_at: datetime | None
    status: str
    approved_by_user_id: UUID | None
    approved_at: datetime | None
    approval_notes: str | None
    requested_at: datetime
    expires_at: datetime
    approved_expires_at: datetime | None
    revoked_at: datetime | None


class SupportAccessRequestCreateRequest(BaseModel):
    organization_id: UUID
    reason: str = Field(min_length=1, max_length=512)
    requested_permissions: list[str] = Field(min_length=1, max_length=20)
    requested_resources: list[str] | None = None
    expires_at: datetime | None = None


class SupportAccessRequestUpdateRequest(BaseModel):
    approved_expires_at: datetime | None = None
    notes: str | None = None


class SupportAccessSessionResponse(BaseModel):
    id: UUID
    request_id: UUID
    organization_id: UUID
    operator_user_id: UUID
    started_at: datetime
    expires_at: datetime
    granted_permissions: list[str]
    granted_resources: list[str] | None
    status: str
    last_activity_at: datetime | None
    ended_at: datetime | None
    ended_reason: str | None


class WebhookEventResponse(BaseModel):
    event_id: str
    event_type: str
    idempotency_key: str
    payload: dict[str, Any]


class DiagnosticSnapshotResponse(BaseModel):
    organization_id: UUID
    timestamp: datetime
    account_status: str
    active_sessions: int
    pending_jobs: int
    failed_jobs_last_24h: int
    integration_status: dict[str, Any]
    storage_usage_mb: int
    api_health: str
    last_sync: datetime | None


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_support_service(
    db: Session = Depends(get_session),
) -> SupportService:
    return SupportService(db)


# =============================================================================
# SUPPORT ACCESS REQUESTS
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-support"])


@router.post(
    "/connections/{connection_id}/support/requests",
    response_model=dict[str, Any],
    status_code=201,
)
def create_support_request(
    connection_id: UUID,
    request: Request,
    request_data: dict[str, Any],
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Create a support access request."""
    tenant = _tenant_context(request)
    return support_service.create_access_request(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        reason=request_data["reason"],
        requested_permissions=request_data["requested_permissions"],
        requested_resources=request_data.get("requested_resources"),
        expires_at=request_data.get("expires_at"),
    )


@router.get(
    "/connections/{connection_id}/support/requests",
    response_model=list[dict[str, Any]],
)
def list_support_requests(
    connection_id: UUID,
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> list[dict[str, Any]]:
    """List support access requests for a connection."""
    tenant = _tenant_context(request)
    requests = support_service.list_requests(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return requests


@router.get(
    "/connections/{connection_id}/support/requests/{request_id}",
    response_model=dict[str, Any],
)
def get_support_request(
    connection_id: UUID,
    request_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Get support access request details."""
    tenant = _tenant_context(request)
    return support_service.get_request(
        actor_user_id=tenant.user_id,
        request_id=request_id,
    )


@router.post(
    "/connections/{connection_id}/support/requests/{request_id}/approve",
    response_model=dict[str, Any],
)
def approve_support_request(
    connection_id: UUID,
    request_id: UUID,
    request: Request,
    approve_data: dict[str, Any] | None = None,
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Approve a support access request."""
    tenant = _tenant_context(request)
    return support_service.approve_request(
        actor_user_id=tenant.user_id,
        request_id=request_id,
        approved_expires_at=approve_data.get("approved_expires_at") if approve_data else None,
        notes=approve_data.get("notes") if approve_data else None,
    )


@router.post(
    "/connections/{connection_id}/support/requests/{request_id}/deny",
    response_model=dict[str, Any],
)
def deny_support_request(
    connection_id: UUID,
    request_id: UUID,
    request: Request,
    deny_data: dict[str, Any],
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Deny a support access request."""
    tenant = _tenant_context(request)
    return support_service.deny_request(
        actor_user_id=tenant.user_id,
        request_id=request_id,
        reason=deny_data["reason"],
    )


@router.post(
    "/connections/{connection_id}/support/requests/{request_id}/revoke",
    response_model=dict[str, Any],
)
def revoke_support_request(
    connection_id: UUID,
    request_id: UUID,
    request: Request,
    revoke_data: dict[str, Any],
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Revoke an approved support access request."""
    tenant = _tenant_context(request)
    return support_service.revoke_request(
        actor_user_id=tenant.user_id,
        request_id=request_id,
        reason=revoke_data["reason"],
    )


# =============================================================================
# SUPPORT ACCESS SESSIONS
# =========================================================================


@router.post(
    "/connections/{connection_id}/support/requests/{request_id}/session",
    response_model=dict[str, Any],
)
def create_support_session(
    connection_id: UUID,
    request_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Create a support access session from an approved request."""
    tenant = _tenant_context(request)
    return support_service.create_session(
        actor_user_id=tenant.user_id,
        request_id=request_id,
    )


@router.get(
    "/connections/{connection_id}/support/sessions",
    response_model=list[dict[str, Any]],
)
def list_support_sessions(
    connection_id: UUID,
    request: Request,
    subscription_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> list[dict[str, Any]]:
    """List support access sessions for a connection."""
    tenant = _tenant_context(request)
    sessions = support_service.list_sessions(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        subscription_id=subscription_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return sessions


@router.get(
    "/connections/{connection_id}/support/sessions/{session_id}",
    response_model=dict[str, Any],
)
def get_support_session(
    connection_id: UUID,
    session_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Get support session details."""
    tenant = _tenant_context(request)
    return support_service.get_session(
        actor_user_id=tenant.user_id,
        session_id=session_id,
    )


@router.post(
    "/connections/{connection_id}/support/sessions/{session_id}/end",
    response_model=dict[str, Any],
)
def end_support_session(
    connection_id: UUID,
    session_id: UUID,
    request: Request,
    end_data: dict[str, Any],
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """End a support access session."""
    tenant = _tenant_context(request)
    return support_service.end_session(
        actor_user_id=tenant.user_id,
        session_id=session_id,
        reason=end_data["reason"],
    )


@router.post(
    "/connections/{connection_id}/support/sessions/{session_id}/revoke",
    response_model=dict[str, Any],
)
def revoke_support_session(
    connection_id: UUID,
    session_id: UUID,
    request: Request,
    revoke_data: dict[str, Any],
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Revoke a support access session immediately."""
    tenant = _tenant_context(request)
    return support_service.revoke_session(
        actor_user_id=tenant.user_id,
        session_id=session_id,
        reason=revoke_data["reason"],
    )


# =============================================================================
# READ-ONLY DIAGNOSTIC WORKSPACE
# =========================================================================


@router.get(
    "/connections/{connection_id}/support/diagnostic",
    response_model=dict[str, Any],
)
def get_diagnostic_snapshot(
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    support_service: SupportService = Depends(get_support_service),
) -> dict[str, Any]:
    """Get read-only diagnostic snapshot of an organization."""
    tenant = _tenant_context(request)
    return support_service.get_diagnostic_snapshot(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
    )


def get_support_service(
    db: Session = Depends(get_session),
) -> SupportService:
    return SupportService(db)
