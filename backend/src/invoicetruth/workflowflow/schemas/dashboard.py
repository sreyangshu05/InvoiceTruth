"""WorkflowFlow Dashboard schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DashboardOverviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    active_workflows: int
    pending_approvals: int
    assigned_tasks: int
    overdue_tasks: int
    escalated_cases: int
    blocked_workflows: int
    completed_today: int
    failed_executions: int
    sla_breaches: int


class ActiveWorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    execution_id: UUID
    definition_id: UUID
    definition_name: str
    definition_code: str
    version_number: int
    status: str
    current_nodes: list[str]
    started_at: datetime | None
    started_by_user_id: UUID | None
    priority: str | None


class PendingApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    approval_request_id: UUID
    execution_id: UUID
    definition_name: str
    title: str
    stage: int
    strategy: str
    amount: str | None
    currency: str | None
    due_at: datetime | None
    eligible_approvers_count: int
    decisions_received: int


class OverdueTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: UUID
    execution_id: UUID
    definition_name: str
    title: str
    task_type: str
    priority: str
    status: str
    assignee_user_id: UUID | None
    due_at: datetime | None
    business_due_at: datetime | None
    days_overdue: int


class EscalatedCaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    escalation_id: UUID
    execution_id: UUID
    definition_name: str
    trigger_type: str
    action_taken: str
    escalated_to_user_id: UUID | None
    escalated_to_role: str | None
    created_at: datetime
    resolved: bool


class TeamWorkloadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    team: str
    active_tasks: int
    overdue_tasks: int
    pending_approvals: int
    avg_task_age_days: float
    members: list[dict[str, Any]]
