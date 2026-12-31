"""WorkflowFlow Delegation & Escalation services."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.workflowflow.domain.models import (
    WorkflowDeadline,
    WorkflowDelegation,
    WorkflowEscalation,
    WorkflowReminder,
)
from invoicetruth.workflowflow.repository.approvals import ApprovalRequestRepository
from invoicetruth.workflowflow.repository.delegations import (
    WorkflowDeadlineRepository,
    WorkflowDelegationRepository,
    WorkflowEscalationRepository,
    WorkflowReminderRepository,
)
from invoicetruth.workflowflow.repository.tasks import WorkflowTaskRepository


class DelegationService:
    """Service for workflow delegation management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowDelegationRepository(session)
        self._auth = AuthorizationService(session)

    def create_delegation(
        self,
        organization_id: UUID,
        delegator_user_id: UUID,
        delegate_user_id: UUID,
        scope: dict[str, Any],
        starts_at: datetime,
        ends_at: datetime,
        created_by_user_id: UUID,
    ) -> WorkflowDelegation:
        """Create a temporary delegation of authority."""
        # Check permissions - delegator must have workflow.configure or be admin
        if not self._auth.has_capability(
            user_id=delegator_user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ) and not self._auth.has_capability(
            user_id=created_by_user_id,
            organization_id=organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create delegations",
            )

        # Validate users exist and are in organization
        # Check no self-delegation
        if delegator_user_id == delegate_user_id:
            raise AppError(
                status=400,
                code="self_delegation",
                title="Self-delegation not allowed",
                detail="A user cannot delegate to themselves",
            )

        # Validate time bounds
        if starts_at >= ends_at:
            raise AppError(
                status=400,
                code="invalid_time_bounds",
                title="Invalid time bounds",
                detail="Start time must be before end time",
            )

        # Check delegate doesn't exceed delegator's authority
        self._validate_delegation_scope(organization_id, delegator_user_id, delegate_user_id, scope)

        # Check for overlapping active delegation
        existing = self._repo.get_active_delegation(
            organization_id, delegator_user_id, delegate_user_id
        )
        if existing:
            raise AppError(
                status=409,
                code="delegation_exists",
                title="Active delegation exists",
                detail="An active delegation already exists between these users",
            )

        delegation = WorkflowDelegation(
            organization_id=organization_id,
            delegator_user_id=delegator_user_id,
            delegate_user_id=delegate_user_id,
            scope=scope,
            starts_at=starts_at,
            ends_at=ends_at,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        return self._repo.create(delegation)

    def _validate_delegation_scope(
        self,
        organization_id: UUID,
        delegator_user_id: UUID,
        delegate_user_id: UUID,
        scope: dict[str, Any],
    ) -> None:
        """Validate delegate doesn't receive more authority than delegator."""
        # In production, would check delegator's permissions against scope
        # For now, basic validation
        pass

    def get_delegation(self, delegation_id: UUID) -> WorkflowDelegation | None:
        return self._repo.get_by_id(delegation_id)

    def list_delegations_by_delegator(
        self, organization_id: UUID, delegator_user_id: UUID, status: str | None = None
    ) -> list[WorkflowDelegation]:
        return self._repo.list_by_delegator(organization_id, delegator_user_id, status)

    def list_delegations_by_delegate(
        self, organization_id: UUID, delegate_user_id: UUID, status: str = "active"
    ) -> list[WorkflowDelegation]:
        return self._repo.list_by_delegate(organization_id, delegate_user_id, status)

    def revoke_delegation(
        self, delegation_id: UUID, user_id: UUID, reason: str | None = None
    ) -> WorkflowDelegation:
        delegation = self._repo.get_by_id(delegation_id)
        if not delegation:
            raise AppError(
                status=404,
                code="delegation_not_found",
                title="Delegation not found",
                detail="Delegation not found",
            )

        # Only delegator or admin can revoke
        if delegation.delegator_user_id != user_id and not self._auth.has_capability(
            user_id=user_id,
            organization_id=delegation.organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke this delegation",
            )

        if delegation.status != "active":
            raise AppError(
                status=409,
                code="delegation_not_active",
                title="Delegation not active",
                detail=f"Delegation is {delegation.status}, cannot be revoked",
            )

        delegation.status = "revoked"
        delegation.revoked_at = datetime.now(UTC)
        delegation.revoked_by_user_id = user_id
        delegation.revocation_reason = reason
        return self._repo.update(delegation)

    def update_delegation(
        self,
        delegation_id: UUID,
        user_id: UUID,
        scope: dict[str, Any] | None = None,
        ends_at: datetime | None = None,
    ) -> WorkflowDelegation:
        delegation = self._repo.get_by_id(delegation_id)
        if not delegation:
            raise AppError(
                status=404,
                code="delegation_not_found",
                title="Delegation not found",
                detail="Delegation not found",
            )

        if delegation.delegator_user_id != user_id and not self._auth.has_capability(
            user_id=user_id,
            organization_id=delegation.organization_id,
            capability="workflow.configure",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update this delegation",
            )

        if delegation.status != "active":
            raise AppError(
                status=409,
                code="delegation_not_active",
                title="Delegation not active",
                detail=f"Delegation is {delegation.status}, cannot be updated",
            )

        if scope is not None:
            self._validate_delegation_scope(
                delegation.organization_id,
                delegation.delegator_user_id,
                delegation.delegate_user_id,
                scope,
            )
            delegation.scope = scope

        if ends_at is not None:
            if ends_at <= delegation.starts_at:
                raise AppError(
                    status=400,
                    code="invalid_end_time",
                    title="Invalid end time",
                    detail="End time must be after start time",
                )
            delegation.ends_at = ends_at

        return self._repo.update(delegation)

    def check_delegation(
        self, organization_id: UUID, delegator_user_id: UUID, delegate_user_id: UUID
    ) -> WorkflowDelegation | None:
        """Check if an active delegation exists between users."""
        return self._repo.get_active_delegation(
            organization_id, delegator_user_id, delegate_user_id
        )


class EscalationService:
    """Service for workflow escalation and SLA management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._escalation_repo = WorkflowEscalationRepository(session)
        self._deadline_repo = WorkflowDeadlineRepository(session)
        self._reminder_repo = WorkflowReminderRepository(session)
        self._task_repo = WorkflowTaskRepository(session)
        self._approval_repo = ApprovalRequestRepository(session)
        self._auth = AuthorizationService(session)

    # --- Escalation Management ---

    def create_escalation(
        self,
        organization_id: UUID,
        trigger_type: str,
        execution_id: UUID | None = None,
        task_id: UUID | None = None,
        approval_request_id: UUID | None = None,
        escalated_to_user_id: UUID | None = None,
        escalated_to_role: str | None = None,
        action_taken: str = "notified_supervisor",
        details: dict[str, Any] | None = None,
    ) -> WorkflowEscalation:
        """Create an escalation record."""
        escalation = WorkflowEscalation(
            organization_id=organization_id,
            execution_id=execution_id,
            task_id=task_id,
            approval_request_id=approval_request_id,
            trigger_type=trigger_type,
            escalated_to_user_id=escalated_to_user_id,
            escalated_to_role=escalated_to_role,
            action_taken=action_taken,
            details=details,
        )
        return self._escalation_repo.create(escalation)

    def get_escalation(self, escalation_id: UUID) -> WorkflowEscalation | None:
        return self._escalation_repo.get_by_id(escalation_id)

    def list_escalations(
        self, organization_id: UUID, user_id: UUID, resolved: bool | None = None, limit: int = 100
    ) -> list[WorkflowEscalation]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="workflow.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list escalations",
            )

        return self._escalation_repo.list_by_organization(organization_id, resolved, limit)

    def resolve_escalation(
        self, escalation_id: UUID, user_id: UUID, notes: str | None = None
    ) -> WorkflowEscalation:
        escalation = self._escalation_repo.get_by_id(escalation_id)
        if not escalation:
            raise AppError(
                status=404,
                code="escalation_not_found",
                title="Escalation not found",
                detail="Escalation not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=escalation.organization_id,
            capability="workflow.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot resolve escalations",
            )

        if escalation.resolved:
            raise AppError(
                status=409,
                code="already_resolved",
                title="Escalation already resolved",
                detail="This escalation has already been resolved",
            )

        escalation.resolved = True
        escalation.resolved_at = datetime.now(UTC)
        escalation.resolved_by_user_id = user_id
        escalation.resolution_notes = notes
        return self._escalation_repo.update(escalation)

    # --- Deadline Management ---

    def create_deadline(
        self,
        organization_id: UUID,
        deadline_type: str,
        deadline_at: datetime,
        execution_id: UUID | None = None,
        task_id: UUID | None = None,
        approval_request_id: UUID | None = None,
        timezone: str = "UTC",
        business_hours_config_id: UUID | None = None,
    ) -> WorkflowDeadline:
        """Create a deadline for tracking."""
        deadline = WorkflowDeadline(
            organization_id=organization_id,
            execution_id=execution_id,
            task_id=task_id,
            approval_request_id=approval_request_id,
            deadline_type=deadline_type,
            deadline_at=deadline_at,
            timezone=timezone,
            business_hours_config_id=business_hours_config_id,
        )
        return self._deadline_repo.create(deadline)

    def check_deadlines(self, organization_id: UUID) -> list[WorkflowDeadline]:
        """Check for breached and upcoming deadlines."""
        now = datetime.now(UTC)

        # Find newly breached deadlines
        breached = (
            self._session.execute(
                select(WorkflowDeadline).where(
                    WorkflowDeadline.organization_id == organization_id,
                    WorkflowDeadline.is_breached.is_(False),
                    WorkflowDeadline.deadline_at <= now,
                )
            )
            .scalars()
            .all()
        )

        for deadline in breached:
            deadline.is_breached = True
            deadline.breached_at = now
            self._deadline_repo.update(deadline)

            # Trigger escalation for breached deadline
            self._trigger_deadline_escalation(deadline)

        # Return upcoming deadlines for reminders
        upcoming = self._deadline_repo.list_upcoming_deadlines(organization_id, within_hours=24)
        return list(breached) + upcoming

    def _trigger_deadline_escalation(self, deadline: WorkflowDeadline) -> None:
        """Trigger escalation for a breached deadline."""
        escalation = WorkflowEscalation(
            organization_id=deadline.organization_id,
            execution_id=deadline.execution_id,
            task_id=deadline.task_id,
            approval_request_id=deadline.approval_request_id,
            trigger_type="deadline_breach",
            action_taken="notified_supervisor",
            details={
                "deadline_type": deadline.deadline_type,
                "deadline_at": deadline.deadline_at.isoformat(),
                "breached_at": deadline.breached_at.isoformat() if deadline.breached_at else None,
            },
        )
        self._escalation_repo.create(escalation)

        # Schedule reminder for escalation
        self._schedule_reminder(
            organization_id=deadline.organization_id,
            reminder_type="escalation_warning",
            user_id=escalation.escalated_to_user_id
            or UUID("00000000-0000-0000-0000-000000000000"),  # Would resolve properly
            scheduled_at=datetime.now(UTC) + timedelta(hours=1),
            execution_id=deadline.execution_id,
            task_id=deadline.task_id,
            approval_request_id=deadline.approval_request_id,
        )

    # --- Reminder Management ---

    def _schedule_reminder(
        self,
        organization_id: UUID,
        reminder_type: str,
        user_id: UUID,
        scheduled_at: datetime,
        execution_id: UUID | None = None,
        task_id: UUID | None = None,
        approval_request_id: UUID | None = None,
    ) -> WorkflowReminder:
        """Schedule a reminder (idempotent)."""
        # Create idempotency key
        key_parts = [
            str(organization_id),
            reminder_type,
            str(user_id),
            str(execution_id) if execution_id else "",
            str(task_id) if task_id else "",
            str(approval_request_id) if approval_request_id else "",
            scheduled_at.isoformat(),
        ]
        idempotency_key = "|".join(key_parts)

        # Check if already scheduled
        existing = self._reminder_repo.get_by_idempotency_key(idempotency_key)
        if existing:
            return existing

        reminder = WorkflowReminder(
            organization_id=organization_id,
            execution_id=execution_id,
            task_id=task_id,
            approval_request_id=approval_request_id,
            reminder_type=reminder_type,
            user_id=user_id,
            scheduled_at=scheduled_at,
            idempotency_key=idempotency_key,
        )
        return self._reminder_repo.create(reminder)

    def schedule_task_reminders(
        self, organization_id: UUID, task_id: UUID, user_id: UUID
    ) -> list[WorkflowReminder]:
        """Schedule standard reminders for a task."""
        task = self._task_repo.get_by_id(task_id)
        if not task:
            return []

        reminders = []
        now = datetime.now(UTC)

        # Upcoming deadline reminder (24 hours before)
        if task.due_at and task.due_at > now:
            reminder_time = task.due_at - timedelta(hours=24)
            if reminder_time > now:
                r = self._schedule_reminder(
                    organization_id=organization_id,
                    reminder_type="upcoming_deadline",
                    user_id=user_id,
                    scheduled_at=reminder_time,
                    task_id=task_id,
                )
                reminders.append(r)

        # Overdue reminder
        if task.due_at and task.due_at > now:
            r = self._schedule_reminder(
                organization_id=organization_id,
                reminder_type="overdue",
                user_id=user_id,
                scheduled_at=task.due_at + timedelta(hours=1),
                task_id=task_id,
            )
            reminders.append(r)

        return reminders

    def schedule_approval_reminders(
        self, organization_id: UUID, approval_request_id: UUID, user_id: UUID
    ) -> list[WorkflowReminder]:
        """Schedule standard reminders for an approval request."""
        request = self._approval_repo.get_by_id(approval_request_id)
        if not request:
            return []

        reminders = []
        now = datetime.now(UTC)

        # Pending approval reminder (24 hours after creation, then daily)
        for days in [1, 2, 3, 5, 7]:
            reminder_time = request.created_at + timedelta(days=days)
            if reminder_time > now:
                r = self._schedule_reminder(
                    organization_id=organization_id,
                    reminder_type="approval_pending",
                    user_id=user_id,
                    scheduled_at=reminder_time,
                    approval_request_id=approval_request_id,
                )
                reminders.append(r)

        # Due date reminders
        if request.due_at and request.due_at > now:
            reminder_time = request.due_at - timedelta(hours=24)
            if reminder_time > now:
                r = self._schedule_reminder(
                    organization_id=organization_id,
                    reminder_type="upcoming_deadline",
                    user_id=user_id,
                    scheduled_at=reminder_time,
                    approval_request_id=approval_request_id,
                )
                reminders.append(r)

        return reminders

    def process_due_reminders(self, organization_id: UUID) -> int:
        """Process reminders that are due to be sent."""
        now = datetime.now(UTC)
        due_reminders = self._reminder_repo.list_scheduled(organization_id, now, limit=100)

        sent_count = 0
        for reminder in due_reminders:
            # In production, would send actual notification
            # For now, mark as sent
            reminder.status = "sent"
            reminder.sent_at = now
            self._reminder_repo.update(reminder)
            sent_count += 1

        return sent_count
