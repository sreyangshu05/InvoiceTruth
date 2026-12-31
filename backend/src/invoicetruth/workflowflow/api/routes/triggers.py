"""WorkflowFlow Trigger API routes."""

from __future__ import annotations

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
from invoicetruth.workflowflow.schemas.triggers import (
    WorkflowTriggerCreate,
    WorkflowTriggerResponse,
    WorkflowTriggerUpdate,
)
from invoicetruth.workflowflow.service.definitions import TriggerService

router = APIRouter(tags=["workflowflow-triggers"])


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


@router.post("", response_model=WorkflowTriggerResponse, status_code=status.HTTP_201_CREATED)
def create_trigger(
    request: Request,
    definition_id: UUID,
    data: WorkflowTriggerCreate,
    db: Session = Depends(get_session),
) -> WorkflowTriggerResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TriggerService(db)
    trigger = service.create_trigger(
        organization_id=organization_id,
        definition_id=definition_id,
        user_id=UUID(context.user_id),
        event_source=data.event_source,
        event_type=data.event_type,
        filter_config=data.filter_config,
        initial_context_template=data.initial_context_template,
        idempotency_key_template=data.idempotency_key_template,
    )
    return WorkflowTriggerResponse.model_validate(trigger)


@router.get("/{trigger_id}", response_model=WorkflowTriggerResponse)
def get_trigger(
    request: Request,
    trigger_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowTriggerResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TriggerService(db)
    trigger = service.get_trigger(trigger_id)
    if not trigger:
        raise AppError(
            status=404,
            code="trigger_not_found",
            title="Trigger not found",
            detail="Workflow trigger not found",
        )
    return WorkflowTriggerResponse.model_validate(trigger)


@router.get("/definitions/{definition_id}", response_model=list[WorkflowTriggerResponse])
def list_triggers(
    request: Request,
    definition_id: UUID,
    is_active: bool | None = None,
    db: Session = Depends(get_session),
) -> list[WorkflowTriggerResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TriggerService(db)
    triggers = service.list_triggers(definition_id, is_active)
    return [WorkflowTriggerResponse.model_validate(t) for t in triggers]


@router.get("/events/{event_source}/{event_type}", response_model=list[WorkflowTriggerResponse])
def list_triggers_by_event(
    request: Request,
    event_source: str,
    event_type: str,
    is_active: bool = True,
    db: Session = Depends(get_session),
) -> list[WorkflowTriggerResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TriggerService(db)
    triggers = service.list_by_event(event_source, event_type, is_active)
    return [WorkflowTriggerResponse.model_validate(t) for t in triggers]


@router.patch("/{trigger_id}", response_model=WorkflowTriggerResponse)
def update_trigger(
    request: Request,
    trigger_id: UUID,
    data: WorkflowTriggerUpdate,
    db: Session = Depends(get_session),
) -> WorkflowTriggerResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = TriggerService(db)
    trigger = service.update_trigger(
        trigger_id=trigger_id,
        filter_config=data.filter_config,
        initial_context_template=data.initial_context_template,
        idempotency_key_template=data.idempotency_key_template,
        is_active=data.is_active,
    )
    return WorkflowTriggerResponse.model_validate(trigger)
