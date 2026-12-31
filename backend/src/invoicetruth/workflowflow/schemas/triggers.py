"""WorkflowFlow Trigger schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowTriggerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_source: str = Field(min_length=1, max_length=64)
    event_type: str = Field(min_length=1, max_length=128)
    filter_config: dict[str, Any] | None = None
    initial_context_template: dict[str, Any] | None = None
    idempotency_key_template: str | None = Field(default=None, max_length=256)


class WorkflowTriggerUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filter_config: dict[str, Any] | None = None
    initial_context_template: dict[str, Any] | None = None
    idempotency_key_template: str | None = Field(default=None, max_length=256)
    is_active: bool | None = None


class WorkflowTriggerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    definition_id: UUID
    event_source: str
    event_type: str
    filter_config: dict[str, Any] | None
    initial_context_template: dict[str, Any] | None
    idempotency_key_template: str | None
    is_active: bool
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
