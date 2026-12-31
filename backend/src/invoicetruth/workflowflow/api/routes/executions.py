"""WorkflowFlow Execution API routes."""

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
from invoicetruth.workflowflow.schemas.executions import (
    WorkflowExecutionCreate,
    WorkflowExecutionResponse,
    WorkflowExecutionStepResponse,
    WorkflowExecutionTimelineResponse,
)
from invoicetruth.workflowflow.service.executions import ExecutionService

router = APIRouter(tags=["workflowflow-executions"])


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


@router.post("", response_model=WorkflowExecutionResponse, status_code=status.HTTP_201_CREATED)
def start_execution(
    request: Request,
    data: WorkflowExecutionCreate,
    db: Session = Depends(get_session),
) -> WorkflowExecutionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.execute")
    _verify_csrf(request, db, context, get_settings())

    service = ExecutionService(db)
    execution = service.start_execution(
        organization_id=organization_id,
        version_id=data.version_id,
        user_id=UUID(context.user_id),
        context=data.context,
        idempotency_key=data.idempotency_key,
        correlation_id=data.correlation_id,
    )
    return WorkflowExecutionResponse.model_validate(execution)


@router.get("", response_model=list[WorkflowExecutionResponse])
def list_executions(
    request: Request,
    status_filter: str | None = None,
    version_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowExecutionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = ExecutionService(db)
    executions = service.list_executions(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        version_id=version_id,
        limit=limit,
        offset=offset,
    )
    return [WorkflowExecutionResponse.model_validate(e) for e in executions]


@router.get("/{execution_id}", response_model=WorkflowExecutionResponse)
def get_execution(
    request: Request,
    execution_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowExecutionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = ExecutionService(db)
    execution = service.get_execution(execution_id)
    if not execution:
        raise AppError(
            status=404,
            code="execution_not_found",
            title="Execution not found",
            detail="Workflow execution not found",
        )
    return WorkflowExecutionResponse.model_validate(execution)


@router.get("/{execution_id}/timeline", response_model=WorkflowExecutionTimelineResponse)
def get_execution_timeline(
    request: Request,
    execution_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowExecutionTimelineResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = ExecutionService(db)
    execution = service.get_execution(execution_id)
    if not execution:
        raise AppError(
            status=404,
            code="execution_not_found",
            title="Execution not found",
            detail="Workflow execution not found",
        )

    # Get steps
    from invoicetruth.workflowflow.repository.executions import WorkflowExecutionStepRepository

    step_repo = WorkflowExecutionStepRepository(db)
    steps = step_repo.list_by_execution(execution_id)

    # Calculate duration
    duration = None
    if execution.started_at and execution.completed_at:
        duration = int((execution.completed_at - execution.started_at).total_seconds())

    return WorkflowExecutionTimelineResponse(
        execution_id=execution_id,
        steps=[WorkflowExecutionStepResponse.model_validate(s) for s in steps],
        current_status=execution.status,
        current_nodes=execution.current_node_ids or [],
        started_at=execution.started_at,
        completed_at=execution.completed_at,
        total_duration_seconds=duration,
    )


@router.get("/{execution_id}/steps", response_model=list[WorkflowExecutionStepResponse])
def get_execution_steps(
    request: Request,
    execution_id: UUID,
    db: Session = Depends(get_session),
) -> list[WorkflowExecutionStepResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    from invoicetruth.workflowflow.repository.executions import WorkflowExecutionStepRepository

    step_repo = WorkflowExecutionStepRepository(db)
    steps = step_repo.list_by_execution(execution_id)
    return [WorkflowExecutionStepResponse.model_validate(s) for s in steps]


@router.post("/{execution_id}/pause", response_model=WorkflowExecutionResponse)
def pause_execution(
    request: Request,
    execution_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowExecutionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.execute")
    _verify_csrf(request, db, context, get_settings())

    service = ExecutionService(db)
    execution = service.pause_execution(execution_id, UUID(context.user_id))
    return WorkflowExecutionResponse.model_validate(execution)


@router.post("/{execution_id}/resume", response_model=WorkflowExecutionResponse)
def resume_execution(
    request: Request,
    execution_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowExecutionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.execute")
    _verify_csrf(request, db, context, get_settings())

    service = ExecutionService(db)
    execution = service.resume_execution(execution_id, UUID(context.user_id))
    return WorkflowExecutionResponse.model_validate(execution)


@router.post("/{execution_id}/cancel", response_model=WorkflowExecutionResponse)
def cancel_execution(
    request: Request,
    execution_id: UUID,
    reason: str | None = None,
    db: Session = Depends(get_session),
) -> WorkflowExecutionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.execute")
    _verify_csrf(request, db, context, get_settings())

    service = ExecutionService(db)
    execution = service.cancel_execution(execution_id, UUID(context.user_id), reason)
    return WorkflowExecutionResponse.model_validate(execution)
