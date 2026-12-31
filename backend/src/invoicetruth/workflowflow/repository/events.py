"""WorkflowFlow Events & Audit repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowAuditEvent,
    WorkflowEvent,
)


class WorkflowEventRepository:
    """Repository for workflow events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, event: WorkflowEvent) -> WorkflowEvent:
        self._session.add(event)
        self._session.flush()
        return event

    def get_by_id(self, event_id: UUID) -> WorkflowEvent | None:
        return self._session.get(WorkflowEvent, event_id)

    def get_by_idempotency_key(self, idempotency_key: str) -> WorkflowEvent | None:
        stmt = select(WorkflowEvent).where(
            WorkflowEvent.idempotency_key == idempotency_key,
        )
        return self._session.scalar(stmt)

    def get_by_correlation_id(self, correlation_id: str) -> list[WorkflowEvent]:
        stmt = (
            select(WorkflowEvent)
            .where(
                WorkflowEvent.correlation_id == correlation_id,
            )
            .order_by(WorkflowEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_unprocessed(self, organization_id: UUID, limit: int = 100) -> list[WorkflowEvent]:
        stmt = (
            select(WorkflowEvent)
            .where(
                WorkflowEvent.organization_id == organization_id,
                WorkflowEvent.processed.is_(False),
            )
            .order_by(WorkflowEvent.occurred_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_by_execution(self, execution_id: UUID) -> list[WorkflowEvent]:
        stmt = (
            select(WorkflowEvent)
            .where(
                WorkflowEvent.execution_id == execution_id,
            )
            .order_by(WorkflowEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def mark_processed(self, event: WorkflowEvent, error: str | None = None) -> None:
        event.processed = True
        event.processed_at = datetime.utcnow()
        event.processing_error = error
        self._session.add(event)
        self._session.flush()


class WorkflowAuditEventRepository:
    """Repository for workflow audit events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, audit_event: WorkflowAuditEvent) -> WorkflowAuditEvent:
        self._session.add(audit_event)
        self._session.flush()
        return audit_event

    def list_by_organization(
        self,
        organization_id: UUID,
        action: str | None = None,
        actor_user_id: UUID | None = None,
        execution_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[WorkflowAuditEvent]:
        stmt = select(WorkflowAuditEvent).where(
            WorkflowAuditEvent.organization_id == organization_id,
        )
        if action:
            stmt = stmt.where(WorkflowAuditEvent.action == action)
        if actor_user_id:
            stmt = stmt.where(WorkflowAuditEvent.actor_user_id == actor_user_id)
        if execution_id:
            stmt = stmt.where(WorkflowAuditEvent.execution_id == execution_id)
        stmt = stmt.order_by(WorkflowAuditEvent.occurred_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def list_by_execution(self, execution_id: UUID) -> list[WorkflowAuditEvent]:
        stmt = (
            select(WorkflowAuditEvent)
            .where(
                WorkflowAuditEvent.execution_id == execution_id,
            )
            .order_by(WorkflowAuditEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())
