"""EvidenceVault Audit API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.schemas.audit import (
    AuditEventCreate,
    AuditEventResponse,
    IntegrityCheckpointCreate,
    IntegrityCheckpointResponse,
)
from invoicetruth.evidencevault.service.audit import AuditService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-audit"])


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, organization_id


def _verify_csrf(request: Request, db: Session, context, settings):
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


@router.post("/events", response_model=AuditEventResponse, status_code=201)
def create_audit_event(
    request: Request,
    data: AuditEventCreate,
    db: Session = Depends(get_session),
) -> AuditEventResponse:
    context, tenant, organization_id = _authorized_context(request, db, "audit.manage")
    _verify_csrf(request, db, context, get_settings())

    service = AuditService(db)
    event = service.record_event(
        organization_id=organization_id,
        actor_user_id=UUID(context.user_id) if context.user_id else None,
        actor_type=data.actor_type,
        action=data.action,
        resource_type=data.resource_type,
        resource_id=data.resource_id,
        outcome=data.outcome,
        correlation_id=data.correlation_id,
        source_module=data.source_module,
        previous_values=data.previous_values,
        new_values=data.new_values,
        reason_code=data.reason_code,
    )
    return AuditEventResponse.model_validate(event)


@router.get("/events", response_model=list[AuditEventResponse])
def list_audit_events(
    request: Request,
    resource_type: str | None = None,
    resource_id: UUID | None = None,
    action: str | None = None,
    actor_user_id: UUID | None = None,
    outcome: str | None = None,
    source_module: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    events = service.list_events(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        actor_user_id=actor_user_id,
        outcome=outcome,
        source_module=source_module,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return [AuditEventResponse.model_validate(e) for e in events]


@router.get("/events/{event_id}", response_model=AuditEventResponse)
def get_audit_event(
    request: Request,
    event_id: UUID,
    db: Session = Depends(get_session),
) -> AuditEventResponse:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    event = service.get_event(organization_id, event_id, UUID(context.user_id))
    return AuditEventResponse.model_validate(event)


@router.get("/chains/{chain_id}", response_model=list)
def get_audit_chain(
    request: Request,
    chain_id: UUID,
    db: Session = Depends(get_session),
) -> list:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    chain = service.get_chain(organization_id, chain_id, UUID(context.user_id))
    return chain


@router.post("/chains/{chain_id}/verify", response_model=dict)
def verify_audit_chain(
    request: Request,
    chain_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    return service.verify_chain(organization_id, chain_id, UUID(context.user_id))


@router.post("/checkpoints", response_model=IntegrityCheckpointResponse, status_code=201)
def create_checkpoint(
    request: Request,
    data: IntegrityCheckpointCreate,
    db: Session = Depends(get_session),
) -> IntegrityCheckpointResponse:
    context, tenant, organization_id = _authorized_context(request, db, "audit.manage")
    _verify_csrf(request, db, context, get_settings())

    service = AuditService(db)
    checkpoint = service.create_checkpoint(
        organization_id=organization_id,
        chain_id=data.chain_id,
        user_id=UUID(context.user_id),
        checkpoint_type=data.checkpoint_type,
        external_reference=data.external_reference,
    )
    return IntegrityCheckpointResponse.model_validate(checkpoint)


@router.post("/checkpoints/{checkpoint_id}/verify", response_model=dict)
def verify_checkpoint(
    request: Request,
    checkpoint_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    return service.verify_checkpoint(organization_id, checkpoint_id, UUID(context.user_id))


@router.get("/checkpoints", response_model=list[IntegrityCheckpointResponse])
def list_checkpoints(
    request: Request,
    chain_id: UUID | None = None,
    checkpoint_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[IntegrityCheckpointResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "audit.read")

    service = AuditService(db)
    checkpoints = service.list_checkpoints(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        chain_id=chain_id,
        checkpoint_type=checkpoint_type,
        limit=limit,
        offset=offset,
    )
    return [IntegrityCheckpointResponse.model_validate(c) for c in checkpoints]
