"""Document validation schemas.

P06-005 — Secure Upload API & Document Ingestion Service

STATUS: Implemented against the existing backend foundation.

Security notes:
- Filenames are sanitized server-side; client-supplied filenames are never
  trusted for storage paths.
- MIME types are server-validated against file signatures; client-declared
  types are not trusted.
- File sizes are validated against approved limits.
- Checksums are validated as SHA-256 hex strings.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentUploadRequest(BaseModel):
    """Schema for creating a document upload.

    Used during document upload to provide metadata about the file being
    uploaded. All fields are validated server-side; client-supplied values
    are never trusted for storage path generation.
    """

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
    )

    original_filename: str = Field(
        ...,
        min_length=1,
        max_length=512,
        description="Original file name as submitted by the user",
        examples=["supplier_invoice_2026_01.pdf"],
    )
    content_type: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="MIME type of the file as declared by the client",
        examples=["application/pdf", "image/jpeg"],
    )
    file_size_bytes: int | None = Field(
        default=None,
        ge=0,
        description="File size in bytes",
        examples=[1024, 51200],
    )
    checksum_sha256: str | None = Field(
        default=None,
        min_length=64,
        max_length=64,
        description="SHA-256 checksum of the file contents",
        examples=["a" * 64],
    )
    category: str | None = Field(
        default=None,
        max_length=64,
        description="Document category (supplier_invoice, purchase_order, etc.)",
        examples=["supplier_invoice", "purchase_order", "delivery_record"],
    )

    @field_validator("original_filename")
    @classmethod
    def validate_filename(cls, v: str) -> str:
        """Normalize and validate the original filename.

        Ensures the filename does not contain path separators or null bytes
        that could be used for path traversal attacks.
        """
        v = v.strip()
        if not v:
            raise ValueError("Filename must not be empty")
        if "/" in v or "\\" in v or "\0" in v:
            raise ValueError("Filename must not contain path separators or null bytes")
        return v

    @field_validator("checksum_sha256")
    @classmethod
    def validate_checksum(cls, v: str | None) -> str | None:
        """Validate the SHA-256 checksum format."""
        if v is None:
            return None
        v = v.strip().lower()
        if len(v) != 64:
            raise ValueError("Checksum must be a 64-character hex string")
        try:
            int(v, 16)
        except ValueError as exc:
            raise ValueError("Checksum must be a valid hex string") from exc
        return v

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        allowed = {
            "supplier_invoice",
            "purchase_order",
            "delivery_record",
            "bank_statement",
            "payment_receipt",
            "other",
        }
        if value is not None and value not in allowed:
            raise ValueError("Unsupported document category")
        return value


class DocumentUploadResponse(BaseModel):
    """Response schema for document upload."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Stable internal document identifier")
    organization_id: UUID = Field(..., description="Owning organization identifier")
    uploader_user_id: UUID = Field(..., description="User who uploaded the document")
    original_filename: str = Field(..., description="Original file name")
    security_scan_status: str = Field(..., description="Security scan gate status")
    content_type: str = Field(..., description="Server-validated MIME type")
    file_size_bytes: int = Field(..., description="File size in bytes")
    checksum_sha256: str = Field(..., description="SHA-256 checksum")
    category: str | None = Field(default=None, description="Document category")
    lifecycle_status: str = Field(..., description="Document lifecycle state")
    processing_status: str | None = Field(default=None, description="Processing status")
    review_status: str | None = Field(default=None, description="Review status")
    created_at: datetime = Field(..., description="Document creation timestamp")


class DocumentMetadataUpdate(BaseModel):
    """User-editable metadata; immutable identity fields are absent."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    category: str | None = Field(default=None, max_length=64)

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        allowed = {
            "supplier_invoice",
            "purchase_order",
            "delivery_record",
            "bank_statement",
            "payment_receipt",
            "other",
        }
        if value is not None and value not in allowed:
            raise ValueError("Unsupported document category")
        return value


class DocumentListResponse(BaseModel):
    items: list[DocumentUploadResponse]
    total: int
    limit: int
    offset: int


class DocumentAuditEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_type: str
    outcome: str
    actor_user_id: UUID | None
    correlation_id: str
    reason_code: str | None
    occurred_at: datetime
