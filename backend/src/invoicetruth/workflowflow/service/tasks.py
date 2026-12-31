"""WorkflowFlow Task service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_correlation_id
from invoicetruth.notifications.service.event_client import NotificationEventClient
from invoicetruth.workflowflow.domain.models import (
    WorkflowAssignment,
    WorkflowExecution,
    WorkflowTask,
    WorkflowTaskComment,
    WorkflowTaskEvidence,
)
from invoicetruth.workflowflow.repository.executions import WorkflowExecutionRepository
from invoicetruth.workflowflow.repository.tasks import (
    WorkflowAssignmentRepository,
    WorkflowTaskCommentRepository,
    WorkflowTaskEvidenceRepository,
    WorkflowTaskRepository,
)


class TaskService:
    """Service for workflow task management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowTaskRepository(session)
        self._assignment_repo = WorkflowAssignmentRepository(session)
        self._comment_repo = WorkflowTaskCommentRepository(session)
        self._evidence_repo = WorkflowTaskEvidenceRepository(session)
        self._execution_repo = WorkflowExecutionRepository(session)
        self._auth = AuthorizationService(session)
        self._notifications = NotificationEventClient(session)

    def create_task_from_node(
        self,
        execution: WorkflowExecution,
        node_key: str,
        step_id: UUID | None,
        title: str,
        description: str | None = None,
        task_type: str = "general",
        priority: str = "normal",
        assignee_type: str = "role",
        assignee_role: str | None = None,
        assignee_team: str | None = None,
        due_at: datetime | None = None,
        business_due_at: datetime | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
        task_data: dict[str, Any] | None = None,
        depends_on_task_ids: list[UUID] | None = None,
    ) -> WorkflowTask:
        """Create a task from workflow node execution."""
        task = WorkflowTask(
            organization_id=execution.organization_id,
            execution_id=execution.id,
            step_id=step_id,
            node_key=node_key,
            title=title,
            description=description,
            task_type=task_type,
            priority=priority,
            assignee_type=assignee_type,
            assignee_role=assignee_role,
            assignee_team=assignee_team,
            due_at=due_at,
            business_due_at=business_due_at,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            task_data=task_data or {},
            depends_on_task_ids=[str(t) for t in depends_on_task_ids]
            if depends_on_task_ids
            else None,
            status="open",
        )

        # If assignee_type is user, resolve immediately
        if assignee_type == "user" and task_data and task_data.get("assignee_user_id"):
            # Direct user assignment
            task.assignee_user_id = UUID(str(task_data["assignee_user_id"]))
            task.assignee_type = "user"
            task.status = "assigned"
        elif assignee_type == "role" and assignee_role:
            # Role-based assignment - would resolve to users with that role
            # For now, leave unassigned (goes to role queue)
            pass
        elif assignee_type == "team" and assignee_team:
            # Team-based assignment
            pass

        task = self._repo.create(task)
        if task.assignee_user_id:
            self._create_assignment(task, task.assignee_user_id, "direct", None)
            self._notify_assignee(task, None)
        return task

    def _notify_assignee(self, task: WorkflowTask, assigned_by_user_id: UUID | None) -> None:
        correlation_id = new_correlation_id()
        self._notifications.publish(
            event_type="workflow.task.assigned",
            organization_id=task.organization_id,
            payload={
                "task_id": str(task.id),
                "task_title": task.title,
                "assignee_user_id": str(task.assignee_user_id),
                "assigned_by_user_id": str(assigned_by_user_id) if assigned_by_user_id else None,
            },
            correlation_id=correlation_id,
            source_module="workflowflow",
            idempotency_key=f"workflow.task.assigned:{task.id}:{task.assignee_user_id}:{correlation_id}",
        )

    def _create_assignment(
        self,
        task: WorkflowTask,
        user_id: UUID,
        assignment_type: str,
        assigned_by_user_id: UUID | None,
        delegation_id: UUID | None = None,
    ) -> WorkflowAssignment:
        """Create a task assignment record."""
        # Mark any current assignment as not current
        current = self._assignment_repo.get_current_assignment(task.id)
        if current:
            self._assignment_repo.mark_unassigned(current)

        assignment = WorkflowAssignment(
            task_id=task.id,
            assignment_type=assignment_type,
            assigned_user_id=user_id,
            assigned_by_user_id=assigned_by_user_id,
            delegation_id=delegation_id,
            assigned_at=datetime.now(UTC),
            is_current=True,
        )
        return self._assignment_repo.create(assignment)

    def get_task(self, task_id: UUID, user_id: UUID) -> WorkflowTask:
        task = self._repo.get_by_id(task_id)
        if not task or task.is_deleted:
            raise AppError(
                status=404,
                code="task_not_found",
                title="Task not found",
                detail="Workflow task not found",
            )

        # Check authorization
        if not self._can_access_task(task, user_id):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access this task",
            )

        return task

    def _can_access_task(self, task: WorkflowTask, user_id: UUID) -> bool:
        """Check if user can access task."""
        # Assignee can access
        if task.assignee_user_id == user_id:
            return True
        # Creator of execution can access
        execution = self._execution_repo.get_by_id(task.execution_id)
        if execution and execution.started_by_user_id == user_id:
            return True
        # User with workflow.read capability in organization
        if self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.read",
        ):
            return True
        return False

    def list_tasks(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        assignee_user_id: UUID | None = None,
        execution_id: UUID | None = None,
        overdue_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowTask]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list workflow tasks",
            )

        return self._repo.list_tasks(
            organization_id=organization_id,
            status=status,
            assignee_user_id=assignee_user_id,
            execution_id=execution_id,
            overdue_only=overdue_only,
            limit=limit,
            offset=offset,
        )

    def get_my_tasks(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowTask]:
        """Get tasks assigned to the current user."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access tasks",
            )

        # Get direct assignments
        tasks = self._repo.list_tasks(
            organization_id=organization_id,
            assignee_user_id=user_id,
            status=status,
            limit=limit,
            offset=offset,
        )
        return tasks

    def update_task(
        self,
        task_id: UUID,
        user_id: UUID,
        title: str | None = None,
        description: str | None = None,
        priority: str | None = None,
        assignee_type: str | None = None,
        assignee_user_id: UUID | None = None,
        assignee_role: str | None = None,
        assignee_team: str | None = None,
        due_at: datetime | None = None,
        business_due_at: datetime | None = None,
        task_data: dict[str, Any] | None = None,
        status: str | None = None,
    ) -> WorkflowTask:
        task = self.get_task(task_id, user_id)
        previous_assignee = task.assignee_user_id

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update workflow tasks",
            )

        if title is not None:
            task.title = title
        if description is not None:
            task.description = description
        if priority is not None:
            task.priority = priority
        if assignee_type is not None:
            task.assignee_type = assignee_type
        if assignee_user_id is not None:
            task.assignee_user_id = assignee_user_id
            if assignee_user_id:
                task.status = "assigned"
                self._create_assignment(task, assignee_user_id, "direct", user_id)
            else:
                task.status = "open"
        if assignee_role is not None:
            task.assignee_role = assignee_role
        if assignee_team is not None:
            task.assignee_team = assignee_team
        if due_at is not None:
            task.due_at = due_at
        if business_due_at is not None:
            task.business_due_at = business_due_at
        if task_data is not None:
            task.task_data = task_data
        if status is not None:
            task.status = status

        task = self._repo.update(task)
        if task.assignee_user_id and task.assignee_user_id != previous_assignee:
            self._notify_assignee(task, user_id)
        return task

    def assign_task(
        self,
        task_id: UUID,
        user_id: UUID,
        assignee_user_id: UUID,
        assignment_type: str = "direct",
        delegation_id: UUID | None = None,
    ) -> WorkflowTask:
        task = self.get_task(task_id, user_id)
        previous_assignee = task.assignee_user_id

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot assign workflow tasks",
            )

        # Update task
        task.assignee_user_id = assignee_user_id
        task.assignee_type = "user"
        task.status = "assigned"
        self._repo.update(task)

        # Create assignment record
        self._create_assignment(task, assignee_user_id, assignment_type, user_id, delegation_id)
        if assignee_user_id != previous_assignee:
            self._notify_assignee(task, user_id)

        return task

    def complete_task(
        self,
        task_id: UUID,
        user_id: UUID,
        outcome: str,
        notes: str | None = None,
        task_data: dict[str, Any] | None = None,
    ) -> WorkflowTask:
        task = self.get_task(task_id, user_id)

        if task.status in ("completed", "cancelled"):
            raise AppError(
                status=409,
                code="task_already_completed",
                title="Task already completed",
                detail=f"Task is already {task.status}",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot complete workflow tasks",
            )

        # Verify user is assignee or has management permission
        if task.assignee_user_id != user_id and not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="not_assignee",
                title="Not assigned to task",
                detail="Only the assignee can complete this task",
            )

        task.status = "completed"
        task.completed_by_user_id = user_id
        task.completed_at = datetime.now(UTC)
        task.completion_outcome = outcome
        task.completion_notes = notes
        if task_data:
            task.task_data = {**(task.task_data or {}), **task_data}

        self._repo.update(task)

        # Mark current assignment as not current
        current = self._assignment_repo.get_current_assignment(task.id)
        if current:
            self._assignment_repo.mark_unassigned(current)

        # Trigger workflow continuation (would be async in production)
        self._continue_workflow_after_task(task)

        return task

    def _continue_workflow_after_task(self, task: WorkflowTask) -> None:
        """Signal workflow execution to continue after task completion."""
        # In production, this would publish an event or trigger a job
        # For now, we'll just note that the workflow should continue
        pass

    def add_comment(
        self,
        task_id: UUID,
        user_id: UUID,
        content: str,
        mentioned_user_ids: list[UUID] | None = None,
        comment_type: str = "comment",
        is_internal: bool = True,
    ) -> WorkflowTaskComment:
        task = self.get_task(task_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot comment on workflow tasks",
            )

        comment = WorkflowTaskComment(
            task_id=task_id,
            author_user_id=user_id,
            content=content,
            mentioned_user_ids=[str(u) for u in mentioned_user_ids] if mentioned_user_ids else None,
            comment_type=comment_type,
            is_internal=is_internal,
        )
        return self._comment_repo.create(comment)

    def list_comments(
        self, task_id: UUID, user_id: UUID, limit: int = 100, offset: int = 0
    ) -> list[WorkflowTaskComment]:
        self.get_task(task_id, user_id)
        return self._comment_repo.list_by_task(task_id, limit, offset)

    def add_evidence(
        self,
        task_id: UUID,
        user_id: UUID,
        document_id: UUID | None = None,
        evidence_type: str = "document",
        title: str = "",
        description: str | None = None,
        file_name: str | None = None,
        file_size_bytes: int | None = None,
        mime_type: str | None = None,
        checksum_sha256: str | None = None,
        storage_key: str | None = None,
        storage_bucket: str | None = None,
    ) -> WorkflowTaskEvidence:
        task = self.get_task(task_id, user_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=task.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot add evidence to workflow tasks",
            )

        evidence = WorkflowTaskEvidence(
            task_id=task_id,
            document_id=document_id,
            evidence_type=evidence_type,
            title=title,
            description=description,
            file_name=file_name,
            file_size_bytes=file_size_bytes,
            mime_type=mime_type,
            checksum_sha256=checksum_sha256,
            storage_key=storage_key,
            storage_bucket=storage_bucket,
            uploaded_by_user_id=user_id,
        )
        return self._evidence_repo.create(evidence)

    def list_evidence(self, task_id: UUID, user_id: UUID) -> list[WorkflowTaskEvidence]:
        self.get_task(task_id, user_id)
        return self._evidence_repo.list_by_task(task_id)
