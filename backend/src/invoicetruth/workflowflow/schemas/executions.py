"""WorkflowFlow Execution schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowExecutionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_id: UUID
    context: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=256)
    correlation_id: str | None = Field(default=None, max_length=64)


class WorkflowExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    version_id: UUID
    status: str
    current_node_ids: list[str]
    context: dict[str, Any]
    idempotency_key: str | None
    correlation_id: str | None
    trigger_event_id: UUID | None
    trigger_source: str | None
    started_by_user_id: UUID | None
    started_at: datetime | None
    completed_at: datetime | None
    paused_at: datetime | None
    error_class: str | None
    error_message: str | None
    failed_step_id: UUID | None
    retry_count: int
    max_retries: int
    parent_execution_id: UUID | None
    created_at: datetime
    updated_at: datetime


class WorkflowExecutionStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    execution_id: UUID
    node_key: str
    node_type: str
    status: str
    input_data: dict[str, Any] | None
    output_data: dict[str, Any] | None
    error_class: str | None
    error_message: str | None
    entered_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    attempt_number: int
    created_at: datetime


class WorkflowExecutionTimelineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    execution_id: UUID
    steps: list[WorkflowExecutionStepResponse]
    current_status: str
    current_nodes: list[str]
    started_at: datetime | None
    completed_at: datetime | None
    total_duration_seconds: int | None
