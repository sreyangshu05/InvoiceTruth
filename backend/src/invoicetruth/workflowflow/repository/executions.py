"""WorkflowFlow Execution repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowExecution,
    WorkflowExecutionStep,
)


class WorkflowExecutionRepository:
    """Repository for workflow executions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, execution: WorkflowExecution) -> WorkflowExecution:
        self._session.add(execution)
        self._session.flush()
        return execution

    def get_by_id(self, execution_id: UUID) -> WorkflowExecution | None:
        return self._session.get(WorkflowExecution, execution_id)

    def get_by_idempotency_key(
        self, organization_id: UUID, idempotency_key: str
    ) -> WorkflowExecution | None:
        stmt = select(WorkflowExecution).where(
            WorkflowExecution.organization_id == organization_id,
            WorkflowExecution.idempotency_key == idempotency_key,
            WorkflowExecution.is_deleted.is_(False),
        )
        return self._session.scalar(stmt)

    def list_executions(
        self,
        organization_id: UUID,
        status: str | None = None,
        version_id: UUID | None = None,
        started_by_user_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WorkflowExecution]:
        stmt = select(WorkflowExecution).where(
            WorkflowExecution.organization_id == organization_id,
            WorkflowExecution.is_deleted.is_(False),
        )
        if status:
            stmt = stmt.where(WorkflowExecution.status == status)
        if version_id:
            stmt = stmt.where(WorkflowExecution.version_id == version_id)
        if started_by_user_id:
            stmt = stmt.where(WorkflowExecution.started_by_user_id == started_by_user_id)
        stmt = stmt.order_by(WorkflowExecution.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_active_executions(
        self, organization_id: UUID, limit: int = 100
    ) -> list[WorkflowExecution]:
        stmt = (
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
        return list(self._session.scalars(stmt).all())

    def update(self, execution: WorkflowExecution) -> WorkflowExecution:
        execution.updated_at = datetime.utcnow()
        self._session.add(execution)
        self._session.flush()
        return execution

    def soft_delete(self, execution: WorkflowExecution) -> None:
        execution.is_deleted = True
        execution.deleted_at = datetime.utcnow()
        self._session.add(execution)
        self._session.flush()


class WorkflowExecutionStepRepository:
    """Repository for workflow execution steps."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, step: WorkflowExecutionStep) -> WorkflowExecutionStep:
        self._session.add(step)
        self._session.flush()
        return step

    def get_by_id(self, step_id: UUID) -> WorkflowExecutionStep | None:
        return self._session.get(WorkflowExecutionStep, step_id)

    def list_by_execution(self, execution_id: UUID) -> list[WorkflowExecutionStep]:
        stmt = (
            select(WorkflowExecutionStep)
            .where(
                WorkflowExecutionStep.execution_id == execution_id,
            )
            .order_by(WorkflowExecutionStep.entered_at.asc().nulls_last())
        )
        return list(self._session.scalars(stmt).all())

    def get_current_steps(self, execution_id: UUID) -> list[WorkflowExecutionStep]:
        stmt = select(WorkflowExecutionStep).where(
            WorkflowExecutionStep.execution_id == execution_id,
            WorkflowExecutionStep.status.in_(["pending", "running"]),
        )
        return list(self._session.scalars(stmt).all())

    def update(self, step: WorkflowExecutionStep) -> WorkflowExecutionStep:
        self._session.add(step)
        self._session.flush()
        return step
