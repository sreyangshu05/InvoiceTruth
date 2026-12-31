"""WorkflowFlow Delegation & Escalation repositories."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.workflowflow.domain.models import (
    WorkflowDeadline,
    WorkflowDelegation,
    WorkflowEscalation,
    WorkflowReminder,
)


class WorkflowDelegationRepository:
    """Repository for workflow delegations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, delegation: WorkflowDelegation) -> WorkflowDelegation:
        self._session.add(delegation)
        self._session.flush()
        return delegation

    def get_by_id(self, delegation_id: UUID) -> WorkflowDelegation | None:
        return self._session.get(WorkflowDelegation, delegation_id)

    def get_active_delegation(
        self, organization_id: UUID, delegator_user_id: UUID, delegate_user_id: UUID
    ) -> WorkflowDelegation | None:
        now = datetime.utcnow()
        stmt = select(WorkflowDelegation).where(
            WorkflowDelegation.organization_id == organization_id,
            WorkflowDelegation.delegator_user_id == delegator_user_id,
            WorkflowDelegation.delegate_user_id == delegate_user_id,
            WorkflowDelegation.status == "active",
            WorkflowDelegation.starts_at <= now,
            WorkflowDelegation.ends_at >= now,
        )
        return self._session.scalar(stmt)

    def list_by_delegator(
        self, organization_id: UUID, delegator_user_id: UUID, status: str | None = None
    ) -> list[WorkflowDelegation]:
        stmt = select(WorkflowDelegation).where(
            WorkflowDelegation.organization_id == organization_id,
            WorkflowDelegation.delegator_user_id == delegator_user_id,
        )
        if status:
            stmt = stmt.where(WorkflowDelegation.status == status)
        stmt = stmt.order_by(WorkflowDelegation.created_at.desc())
        return list(self._session.scalars(stmt).all())

    def list_by_delegate(
        self, organization_id: UUID, delegate_user_id: UUID, status: str = "active"
    ) -> list[WorkflowDelegation]:
        now = datetime.utcnow()
        stmt = (
            select(WorkflowDelegation)
            .where(
                WorkflowDelegation.organization_id == organization_id,
                WorkflowDelegation.delegate_user_id == delegate_user_id,
                WorkflowDelegation.status == status,
                WorkflowDelegation.starts_at <= now,
                WorkflowDelegation.ends_at >= now,
            )
            .order_by(WorkflowDelegation.starts_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_expiring_soon(
        self, organization_id: UUID, within_hours: int = 24
    ) -> list[WorkflowDelegation]:
        from datetime import timedelta

        now = datetime.utcnow()
        threshold = now + timedelta(hours=within_hours)
        stmt = select(WorkflowDelegation).where(
            WorkflowDelegation.organization_id == organization_id,
            WorkflowDelegation.status == "active",
            WorkflowDelegation.ends_at <= threshold,
            WorkflowDelegation.ends_at >= now,
        )
        return list(self._session.scalars(stmt).all())

    def update(self, delegation: WorkflowDelegation) -> WorkflowDelegation:
        delegation.updated_at = datetime.utcnow()
        self._session.add(delegation)
        self._session.flush()
        return delegation


class WorkflowEscalationRepository:
    """Repository for workflow escalations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, escalation: WorkflowEscalation) -> WorkflowEscalation:
        self._session.add(escalation)
        self._session.flush()
        return escalation

    def get_by_id(self, escalation_id: UUID) -> WorkflowEscalation | None:
        return self._session.get(WorkflowEscalation, escalation_id)

    def list_by_organization(
        self, organization_id: UUID, resolved: bool | None = None, limit: int = 100
    ) -> list[WorkflowEscalation]:
        stmt = select(WorkflowEscalation).where(
            WorkflowEscalation.organization_id == organization_id,
        )
        if resolved is not None:
            stmt = stmt.where(WorkflowEscalation.resolved == resolved)
        stmt = stmt.order_by(WorkflowEscalation.created_at.desc()).limit(limit)
        return list(self._session.scalars(stmt).all())

    def list_by_execution(self, execution_id: UUID) -> list[WorkflowEscalation]:
        stmt = (
            select(WorkflowEscalation)
            .where(
                WorkflowEscalation.execution_id == execution_id,
            )
            .order_by(WorkflowEscalation.created_at.desc())
        )
        return list(self._session.scalars(stmt).all())

    def list_unresolved(self, organization_id: UUID, limit: int = 100) -> list[WorkflowEscalation]:
        stmt = (
            select(WorkflowEscalation)
            .where(
                WorkflowEscalation.organization_id == organization_id,
                WorkflowEscalation.resolved.is_(False),
            )
            .order_by(WorkflowEscalation.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, escalation: WorkflowEscalation) -> WorkflowEscalation:
        self._session.add(escalation)
        self._session.flush()
        return escalation


class WorkflowDeadlineRepository:
    """Repository for workflow deadlines."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, deadline: WorkflowDeadline) -> WorkflowDeadline:
        self._session.add(deadline)
        self._session.flush()
        return deadline

    def get_by_id(self, deadline_id: UUID) -> WorkflowDeadline | None:
        return self._session.get(WorkflowDeadline, deadline_id)

    def list_by_organization(
        self, organization_id: UUID, breached: bool | None = None, limit: int = 100
    ) -> list[WorkflowDeadline]:
        stmt = select(WorkflowDeadline).where(
            WorkflowDeadline.organization_id == organization_id,
        )
        if breached is not None:
            stmt = stmt.where(WorkflowDeadline.is_breached == breached)
        stmt = stmt.order_by(WorkflowDeadline.deadline_at.asc()).limit(limit)
        return list(self._session.scalars(stmt).all())

    def list_upcoming_deadlines(
        self, organization_id: UUID, within_hours: int = 24, limit: int = 100
    ) -> list[WorkflowDeadline]:
        from datetime import timedelta

        now = datetime.utcnow()
        threshold = now + timedelta(hours=within_hours)
        stmt = (
            select(WorkflowDeadline)
            .where(
                WorkflowDeadline.organization_id == organization_id,
                WorkflowDeadline.is_breached.is_(False),
                WorkflowDeadline.deadline_at <= threshold,
                WorkflowDeadline.deadline_at >= now,
            )
            .order_by(WorkflowDeadline.deadline_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_breached_deadlines(
        self, organization_id: UUID, limit: int = 100
    ) -> list[WorkflowDeadline]:
        stmt = (
            select(WorkflowDeadline)
            .where(
                WorkflowDeadline.organization_id == organization_id,
                WorkflowDeadline.is_breached.is_(True),
            )
            .order_by(WorkflowDeadline.breached_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def update(self, deadline: WorkflowDeadline) -> WorkflowDeadline:
        self._session.add(deadline)
        self._session.flush()
        return deadline


class WorkflowReminderRepository:
    """Repository for workflow reminders."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, reminder: WorkflowReminder) -> WorkflowReminder:
        self._session.add(reminder)
        self._session.flush()
        return reminder

    def get_by_id(self, reminder_id: UUID) -> WorkflowReminder | None:
        return self._session.get(WorkflowReminder, reminder_id)

    def get_by_idempotency_key(self, idempotency_key: str) -> WorkflowReminder | None:
        stmt = select(WorkflowReminder).where(
            WorkflowReminder.idempotency_key == idempotency_key,
        )
        return self._session.scalar(stmt)

    def list_scheduled(
        self, organization_id: UUID, before: datetime, limit: int = 100
    ) -> list[WorkflowReminder]:
        stmt = (
            select(WorkflowReminder)
            .where(
                WorkflowReminder.organization_id == organization_id,
                WorkflowReminder.status == "scheduled",
                WorkflowReminder.scheduled_at <= before,
            )
            .order_by(WorkflowReminder.scheduled_at.asc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt).all())

    def list_by_user(self, user_id: UUID, status: str | None = None) -> list[WorkflowReminder]:
        stmt = select(WorkflowReminder).where(
            WorkflowReminder.user_id == user_id,
        )
        if status:
            stmt = stmt.where(WorkflowReminder.status == status)
        stmt = stmt.order_by(WorkflowReminder.scheduled_at.desc())
        return list(self._session.scalars(stmt).all())

    def update(self, reminder: WorkflowReminder) -> WorkflowReminder:
        self._session.add(reminder)
        self._session.flush()
        return reminder
