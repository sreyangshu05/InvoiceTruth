"""WorkflowFlow Task schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowTaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_id: UUID
    step_id: UUID | None = None
    node_key: str
    title: str = Field(min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=2000)
    task_type: str = Field(
        default="general",
        pattern="^(general|approval|review|data_entry|investigation|verification)$",
    )
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    assignee_type: str = Field(default="unassigned", pattern="^(unassigned|user|role|team|queue)$")
    assignee_user_id: UUID | None = None
    assignee_role: str | None = Field(default=None, max_length=64)
    assignee_team: str | None = Field(default=None, max_length=128)
    due_at: datetime | None = None
    business_due_at: datetime | None = None
    sla_response_at: datetime | None = None
    sla_resolution_at: datetime | None = None
    related_entity_type: str | None = Field(default=None, max_length=64)
    related_entity_id: UUID | None = None
    task_data: dict[str, Any] | None = None
    depends_on_task_ids: list[UUID] | None = None
    parent_task_id: UUID | None = None


class WorkflowTaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=2000)
    priority: str | None = Field(default=None, pattern="^(low|normal|high|urgent)$")
    assignee_type: str | None = Field(default=None, pattern="^(unassigned|user|role|team|queue)$")
    assignee_user_id: UUID | None = None
    assignee_role: str | None = Field(default=None, max_length=64)
    assignee_team: str | None = Field(default=None, max_length=128)
    due_at: datetime | None = None
    business_due_at: datetime | None = None
    sla_response_at: datetime | None = None
    sla_resolution_at: datetime | None = None
    task_data: dict[str, Any] | None = None
    status: str | None = Field(
        default=None,
        pattern="^(open|assigned|in_progress|waiting|blocked|completed|cancelled|overdue)$",
    )


class WorkflowTaskComplete(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: str = Field(pattern="^(approved|rejected|completed|escalated|cancelled)$")
    notes: str | None = Field(default=None, max_length=2000)
    task_data: dict[str, Any] | None = None


class WorkflowTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    execution_id: UUID
    step_id: UUID | None
    node_key: str
    title: str
    description: str | None
    task_type: str
    priority: str
    status: str
    assignee_type: str
    assignee_user_id: UUID | None
    assignee_role: str | None
    assignee_team: str | None
    due_at: datetime | None
    business_due_at: datetime | None
    sla_response_at: datetime | None
    sla_resolution_at: datetime | None
    related_entity_type: str | None
    related_entity_id: UUID | None
    task_data: dict[str, Any] | None
    completed_by_user_id: UUID | None
    completed_at: datetime | None
    completion_outcome: str | None
    completion_notes: str | None
    depends_on_task_ids: list[str] | None
    parent_task_id: UUID | None
    created_at: datetime
    updated_at: datetime


class WorkflowAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    assignment_type: str
    assigned_user_id: UUID | None
    assigned_role: str | None
    assigned_team: str | None
    assigned_by_user_id: UUID | None
    delegation_id: UUID | None
    assigned_at: datetime
    unassigned_at: datetime | None
    reason: str | None
    is_current: bool


class WorkflowTaskCommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=5000)
    mentioned_user_ids: list[UUID] | None = None
    comment_type: str = Field(default="comment", pattern="^(comment|note|clarification_request)$")
    is_internal: bool = True


class WorkflowTaskCommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    author_user_id: UUID
    content: str
    mentioned_user_ids: list[str] | None
    comment_type: str
    is_internal: bool
    created_at: datetime
    updated_at: datetime


class WorkflowTaskEvidenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID | None = None
    evidence_type: str = Field(pattern="^(document|screenshot|file|link|note)$")
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    file_name: str | None = None
    file_size_bytes: int | None = None
    mime_type: str | None = None
    checksum_sha256: str | None = None
    storage_key: str | None = None
    storage_bucket: str | None = None


class WorkflowTaskEvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    document_id: UUID | None
    evidence_type: str
    title: str
    description: str | None
    file_name: str | None
    file_size_bytes: int | None
    mime_type: str | None
    checksum_sha256: str | None
    storage_key: str | None
    storage_bucket: str | None
    uploaded_by_user_id: UUID
    uploaded_at: datetime
