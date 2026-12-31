"""WorkflowFlow Definition schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowDefinitionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=64, pattern="^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = Field(default=None, max_length=20)
    is_template: bool = False


class WorkflowDefinitionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = Field(default=None, max_length=20)


class WorkflowDefinitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    code: str
    name: str
    description: str | None
    category: str | None
    tags: list[str] | None
    status: str
    current_version_id: UUID | None
    is_template: bool
    template_source_id: UUID | None
    created_by_user_id: UUID
    updated_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime


class WorkflowVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    definition_id: UUID
    version_number: int
    definition_snapshot: dict[str, Any]
    change_summary: str | None
    status: str
    published_by_user_id: UUID
    published_at: datetime
    activated_at: datetime | None
    activated_by_user_id: UUID | None
    archived_at: datetime | None
    archived_by_user_id: UUID | None
    config_overrides: dict[str, Any] | None


class WorkflowVersionPublish(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change_summary: str = Field(min_length=1, max_length=1000)
    config_overrides: dict[str, Any] | None = None


class WorkflowDefinitionClone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_code: str = Field(min_length=1, max_length=64, pattern="^[a-z][a-z0-9_]*$")
    new_name: str = Field(min_length=1, max_length=255)
    copy_as_template: bool = False
