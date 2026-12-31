"""WorkflowFlow Delegation schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkflowDelegationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delegator_user_id: UUID
    delegate_user_id: UUID
    scope: dict[str, Any] = Field(default_factory=dict)
    starts_at: datetime
    ends_at: datetime


class WorkflowDelegationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: dict[str, Any] | None = None
    ends_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(active|revoked)$")


class WorkflowDelegationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    delegator_user_id: UUID
    delegate_user_id: UUID
    scope: dict[str, Any]
    starts_at: datetime
    ends_at: datetime
    status: str
    revoked_at: datetime | None
    revoked_by_user_id: UUID | None
    revocation_reason: str | None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime
