"""EvidenceVault Audit schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AuditEventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_type: str = Field(
        default="human_user",
        pattern="^(human_user|system_service|background_worker|external_integration|automated_engine)$",
    )
    action: str = Field(min_length=1, max_length=128)
    resource_type: str = Field(min_length=1, max_length=64)
    resource_id: UUID
    outcome: str = Field(pattern="^(success|denied|failure)$")
    correlation_id: str | None = Field(default=None, max_length=64)
    source_module: str = Field(
        default="evidencevault",
        pattern="^(evidencevault|documenthub|truthocr|entitylink|purchaseverify|deliveryproof|paymatch|discrepancyiq|workflowflow|external)$",
    )
    previous_values: dict[str, Any] | None = None
    new_values: dict[str, Any] | None = None
    reason_code: str | None = Field(default=None, max_length=64)


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    actor_user_id: UUID | None
    actor_type: str
    action: str
    resource_type: str
    resource_id: UUID
    outcome: str
    correlation_id: str | None
    source_module: str
    previous_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    reason_code: str | None
    occurred_at: datetime


class AuditChainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    chain_id: UUID
    audit_event_id: UUID
    sequence_number: int
    previous_hash: str | None
    current_hash: str
    chain_type: str
    created_at: datetime


class IntegrityCheckpointCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chain_id: UUID
    checkpoint_type: str = Field(
        default="periodic", pattern="^(periodic|export|legal_hold|manual|external_anchor)$"
    )
    external_reference: str | None = Field(default=None, max_length=256)


class IntegrityCheckpointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    chain_id: UUID
    checkpoint_hash: str
    last_event_id: UUID
    last_sequence_number: int
    checkpoint_type: str
    external_reference: str | None
    verified_by_user_id: UUID | None
    verified_at: datetime | None
    created_at: datetime
