"""EvidenceVault Export schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceExportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    export_type: str = Field(
        default="zip_archive",
        pattern="^(zip_archive|pdf_report|csv_index|json_manifest|source_documents)$",
    )
    scope_definition: dict[str, Any]


class EvidenceExportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    name: str
    description: str | None
    export_type: str
    scope_definition: dict[str, Any]
    status: str
    manifest_checksum: str | None
    storage_key: str | None
    storage_bucket: str | None
    file_size_bytes: int | None
    requested_by_user_id: UUID
    generated_at: datetime | None
    completed_at: datetime | None
    expires_at: datetime | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class EvidenceExportItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    export_id: UUID
    evidence_record_id: UUID
    evidence_version_id: UUID
    manifest_sequence: int
    checksum_sha256: str
    manifest_metadata: dict[str, Any] | None
    created_at: datetime


class EvidenceExportVerifyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    export_id: UUID
    manifest_checksum: str
    all_items_passed: bool
    item_results: list[dict]
    verified_at: str
