"""WorkflowFlow Designer schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowNodeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_key: str = Field(min_length=1, max_length=64, pattern="^[a-z][a-z0-9_]*$")
    node_type: str = Field(
        pattern="^(start|end|task|approval|condition|branch|assignment|notification|delay|escalation|human_review)$"
    )
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    config: dict[str, Any] = Field(default_factory=dict)
    position_x: int = Field(default=0, ge=0)
    position_y: int = Field(default=0, ge=0)
    ui_color: str | None = Field(default=None, pattern="^#[0-9a-fA-F]{6}$")
    ui_icon: str | None = Field(default=None, max_length=64)


class WorkflowNodeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    config: dict[str, Any] | None = None
    position_x: int | None = Field(default=None, ge=0)
    position_y: int | None = Field(default=None, ge=0)
    ui_color: str | None = Field(default=None, pattern="^#[0-9a-fA-F]{6}$")
    ui_icon: str | None = Field(default=None, max_length=64)
    is_active: bool | None = None


class WorkflowNodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_id: UUID
    node_key: str
    node_type: str
    name: str
    description: str | None
    config: dict[str, Any]
    position_x: int
    position_y: int
    ui_color: str | None
    ui_icon: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class WorkflowTransitionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_node_id: UUID
    to_node_id: UUID
    condition_id: UUID | None = None
    priority: int = Field(default=0, ge=0)
    label: str | None = Field(default=None, max_length=128)
    is_default: bool = False


class WorkflowTransitionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    condition_id: UUID | None = None
    priority: int | None = Field(default=None, ge=0)
    label: str | None = Field(default=None, max_length=128)
    is_default: bool | None = None


class WorkflowTransitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_id: UUID
    from_node_id: UUID
    to_node_id: UUID
    condition_id: UUID | None
    priority: int
    label: str | None
    is_default: bool
    created_at: datetime


class WorkflowConditionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    condition_key: str = Field(min_length=1, max_length=64, pattern="^[a-z][a-z0-9_]*$")
    description: str | None = Field(default=None, max_length=500)
    expression: dict[str, Any]


class WorkflowConditionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, max_length=500)
    expression: dict[str, Any] | None = None


class WorkflowConditionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_id: UUID
    condition_key: str
    description: str | None
    expression: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class WorkflowGraphResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version_id: UUID
    version_number: int
    nodes: list[WorkflowNodeResponse]
    transitions: list[WorkflowTransitionResponse]
    conditions: list[WorkflowConditionResponse]


class WorkflowValidationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_id: UUID


class WorkflowValidationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    is_valid: bool
    errors: list[str]
    warnings: list[str]
    node_count: int
    transition_count: int
    has_start_node: bool
    has_end_node: bool
    unreachable_nodes: list[str]
    cycles_detected: list[list[str]]
