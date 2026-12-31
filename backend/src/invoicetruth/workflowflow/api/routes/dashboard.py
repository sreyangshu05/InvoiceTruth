"""WorkflowFlow Dashboard API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import User
from invoicetruth.db.session import get_session
from invoicetruth.identity.tenant_context import TenantContextError
from invoicetruth.workflowflow.domain.models import (
    ApprovalRequest,
    WorkflowEscalation,
    WorkflowExecution,
    WorkflowTask,
)
from invoicetruth.workflowflow.schemas.dashboard import (
    ActiveWorkflowResponse,
    DashboardOverviewResponse,
    EscalatedCaseResponse,
    OverdueTaskResponse,
    PendingApprovalResponse,
    TeamWorkloadResponse,
)

router = APIRouter(tags=["workflowflow-dashboard"])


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


@router.get("/overview", response_model=DashboardOverviewResponse)
def get_dashboard_overview(
    request: Request,
    db: Session = Depends(get_session),
) -> DashboardOverviewResponse:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    # Active workflows
    active_executions = (
        db.execute(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.organization_id == organization_id,
                WorkflowExecution.status.in_(
                    [
                        "pending",
                        "running",
                        "paused",
                        "awaiting_approval",
                        "awaiting_task",
                        "escalated",
                    ]
                ),
                WorkflowExecution.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # Pending approvals
    pending_approvals = (
        db.execute(
            select(func.count(ApprovalRequest.id)).where(
                ApprovalRequest.organization_id == organization_id,
                ApprovalRequest.status.in_(["pending", "in_progress"]),
            )
        ).scalar()
        or 0
    )

    # Assigned tasks (current user)
    my_tasks = (
        db.execute(
            select(func.count(WorkflowTask.id)).where(
                WorkflowTask.organization_id == organization_id,
                WorkflowTask.assignee_user_id == UUID(context.user_id),
                WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                WorkflowTask.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # Overdue tasks (current user)
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    overdue_tasks = (
        db.execute(
            select(func.count(WorkflowTask.id)).where(
                WorkflowTask.organization_id == organization_id,
                WorkflowTask.assignee_user_id == UUID(context.user_id),
                WorkflowTask.due_at.is_not(None),
                WorkflowTask.due_at < now,
                WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                WorkflowTask.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # Escalated cases
    escalated_cases = (
        db.execute(
            select(func.count(WorkflowEscalation.id)).where(
                WorkflowEscalation.organization_id == organization_id,
                WorkflowEscalation.resolved.is_(False),
            )
        ).scalar()
        or 0
    )

    # Blocked workflows
    blocked_workflows = (
        db.execute(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.organization_id == organization_id,
                WorkflowExecution.status == "awaiting_task",
                WorkflowExecution.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # Completed today
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    completed_today = (
        db.execute(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.organization_id == organization_id,
                WorkflowExecution.status == "completed",
                WorkflowExecution.completed_at >= today_start,
                WorkflowExecution.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # Failed executions
    failed_executions = (
        db.execute(
            select(func.count(WorkflowExecution.id)).where(
                WorkflowExecution.organization_id == organization_id,
                WorkflowExecution.status == "failed",
                WorkflowExecution.is_deleted.is_(False),
            )
        ).scalar()
        or 0
    )

    # SLA breaches
    from invoicetruth.workflowflow.domain.models import WorkflowDeadline

    sla_breaches = (
        db.execute(
            select(func.count(WorkflowDeadline.id)).where(
                WorkflowDeadline.organization_id == organization_id,
                WorkflowDeadline.is_breached.is_(True),
            )
        ).scalar()
        or 0
    )

    return DashboardOverviewResponse(
        active_workflows=active_executions,
        pending_approvals=pending_approvals,
        assigned_tasks=my_tasks,
        overdue_tasks=overdue_tasks,
        escalated_cases=escalated_cases,
        blocked_workflows=blocked_workflows,
        completed_today=completed_today,
        failed_executions=failed_executions,
        sla_breaches=sla_breaches,
    )


@router.get("/active-workflows", response_model=list[ActiveWorkflowResponse])
def get_active_workflows(
    request: Request,
    limit: int = 50,
    db: Session = Depends(get_session),
) -> list[ActiveWorkflowResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    from invoicetruth.workflowflow.repository.definitions import WorkflowDefinitionRepository

    def_repo = WorkflowDefinitionRepository(db)

    executions = (
        db.execute(
            select(WorkflowExecution)
            .where(
                WorkflowExecution.organization_id == organization_id,
                WorkflowExecution.status.in_(
                    [
                        "pending",
                        "running",
                        "paused",
                        "awaiting_approval",
                        "awaiting_task",
                        "escalated",
                    ]
                ),
                WorkflowExecution.is_deleted.is_(False),
            )
            .order_by(WorkflowExecution.started_at.asc().nulls_last())
            .limit(limit)
        )
        .scalars()
        .all()
    )

    results = []
    for ex in executions:
        definition = def_repo.get_by_id(organization_id, ex.version_id) if ex.version_id else None
        version = None
        if ex.version_id:
            from invoicetruth.workflowflow.repository.definitions import WorkflowVersionRepository

            version_repo = WorkflowVersionRepository(db)
            version = version_repo.get_by_id(ex.version_id)

        results.append(
            ActiveWorkflowResponse(
                execution_id=ex.id,
                definition_id=definition.id
                if definition
                else UUID("00000000-0000-0000-0000-000000000000"),
                definition_name=definition.name if definition else "Unknown",
                definition_code=definition.code if definition else "unknown",
                version_number=version.version_number if version else 1,
                status=ex.status,
                current_nodes=ex.current_node_ids or [],
                started_at=ex.started_at,
                started_by_user_id=ex.started_by_user_id,
                priority="normal",  # Would compute from tasks
            )
        )

    return results


@router.get("/pending-approvals", response_model=list[PendingApprovalResponse])
def get_pending_approvals(
    request: Request,
    limit: int = 50,
    db: Session = Depends(get_session),
) -> list[PendingApprovalResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "approval.read")

    from invoicetruth.workflowflow.repository.definitions import WorkflowDefinitionRepository

    def_repo = WorkflowDefinitionRepository(db)

    approvals = (
        db.execute(
            select(ApprovalRequest)
            .where(
                ApprovalRequest.organization_id == organization_id,
                ApprovalRequest.status.in_(["pending", "in_progress"]),
            )
            .order_by(ApprovalRequest.due_at.asc().nulls_last(), ApprovalRequest.created_at.asc())
            .limit(limit)
        )
        .scalars()
        .all()
    )

    results = []
    for ap in approvals:
        execution = db.get(WorkflowExecution, ap.execution_id)
        definition = (
            def_repo.get_by_id(organization_id, execution.version_id)
            if execution and execution.version_id
            else None
        )
        if execution and execution.version_id:
            from invoicetruth.workflowflow.repository.definitions import WorkflowVersionRepository

            version_repo = WorkflowVersionRepository(db)
            version_repo.get_by_id(execution.version_id)

        eligible_count = len(ap.eligible_approver_user_ids) if ap.eligible_approver_user_ids else 0
        # Count decisions
        decisions = (
            db.execute(
                select(func.count(ApprovalRequest.id)).where(
                    ApprovalRequest.id == ap.id,
                )
            ).scalar()
            or 0
        )  # Would count decisions properly

        results.append(
            PendingApprovalResponse(
                approval_request_id=ap.id,
                execution_id=ap.execution_id,
                definition_name=definition.name if definition else "Unknown",
                title=ap.title,
                stage=ap.stage,
                strategy=ap.strategy,
                amount=str(ap.amount) if ap.amount else None,
                currency=ap.currency,
                due_at=ap.due_at,
                eligible_approvers_count=eligible_count,
                decisions_received=decisions,
            )
        )

    return results


@router.get("/overdue-tasks", response_model=list[OverdueTaskResponse])
def get_overdue_tasks(
    request: Request,
    limit: int = 50,
    db: Session = Depends(get_session),
) -> list[OverdueTaskResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    from datetime import UTC, datetime

    from invoicetruth.workflowflow.repository.definitions import WorkflowDefinitionRepository

    def_repo = WorkflowDefinitionRepository(db)

    now = datetime.now(UTC)
    tasks = (
        db.execute(
            select(WorkflowTask)
            .where(
                WorkflowTask.organization_id == organization_id,
                WorkflowTask.due_at.is_not(None),
                WorkflowTask.due_at < now,
                WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                WorkflowTask.is_deleted.is_(False),
            )
            .order_by(WorkflowTask.due_at.asc())
            .limit(limit)
        )
        .scalars()
        .all()
    )

    results = []
    for task in tasks:
        execution = db.get(WorkflowExecution, task.execution_id)
        definition = (
            def_repo.get_by_id(organization_id, execution.version_id)
            if execution and execution.version_id
            else None
        )

        days_overdue = (now - task.due_at).days if task.due_at else 0

        results.append(
            OverdueTaskResponse(
                task_id=task.id,
                execution_id=task.execution_id,
                definition_name=definition.name if definition else "Unknown",
                title=task.title,
                task_type=task.task_type,
                priority=task.priority,
                status=task.status,
                assignee_user_id=task.assignee_user_id,
                due_at=task.due_at,
                business_due_at=task.business_due_at,
                days_overdue=days_overdue,
            )
        )

    return results


@router.get("/escalated-cases", response_model=list[EscalatedCaseResponse])
def get_escalated_cases(
    request: Request,
    limit: int = 50,
    db: Session = Depends(get_session),
) -> list[EscalatedCaseResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    from invoicetruth.workflowflow.repository.definitions import WorkflowDefinitionRepository

    def_repo = WorkflowDefinitionRepository(db)

    escalations = (
        db.execute(
            select(WorkflowEscalation)
            .where(
                WorkflowEscalation.organization_id == organization_id,
                WorkflowEscalation.resolved.is_(False),
            )
            .order_by(WorkflowEscalation.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )

    results = []
    for esc in escalations:
        execution = db.get(WorkflowExecution, esc.execution_id) if esc.execution_id else None
        definition = (
            def_repo.get_by_id(organization_id, execution.version_id)
            if execution and execution.version_id
            else None
        )

        results.append(
            EscalatedCaseResponse(
                escalation_id=esc.id,
                execution_id=esc.execution_id or UUID("00000000-0000-0000-0000-000000000000"),
                definition_name=definition.name if definition else "Unknown",
                trigger_type=esc.trigger_type,
                action_taken=esc.action_taken,
                escalated_to_user_id=esc.escalated_to_user_id,
                escalated_to_role=esc.escalated_to_role,
                created_at=esc.created_at,
                resolved=esc.resolved,
            )
        )

    return results


@router.get("/team-workload", response_model=list[TeamWorkloadResponse])
def get_team_workload(
    request: Request,
    db: Session = Depends(get_session),
) -> list[TeamWorkloadResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "workflow.read")

    # Get all members with workflow.manage capability
    from invoicetruth.db.models import Membership

    members = db.execute(
        select(Membership.user_id, Membership.role).where(
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
        )
    ).all()

    results = []
    for membership in members:
        user_id = membership.user_id
        active_tasks = (
            db.execute(
                select(func.count(WorkflowTask.id)).where(
                    WorkflowTask.organization_id == organization_id,
                    WorkflowTask.assignee_user_id == user_id,
                    WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                    WorkflowTask.is_deleted.is_(False),
                )
            ).scalar()
            or 0
        )

        overdue_tasks = (
            db.execute(
                select(func.count(WorkflowTask.id)).where(
                    WorkflowTask.organization_id == organization_id,
                    WorkflowTask.assignee_user_id == user_id,
                    WorkflowTask.due_at.is_not(None),
                    WorkflowTask.due_at < datetime.now(UTC),
                    WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                    WorkflowTask.is_deleted.is_(False),
                )
            ).scalar()
            or 0
        )

        # Get pending approvals for this user
        pending_approvals = (
            db.execute(
                select(func.count(ApprovalRequest.id)).where(
                    ApprovalRequest.organization_id == organization_id,
                    ApprovalRequest.status.in_(["pending", "in_progress"]),
                )
            ).scalar()
            or 0
        )  # Would filter by eligible_approver_user_ids

        # Calculate average task age
        avg_age_result = (
            db.execute(
                select(
                    func.avg(
                        func.extract("epoch", datetime.now(UTC) - WorkflowTask.created_at) / 86400
                    )
                ).where(
                    WorkflowTask.organization_id == organization_id,
                    WorkflowTask.assignee_user_id == user_id,
                    WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
                    WorkflowTask.is_deleted.is_(False),
                )
            ).scalar()
            or 0.0
        )

        user = db.get(User, user_id)

        results.append(
            TeamWorkloadResponse(
                team=membership.role,
                active_tasks=active_tasks,
                overdue_tasks=overdue_tasks,
                pending_approvals=pending_approvals,
                avg_task_age_days=float(avg_age_result),
                members=[
                    {
                        "user_id": str(user_id),
                        "email": user.email if user else "Unknown",
                        "role": membership.role,
                        "active_tasks": active_tasks,
                        "overdue_tasks": overdue_tasks,
                    }
                ],
            )
        )

    return results
