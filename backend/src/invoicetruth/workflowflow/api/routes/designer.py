"""WorkflowFlow Designer API routes."""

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
from invoicetruth.workflowflow.schemas.designer import (
    WorkflowConditionCreate,
    WorkflowConditionResponse,
    WorkflowConditionUpdate,
    WorkflowGraphResponse,
    WorkflowNodeCreate,
    WorkflowNodeResponse,
    WorkflowNodeUpdate,
    WorkflowTransitionCreate,
    WorkflowTransitionResponse,
    WorkflowTransitionUpdate,
    WorkflowValidationResponse,
)
from invoicetruth.workflowflow.service.definitions import DesignerService

router = APIRouter(tags=["workflowflow-designer"])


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


@router.get("/versions/{version_id}/graph", response_model=WorkflowGraphResponse)
def get_workflow_graph(
    request: Request,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowGraphResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = DesignerService(db)
    graph = service.get_workflow_graph(version_id)
    return WorkflowGraphResponse(**graph)


@router.post(
    "/versions/{version_id}/nodes",
    response_model=WorkflowNodeResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_node(
    request: Request,
    version_id: UUID,
    data: WorkflowNodeCreate,
    db: Session = Depends(get_session),
) -> WorkflowNodeResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    node = service.add_node(
        version_id=version_id,
        node_key=data.node_key,
        node_type=data.node_type,
        name=data.name,
        description=data.description,
        config=data.config,
        position_x=data.position_x,
        position_y=data.position_y,
        ui_color=data.ui_color,
        ui_icon=data.ui_icon,
    )
    return WorkflowNodeResponse.model_validate(node)


@router.patch("/versions/{version_id}/nodes/{node_id}", response_model=WorkflowNodeResponse)
def update_node(
    request: Request,
    version_id: UUID,
    node_id: UUID,
    data: WorkflowNodeUpdate,
    db: Session = Depends(get_session),
) -> WorkflowNodeResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    node = service.update_node(
        node_id=node_id,
        name=data.name,
        description=data.description,
        config=data.config,
        position_x=data.position_x,
        position_y=data.position_y,
        ui_color=data.ui_color,
        ui_icon=data.ui_icon,
        is_active=data.is_active,
    )
    return WorkflowNodeResponse.model_validate(node)


@router.delete("/versions/{version_id}/nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_node(
    request: Request,
    version_id: UUID,
    node_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    service.delete_node(node_id)


@router.post(
    "/versions/{version_id}/transitions",
    response_model=WorkflowTransitionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_transition(
    request: Request,
    version_id: UUID,
    data: WorkflowTransitionCreate,
    db: Session = Depends(get_session),
) -> WorkflowTransitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    transition = service.add_transition(
        version_id=version_id,
        from_node_id=data.from_node_id,
        to_node_id=data.to_node_id,
        condition_id=data.condition_id,
        priority=data.priority,
        label=data.label,
        is_default=data.is_default,
    )
    return WorkflowTransitionResponse.model_validate(transition)


@router.patch(
    "/versions/{version_id}/transitions/{transition_id}", response_model=WorkflowTransitionResponse
)
def update_transition(
    request: Request,
    version_id: UUID,
    transition_id: UUID,
    data: WorkflowTransitionUpdate,
    db: Session = Depends(get_session),
) -> WorkflowTransitionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    transition = service.update_transition(
        transition_id=transition_id,
        condition_id=data.condition_id,
        priority=data.priority,
        label=data.label,
        is_default=data.is_default,
    )
    return WorkflowTransitionResponse.model_validate(transition)


@router.delete(
    "/versions/{version_id}/transitions/{transition_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_transition(
    request: Request,
    version_id: UUID,
    transition_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    service.delete_transition(transition_id)


@router.post(
    "/versions/{version_id}/conditions",
    response_model=WorkflowConditionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_condition(
    request: Request,
    version_id: UUID,
    data: WorkflowConditionCreate,
    db: Session = Depends(get_session),
) -> WorkflowConditionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    condition = service.add_condition(
        version_id=version_id,
        condition_key=data.condition_key,
        expression=data.expression,
        description=data.description,
    )
    return WorkflowConditionResponse.model_validate(condition)


@router.patch(
    "/versions/{version_id}/conditions/{condition_id}", response_model=WorkflowConditionResponse
)
def update_condition(
    request: Request,
    version_id: UUID,
    condition_id: UUID,
    data: WorkflowConditionUpdate,
    db: Session = Depends(get_session),
) -> WorkflowConditionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    condition = service.update_condition(
        condition_id=condition_id,
        expression=data.expression,
        description=data.description,
    )
    return WorkflowConditionResponse.model_validate(condition)


@router.delete(
    "/versions/{version_id}/conditions/{condition_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_condition(
    request: Request,
    version_id: UUID,
    condition_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.configure")
    _verify_csrf(request, db, context, get_settings())

    service = DesignerService(db)
    service.delete_condition(condition_id)


@router.post("/versions/{version_id}/validate", response_model=WorkflowValidationResponse)
def validate_workflow(
    request: Request,
    version_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowValidationResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = DesignerService(db)
    result = service.validate_workflow(version_id)
    return WorkflowValidationResponse(**result)
