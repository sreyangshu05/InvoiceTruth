"""WorkflowFlow Task repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowAssignment,
    WorkflowTask,
    WorkflowTaskComment,
    WorkflowTaskEvidence,
)


class WorkflowTaskRepository:
    """Repository for workflow tasks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, task: WorkflowTask) -> WorkflowTask:
        self._session.add(task)
        self._session.flush()
        return task

    def get_by_id(self, task_id: UUID) -> WorkflowTask | None:
        return self._session.get(WorkflowTask, task_id)

    def list_tasks(
        self,
        organization_id: UUID,
        status: str | None = None,
        assignee_user_id: UUID | None = None,
        assignee_type: str | None = None,
        execution_id: UUID | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
        overdue_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowTask]:
        stmt = select(WorkflowTask).where(
            WorkflowTask.organization_id == organization_id,
            WorkflowTask.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(WorkflowTask.status == status)
        if assignee_user_id:
            stmt = stmt.where(WorkflowTask.assignee_user_id == assignee_user_id)
        if assignee_type:
            stmt = stmt.where(WorkflowTask.assignee_type == assignee_type)
        if execution_id:
            stmt = stmt.where(WorkflowTask.execution_id == execution_id)
        if related_entity_type:
            stmt = stmt.where(WorkflowTask.related_entity_type == related_entity_type)
        if related_entity_id:
            stmt = stmt.where(WorkflowTask.related_entity_id == related_entity_id)
        if overdue_only:
            stmt = stmt.where(
                WorkflowTask.due_at.is_not(None),
                WorkflowTask.due_at < datetime.utcnow(),
                WorkflowTask.status.in_(["open", "assigned", "in_progress", "waiting", "blocked"]),
            )
        stmt = (
            stmt.order_by(WorkflowTask.priority.desc(), WorkflowTask.due_at.asc().nulls_last())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def get_user_tasks(
        self, organization_id: UUID, user_id: UUID, include_delegated: bool = True
    ) -> list[WorkflowTask]:
        """Get tasks assigned to a user (direct or via delegation)."""
        stmt = select(WorkflowTask).where(
            WorkflowTask.organization_id == organization_id,
            WorkflowTask.is_deleted.is_(False),
            WorkflowTask.status.in_(["open", "assigned", "in_progress", "waiting", "blocked"]),
        )
        # Direct assignment
        direct = stmt.where(WorkflowTask.assignee_user_id == user_id)
        # Delegated assignment (would need to join workflow_assignments with delegation_id)
        if include_delegated:
            # This is a simplified version - full delegation check would join delegation table
            pass
        return list(self._session.scalars(direct).all())

    def get_overdue_tasks(self, organization_id: UUID, limit: int = 100) -> list[WorkflowTask]:
        now = datetime.utcnow()
        stmt = (
            select(WorkflowTask)
            .where(
                WorkflowTask.organization_id == organization_id,
                WorkflowTask.is_deleted.is_(False),
                WorkflowTask.due_at.is_not(None),
                WorkflowTask.due_at < now,
                WorkflowTask.status.in_(["open", "assigned", "in_progress", "waiting", "blocked"]),
            )
            .order_by(WorkflowTask.due_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, task: WorkflowTask) -> WorkflowTask:
        task.updated_at = datetime.utcnow()
        self._session.add(task)
        self._session.flush()
        return task

    def soft_delete(self, task: WorkflowTask) -> None:
        task.is_deleted = True
        task.deleted_at = datetime.utcnow()
        self._session.add(task)
        self._session.flush()


class WorkflowAssignmentRepository:
    """Repository for task assignments."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, assignment: WorkflowAssignment) -> WorkflowAssignment:
        self._session.add(assignment)
        self._session.flush()
        return assignment

    def get_by_id(self, assignment_id: UUID) -> WorkflowAssignment | None:
        return self._session.get(WorkflowAssignment, assignment_id)

    def get_current_assignment(self, task_id: UUID) -> WorkflowAssignment | None:
        stmt = select(WorkflowAssignment).where(
            WorkflowAssignment.task_id == task_id,
            WorkflowAssignment.is_current.is_(True),
        )
        return self._session.scalar(stmt)

    def list_by_task(self, task_id: UUID) -> list[WorkflowAssignment]:
        stmt = (
            select(WorkflowAssignment)
            .where(
                WorkflowAssignment.task_id == task_id,
            )
            .order_by(WorkflowAssignment.assigned_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def list_by_user(self, user_id: UUID, is_current: bool = True) -> list[WorkflowAssignment]:
        stmt = select(WorkflowAssignment).where(
            WorkflowAssignment.assigned_user_id == user_id,
        )
        if is_current:
            stmt = stmt.where(WorkflowAssignment.is_current.is_(True))
        return list(self._session.scalars(stmt).all())

    def update(self, assignment: WorkflowAssignment) -> WorkflowAssignment:
        self._session.add(assignment)
        self._session.flush()
        return assignment

    def mark_unassigned(self, assignment: WorkflowAssignment) -> None:
        assignment.is_current = False
        assignment.unassigned_at = datetime.utcnow()
        self._session.add(assignment)
        self._session.flush()


class WorkflowTaskCommentRepository:
    """Repository for task comments."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, comment: WorkflowTaskComment) -> WorkflowTaskComment:
        self._session.add(comment)
        self._session.flush()
        return comment

    def get_by_id(self, comment_id: UUID) -> WorkflowTaskComment | None:
        return self._session.get(WorkflowTaskComment, comment_id)

    def list_by_task(
        self, task_id: UUID, limit: int = 100, offset: int = 0
    ) -> list[WorkflowTaskComment]:
        stmt = (
            select(WorkflowTaskComment)
            .where(
                WorkflowTaskComment.task_id == task_id,
                WorkflowTaskComment.is_deleted.is_(False),
            )
            .order_by(WorkflowTaskComment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, comment: WorkflowTaskComment) -> WorkflowTaskComment:
        comment.updated_at = datetime.utcnow()
        self._session.add(comment)
        self._session.flush()
        return comment

    def soft_delete(self, comment: WorkflowTaskComment) -> None:
        comment.is_deleted = True
        comment.deleted_at = datetime.utcnow()
        self._session.add(comment)
        self._session.flush()


class WorkflowTaskEvidenceRepository:
    """Repository for task evidence."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, evidence: WorkflowTaskEvidence) -> WorkflowTaskEvidence:
        self._session.add(evidence)
        self._session.flush()
        return evidence

    def get_by_id(self, evidence_id: UUID) -> WorkflowTaskEvidence | None:
        return self._session.get(WorkflowTaskEvidence, evidence_id)

    def list_by_task(self, task_id: UUID) -> list[WorkflowTaskEvidence]:
        stmt = (
            select(WorkflowTaskEvidence)
            .where(
                WorkflowTaskEvidence.task_id == task_id,
            )
            .order_by(WorkflowTaskEvidence.uploaded_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def list_by_document(self, document_id: UUID) -> list[WorkflowTaskEvidence]:
        stmt = select(WorkflowTaskEvidence).where(
            WorkflowTaskEvidence.document_id == document_id,
        )
        return list(self._session.scalars(stmt).all())
