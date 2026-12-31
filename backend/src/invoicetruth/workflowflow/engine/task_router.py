"""WorkflowFlow Task Router - Intelligent task assignment."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.db.models import Membership, Role, RolePermission
from invoicetruth.workflowflow.domain.models import WorkflowTask


class TaskRouter:
    """Intelligent task assignment engine.

    Assigns tasks based on:
    - Direct user assignment
    - Role-based assignment
    - Team-based assignment
    - Queue-based (round-robin, least loaded)
    - Workload balancing
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def route_task(self, task: WorkflowTask) -> list[UUID]:
        """Determine eligible assignees for a task.

        Returns list of user IDs eligible for assignment.
        """
        assignee_type = task.assignee_type

        if assignee_type == "user" and task.assignee_user_id:
            return [task.assignee_user_id]

        elif assignee_type == "role" and task.assignee_role:
            return self._get_users_with_role(task.organization_id, task.assignee_role)

        elif assignee_type == "team" and task.assignee_team:
            return self._get_users_in_team(task.organization_id, task.assignee_team)

        elif assignee_type == "queue":
            return self._get_queue_members(task.organization_id, task)

        # Default: users with workflow.manage capability
        return self._get_users_with_capability(task.organization_id, "workflow.manage")

    def _get_users_with_role(self, organization_id: UUID, role: str) -> list[UUID]:
        stmt = select(Membership.user_id).where(
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
            Membership.role == role,
        )
        return list(self._session.scalars(stmt).all())

    def _get_users_in_team(self, organization_id: UUID, team: str) -> list[UUID]:
        # In production, would join team membership table
        # For now, use a custom field or department
        stmt = select(Membership.user_id).where(
            Membership.organization_id == organization_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
        )
        # Would filter by team/department attribute
        return list(self._session.scalars(stmt).all())

    def _get_queue_members(self, organization_id: UUID, task: WorkflowTask) -> list[UUID]:
        """Get users in a work queue, ordered by current workload."""
        # Get all users with workflow.manage capability
        users = self._get_users_with_capability(organization_id, "workflow.manage")

        # Sort by current assigned task count (least loaded first)
        user_workloads = []
        for user_id in users:
            count = self._count_active_tasks(organization_id, user_id)
            user_workloads.append((user_id, count))

        user_workloads.sort(key=lambda x: x[1])
        return [u[0] for u in user_workloads]

    def _get_users_with_capability(self, organization_id: UUID, capability: str) -> list[UUID]:
        stmt = (
            select(Membership.user_id)
            .join(Role, Role.name == Membership.role)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .where(
                Membership.organization_id == organization_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                Role.organization_id == organization_id,
                Role.is_deleted.is_(False),
                RolePermission.permission == capability,
            )
        )
        return list(self._session.scalars(stmt).all())

    def _count_active_tasks(self, organization_id: UUID, user_id: UUID) -> int:
        from sqlalchemy import func

        stmt = select(func.count(WorkflowTask.id)).where(
            WorkflowTask.organization_id == organization_id,
            WorkflowTask.assignee_user_id == user_id,
            WorkflowTask.status.in_(["assigned", "in_progress", "waiting", "blocked"]),
            WorkflowTask.is_deleted.is_(False),
        )
        return self._session.scalar(stmt) or 0

    def assign_task_auto(self, task: WorkflowTask) -> UUID | None:
        """Automatically assign task to best available user."""
        eligible = self.route_task(task)
        if not eligible:
            return None

        # For direct/role/team, return first eligible
        if task.assignee_type in ("user", "role", "team"):
            return eligible[0]

        # For queue, use least loaded
        return eligible[0]

    def rebalance_workload(self, organization_id: UUID) -> dict[str, Any]:
        """Analyze and optionally rebalance workload across team members."""
        users = self._get_users_with_capability(organization_id, "workflow.manage")
        workloads = {}

        for user_id in users:
            count = self._count_active_tasks(organization_id, user_id)
            workloads[str(user_id)] = count

        avg = sum(workloads.values()) / len(workloads) if workloads else 0
        max_load = max(workloads.values()) if workloads else 0
        min_load = min(workloads.values()) if workloads else 0

        return {
            "workloads": workloads,
            "average": avg,
            "max": max_load,
            "min": min_load,
            "imbalanced": max_load - min_load > avg * 0.5 if avg > 0 else False,
        }
