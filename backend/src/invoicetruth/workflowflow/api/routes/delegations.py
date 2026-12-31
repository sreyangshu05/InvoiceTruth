"""WorkflowFlow Delegation & Escalation API routes."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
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
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.workflowflow.schemas.delegations import (
    WorkflowDelegationCreate,
    WorkflowDelegationResponse,
    WorkflowDelegationUpdate,
)
from invoicetruth.workflowflow.service.delegations import DelegationService, EscalationService

router = APIRouter(tags=["workflowflow-delegations"])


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


# Delegation routes


@router.post("", response_model=WorkflowDelegationResponse, status_code=status.HTTP_201_CREATED)
def create_delegation(
    request: Request,
    data: WorkflowDelegationCreate,
    db: Session = Depends(get_session),
) -> WorkflowDelegationResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.delegate")
    _verify_csrf(request, db, context, get_settings())

    service = DelegationService(db)
    delegation = service.create_delegation(
        organization_id=organization_id,
        delegator_user_id=data.delegator_user_id,
        delegate_user_id=data.delegate_user_id,
        scope=data.scope,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        created_by_user_id=UUID(context.user_id),
    )
    return WorkflowDelegationResponse.model_validate(delegation)


@router.get("", response_model=list[WorkflowDelegationResponse])
def list_delegations(
    request: Request,
    delegator_user_id: UUID | None = None,
    delegate_user_id: UUID | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_session),
) -> list[WorkflowDelegationResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = DelegationService(db)

    if delegator_user_id:
        delegations = service.list_delegations_by_delegator(
            organization_id, delegator_user_id, status_filter
        )
    elif delegate_user_id:
        delegations = service.list_delegations_by_delegate(
            organization_id, delegate_user_id, status_filter or "active"
        )
    else:
        # List all delegations for organization (admin view)
        # For now, use delegator list for current user
        delegations = service.list_delegations_by_delegator(
            organization_id, UUID(context.user_id), status_filter
        )

    return [WorkflowDelegationResponse.model_validate(d) for d in delegations]


@router.get("/{delegation_id}", response_model=WorkflowDelegationResponse)
def get_delegation(
    request: Request,
    delegation_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowDelegationResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    service = DelegationService(db)
    delegation = service.get_delegation(delegation_id)
    if not delegation:
        raise AppError(
            status=404,
            code="delegation_not_found",
            title="Delegation not found",
            detail="Delegation not found",
        )
    return WorkflowDelegationResponse.model_validate(delegation)


@router.patch("/{delegation_id}", response_model=WorkflowDelegationResponse)
def update_delegation(
    request: Request,
    delegation_id: UUID,
    data: WorkflowDelegationUpdate,
    db: Session = Depends(get_session),
) -> WorkflowDelegationResponse:
    context, tenant, organization_id = _authorized_context(request, db, "approval.delegate")
    _verify_csrf(request, db, context, get_settings())

    service = DelegationService(db)
    delegation = service.update_delegation(
        delegation_id=delegation_id,
        user_id=UUID(context.user_id),
        scope=data.scope,
        ends_at=data.ends_at,
    )
    return WorkflowDelegationResponse.model_validate(delegation)


@router.delete("/{delegation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_delegation(
    request: Request,
    delegation_id: UUID,
    reason: str | None = None,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "approval.delegate")
    _verify_csrf(request, db, context, get_settings())

    service = DelegationService(db)
    service.revoke_delegation(delegation_id, UUID(context.user_id), reason)


# Escalation routes


@router.get("/escalations", response_model=list[dict[str, Any]])
def list_escalations(
    request: Request,
    resolved: bool | None = None,
    limit: int = 100,
    db: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = EscalationService(db)
    escalations = service.list_escalations(organization_id, UUID(context.user_id), resolved, limit)

    return [
        {
            "id": str(e.id),
            "organization_id": str(e.organization_id),
            "execution_id": str(e.execution_id) if e.execution_id else None,
            "task_id": str(e.task_id) if e.task_id else None,
            "approval_request_id": str(e.approval_request_id) if e.approval_request_id else None,
            "trigger_type": e.trigger_type,
            "escalated_to_user_id": str(e.escalated_to_user_id) if e.escalated_to_user_id else None,
            "escalated_to_role": e.escalated_to_role,
            "action_taken": e.action_taken,
            "details": e.details,
            "resolved": e.resolved,
            "resolved_at": e.resolved_at.isoformat() if e.resolved_at else None,
            "resolved_by_user_id": str(e.resolved_by_user_id) if e.resolved_by_user_id else None,
            "resolution_notes": e.resolution_notes,
            "created_at": e.created_at.isoformat(),
        }
        for e in escalations
    ]


@router.post("/escalations/{escalation_id}/resolve", response_model=dict[str, Any])
def resolve_escalation(
    request: Request,
    escalation_id: UUID,
    notes: str | None = None,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.manage")
    _verify_csrf(request, db, context, get_settings())

    service = EscalationService(db)
    escalation = service.resolve_escalation(escalation_id, UUID(context.user_id), notes)

    return {
        "id": str(escalation.id),
        "resolved": escalation.resolved,
        "resolved_at": escalation.resolved_at.isoformat() if escalation.resolved_at else None,
        "resolved_by_user_id": str(escalation.resolved_by_user_id)
        if escalation.resolved_by_user_id
        else None,
    }


# Deadline & Reminder routes (admin operations)


@router.post("/deadlines/check", response_model=list[dict[str, Any]])
def check_deadlines(
    request: Request,
    db: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = EscalationService(db)
    deadlines = service.check_deadlines(organization_id)

    return [
        {
            "id": str(d.id),
            "deadline_type": d.deadline_type,
            "deadline_at": d.deadline_at.isoformat(),
            "is_breached": d.is_breached,
            "breached_at": d.breached_at.isoformat() if d.breached_at else None,
            "execution_id": str(d.execution_id) if d.execution_id else None,
            "task_id": str(d.task_id) if d.task_id else None,
            "approval_request_id": str(d.approval_request_id) if d.approval_request_id else None,
        }
        for d in deadlines
    ]


@router.post("/reminders/process", response_model=dict[str, int])
def process_reminders(
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, int]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = EscalationService(db)
    sent_count = service.process_due_reminders(organization_id)

    return {"sent_count": sent_count}
