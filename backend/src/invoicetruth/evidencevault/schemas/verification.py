"""EvidenceVault Verification schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceVerificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    evidence_record_id: UUID
    evidence_version_id: UUID
    verification_type: str
    status: str
    checksum_sha256: str | None
    expected_checksum_sha256: str | None
    details: dict[str, Any] | None
    notes: str | None
    verified_by_user_id: UUID | None
    verified_at: datetime | None
    created_at: datetime


class VerificationIntegrityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_version_id: UUID


class VerificationSourceIdentityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_version_id: UUID
    expected_source_module: str
    expected_source_entity_type: str
    expected_source_entity_id: UUID


class VerificationCrossDocumentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_version_id: UUID
    related_version_ids: list[UUID] = Field(min_length=1, max_length=50)


class VerificationHumanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_version_id: UUID
    notes: str | None = Field(default=None, max_length=2000)
