"""EvidenceVault Relationship schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceRelationshipCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_evidence_id: UUID
    target_evidence_id: UUID
    relationship_type: str = Field(
        pattern="^(supports|contradicts|references|derived_from|supersedes|corrects|related_to|approved_by|allocated_to|settles|partially_settles)$"
    )
    metadata: dict[str, Any] | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class EvidenceRelationshipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    source_evidence_id: UUID
    target_evidence_id: UUID
    relationship_type: str
    metadata: dict[str, Any] | None
    confidence: float | None
    created_by_user_id: UUID
    created_at: datetime
