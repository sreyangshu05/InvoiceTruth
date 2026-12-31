"""WorkflowFlow Approval schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApprovalRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    execution_id: UUID
    task_id: UUID | None
    node_key: str
    stage: int
    strategy: str
    required_approver_user_ids: list[str] | None
    required_approver_roles: list[str] | None
    quorum_count: int | None
    eligible_approver_user_ids: list[str]
    status: str
    title: str
    description: str | None
    amount: str | None
    currency: str | None
    related_entity_type: str | None
    related_entity_id: UUID | None
    request_data: dict[str, Any] | None
    due_at: datetime | None
    decided_at: datetime | None
    decided_by_user_id: UUID | None
    final_decision: str | None
    escalated: bool
    escalated_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApprovalDecisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: str = Field(pattern="^(approve|reject|request_changes)$")
    reason: str | None = Field(default=None, max_length=2000)
    decision_data: dict[str, Any] | None = None


class ApprovalDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    request_id: UUID
    user_id: UUID
    decision: str
    reason: str | None
    delegation_id: UUID | None
    acted_on_behalf_of_user_id: UUID | None
    decided_at: datetime
    decision_data: dict[str, Any] | None


class ApprovalHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: UUID
    decisions: list[ApprovalDecisionResponse]
    current_status: str
    required_approvals: int
    received_approvals: int
    required_rejections: int
    received_rejections: int
