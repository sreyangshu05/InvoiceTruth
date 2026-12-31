"""WorkflowFlow Task API routes."""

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
from invoicetruth.workflowflow.schemas.tasks import (
    WorkflowAssignmentResponse,
    WorkflowTaskCommentCreate,
    WorkflowTaskCommentResponse,
    WorkflowTaskComplete,
    WorkflowTaskEvidenceCreate,
    WorkflowTaskEvidenceResponse,
    WorkflowTaskResponse,
    WorkflowTaskUpdate,
)
from invoicetruth.workflowflow.service.tasks import TaskService

router = APIRouter(tags=["workflowflow-tasks"])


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


@router.get("", response_model=list[WorkflowTaskResponse])
def list_tasks(
    request: Request,
    status_filter: str | None = None,
    assignee_user_id: UUID | None = None,
    execution_id: UUID | None = None,
    overdue_only: bool = False,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowTaskResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TaskService(db)
    tasks = service.list_tasks(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        assignee_user_id=assignee_user_id,
        execution_id=execution_id,
        overdue_only=overdue_only,
        limit=limit,
        offset=offset,
    )
    return [WorkflowTaskResponse.model_validate(t) for t in tasks]


@router.get("/my-tasks", response_model=list[WorkflowTaskResponse])
def get_my_tasks(
    request: Request,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowTaskResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TaskService(db)
    tasks = service.get_my_tasks(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [WorkflowTaskResponse.model_validate(t) for t in tasks]


@router.get("/{task_id}", response_model=WorkflowTaskResponse)
def get_task(
    request: Request,
    task_id: UUID,
    db: Session = Depends(get_session),
) -> WorkflowTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TaskService(db)
    task = service.get_task(task_id, UUID(context.user_id))
    return WorkflowTaskResponse.model_validate(task)


@router.patch("/{task_id}", response_model=WorkflowTaskResponse)
def update_task(
    request: Request,
    task_id: UUID,
    data: WorkflowTaskUpdate,
    db: Session = Depends(get_session),
) -> WorkflowTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.manage")
    _verify_csrf(request, db, context, get_settings())

    service = TaskService(db)
    task = service.update_task(
        task_id=task_id,
        user_id=UUID(context.user_id),
        title=data.title,
        description=data.description,
        priority=data.priority,
        assignee_type=data.assignee_type,
        assignee_user_id=data.assignee_user_id,
        assignee_role=data.assignee_role,
        assignee_team=data.assignee_team,
        due_at=data.due_at,
        business_due_at=data.business_due_at,
        task_data=data.task_data,
        status=data.status,
    )
    return WorkflowTaskResponse.model_validate(task)


@router.post("/{task_id}/assign", response_model=WorkflowTaskResponse)
def assign_task(
    request: Request,
    task_id: UUID,
    assignee_user_id: UUID,
    assignment_type: str = "direct",
    delegation_id: UUID | None = None,
    db: Session = Depends(get_session),
) -> WorkflowTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.manage")
    _verify_csrf(request, db, context, get_settings())

    service = TaskService(db)
    task = service.assign_task(
        task_id=task_id,
        user_id=UUID(context.user_id),
        assignee_user_id=assignee_user_id,
        assignment_type=assignment_type,
        delegation_id=delegation_id,
    )
    return WorkflowTaskResponse.model_validate(task)


@router.post("/{task_id}/complete", response_model=WorkflowTaskResponse)
def complete_task(
    request: Request,
    task_id: UUID,
    data: WorkflowTaskComplete,
    db: Session = Depends(get_session),
) -> WorkflowTaskResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.manage")
    _verify_csrf(request, db, context, get_settings())

    service = TaskService(db)
    task = service.complete_task(
        task_id=task_id,
        user_id=UUID(context.user_id),
        outcome=data.outcome,
        notes=data.notes,
        task_data=data.task_data,
    )
    return WorkflowTaskResponse.model_validate(task)


@router.get("/{task_id}/assignments", response_model=list[WorkflowAssignmentResponse])
def get_task_assignments(
    request: Request,
    task_id: UUID,
    db: Session = Depends(get_session),
) -> list[WorkflowAssignmentResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    from invoicetruth.workflowflow.repository.tasks import WorkflowAssignmentRepository

    assignment_repo = WorkflowAssignmentRepository(db)
    assignments = assignment_repo.list_by_task(task_id)
    return [WorkflowAssignmentResponse.model_validate(a) for a in assignments]


@router.post(
    "/{task_id}/comments",
    response_model=WorkflowTaskCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    request: Request,
    task_id: UUID,
    data: WorkflowTaskCommentCreate,
    db: Session = Depends(get_session),
) -> WorkflowTaskCommentResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")
    _verify_csrf(request, db, context, get_settings())

    service = TaskService(db)
    comment = service.add_comment(
        task_id=task_id,
        user_id=UUID(context.user_id),
        content=data.content,
        mentioned_user_ids=data.mentioned_user_ids,
        comment_type=data.comment_type,
        is_internal=data.is_internal,
    )
    return WorkflowTaskCommentResponse.model_validate(comment)


@router.get("/{task_id}/comments", response_model=list[WorkflowTaskCommentResponse])
def list_comments(
    request: Request,
    task_id: UUID,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[WorkflowTaskCommentResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TaskService(db)
    comments = service.list_comments(task_id, UUID(context.user_id), limit, offset)
    return [WorkflowTaskCommentResponse.model_validate(c) for c in comments]


@router.post(
    "/{task_id}/evidence",
    response_model=WorkflowTaskEvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_evidence(
    request: Request,
    task_id: UUID,
    data: WorkflowTaskEvidenceCreate,
    db: Session = Depends(get_session),
) -> WorkflowTaskEvidenceResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.manage")
    _verify_csrf(request, db, context, get_settings())

    service = TaskService(db)
    evidence = service.add_evidence(
        task_id=task_id,
        user_id=UUID(context.user_id),
        document_id=data.document_id,
        evidence_type=data.evidence_type,
        title=data.title,
        description=data.description,
        file_name=data.file_name,
        file_size_bytes=data.file_size_bytes,
        mime_type=data.mime_type,
        checksum_sha256=data.checksum_sha256,
        storage_key=data.storage_key,
        storage_bucket=data.storage_bucket,
    )
    return WorkflowTaskEvidenceResponse.model_validate(evidence)


@router.get("/{task_id}/evidence", response_model=list[WorkflowTaskEvidenceResponse])
def list_evidence(
    request: Request,
    task_id: UUID,
    db: Session = Depends(get_session),
) -> list[WorkflowTaskEvidenceResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    service = TaskService(db)
    evidence = service.list_evidence(task_id, UUID(context.user_id))
    return [WorkflowTaskEvidenceResponse.model_validate(e) for e in evidence]
