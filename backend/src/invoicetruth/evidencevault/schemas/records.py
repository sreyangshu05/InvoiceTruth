"""EvidenceVault Record schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceRecordCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_module: str = Field(
        pattern="^(documenthub|truthocr|entitylink|purchaseverify|deliveryproof|paymatch|discrepancyiq|workflowflow|external)$"
    )
    source_entity_type: str = Field(min_length=1, max_length=64)
    source_entity_id: UUID
    document_id: UUID | None = None
    evidence_type: str = Field(
        default="document",
        pattern="^(document|extraction|transaction|communication|system_record|other)$",
    )
    category: str = Field(
        pattern="^(financial_document|procurement_record|delivery_evidence|payment_evidence|banking_record|identity_evidence|approval_record|investigation_record|communication_record|system_generated_record|other)$"
    )
    title: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=2000)
    financial_period: str | None = Field(default=None, max_length=32)
    related_transaction_id: UUID | None = None
    related_entity_type: str | None = Field(default=None, max_length=64)
    related_entity_id: UUID | None = None


class EvidenceRecordUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(
        default=None,
        pattern="^(financial_document|procurement_record|delivery_evidence|payment_evidence|banking_record|identity_evidence|approval_record|investigation_record|communication_record|system_generated_record|other)$",
    )
    status: str | None = Field(
        default=None,
        pattern="^(registered|available|processing|verified|restricted|under_legal_hold|archived|expired|quarantined|unavailable)$",
    )


class EvidenceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    source_module: str
    source_entity_type: str
    source_entity_id: UUID
    document_id: UUID | None
    evidence_type: str
    category: str
    status: str
    title: str | None
    description: str | None
    financial_period: str | None
    related_transaction_id: UUID | None
    related_entity_type: str | None
    related_entity_id: UUID | None
    current_version_number: int
    registered_by_user_id: UUID
    registered_at: datetime
    created_at: datetime
    updated_at: datetime


class EvidenceVersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID
    version_type: str = Field(
        default="revised",
        pattern="^(original|revised|ocr_derivative|normalized_file|preview|redacted_copy|exported_copy|corrected_metadata)$",
    )
    change_summary: str | None = Field(default=None, max_length=1000)
    change_reason: str | None = Field(default=None, max_length=256)


class EvidenceVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    evidence_record_id: UUID
    version_number: int
    version_type: str
    document_id: UUID
    parent_version_id: UUID | None
    checksum_sha256: str
    change_summary: str | None
    change_reason: str | None
    file_size_bytes: int | None
    mime_type: str | None
    registered_by_user_id: UUID
    registered_at: datetime


class EvidenceReferenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_module: str = Field(
        pattern="^(documenthub|truthocr|entitylink|purchaseverify|deliveryproof|paymatch|discrepancyiq|workflowflow|external)$"
    )
    source_entity_type: str = Field(min_length=1, max_length=64)
    source_entity_id: UUID
    reference_key: str = Field(min_length=1, max_length=128)
    reference_metadata: dict | None = None


class EvidenceReferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    evidence_record_id: UUID
    source_module: str
    source_entity_type: str
    source_entity_id: UUID
    reference_key: str
    reference_metadata: dict | None
    created_by_user_id: UUID
    created_at: datetime
