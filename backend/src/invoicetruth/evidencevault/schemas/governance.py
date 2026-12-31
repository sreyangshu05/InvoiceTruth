"""EvidenceVault Governance schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RetentionPolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_category: str = Field(
        pattern="^(financial_document|procurement_record|delivery_evidence|payment_evidence|banking_record|identity_evidence|approval_record|investigation_record|communication_record|system_generated_record|other)$"
    )
    retention_days: int = Field(ge=1)
    description: str | None = Field(default=None, max_length=2000)
    legal_hold_exempt: Literal[False] = False
    applies_to_all_sources: bool = True
    source_modules: list[str] | None = None


class RetentionPolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retention_days: int | None = Field(default=None, ge=1)
    legal_hold_exempt: Literal[False] | None = None
    description: str | None = Field(default=None, max_length=2000)


class RetentionPolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    evidence_category: str
    retention_days: int
    legal_hold_exempt: bool
    description: str | None
    applies_to_all_sources: bool
    source_modules: list[str] | None
    version_number: int
    previous_version_id: UUID | None
    is_active: bool
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class LegalHoldCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    reason: str = Field(min_length=1)
    scope_definition: dict[str, Any]
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class LegalHoldUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope_definition: dict[str, Any] | None = None


class LegalHoldResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    reason: str
    scope_definition: dict[str, Any]
    status: str
    starts_at: datetime
    ends_at: datetime | None
    requested_by_user_id: UUID
    approved_by_user_id: UUID | None
    approved_at: datetime | None
    released_at: datetime | None
    released_by_user_id: UUID | None
    created_at: datetime
    updated_at: datetime


class LegalHoldAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    releaser_user_id: UUID
    reason: str | None = None


class RetentionComplianceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    expired_count: int
    active_holds_count: int
    expired_details: list[dict]
    active_holds: list[dict]
