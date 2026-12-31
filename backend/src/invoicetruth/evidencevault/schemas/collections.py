"""EvidenceVault Collections & Bundles schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceCollectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    collection_type: str = Field(
        default="manual", pattern="^(manual|investigation|dispute|audit|export|legal_hold)$"
    )
    metadata: dict[str, Any] | None = None


class EvidenceCollectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] | None = None


class EvidenceCollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    description: str | None
    collection_type: str
    metadata: dict[str, Any] | None
    created_by_user_id: UUID
    created_at: datetime
    updated_at: datetime


class EvidenceCollectionItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_record_id: UUID
    evidence_version_id: UUID | None = None
    annotation: str | None = Field(default=None, max_length=2000)


class EvidenceCollectionItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    collection_id: UUID
    evidence_record_id: UUID
    evidence_version_id: UUID | None
    annotation: str | None
    sort_order: int
    added_by_user_id: UUID
    added_at: datetime


class EvidenceBundleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    bundle_type: str = Field(
        default="investigation",
        pattern="^(investigation|dispute|audit|export|legal_hold|compliance_review)$",
    )
    metadata: dict[str, Any] | None = None
    export_id: UUID | None = None


class EvidenceBundleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    description: str | None
    bundle_type: str
    metadata: dict[str, Any] | None
    export_id: UUID | None
    created_by_user_id: UUID
    created_at: datetime


class EvidenceBundleItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_record_id: UUID
    evidence_version_id: UUID
    role: str = Field(
        default="evidence", pattern="^(evidence|supporting|contradictory|reference|decision)$"
    )
    annotation: str | None = Field(default=None, max_length=2000)


class EvidenceBundleItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    bundle_id: UUID
    evidence_record_id: UUID
    evidence_version_id: UUID
    role: str
    annotation: str | None
    added_by_user_id: UUID
    added_at: datetime
