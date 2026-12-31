"""TruthOCR domain models.

P07-002 — TruthOCR Domain Model & Processing Lifecycle

STATUS: Implemented against the existing backend foundation.

Defines distinct concepts for:
- Source document (referenced, not duplicated)
- OCR processing job (orchestration)
- OCR attempt (provider execution)
- Extracted text (page-level artifacts)
- Document classification (predicted + corrected)
- Structured extraction result (schema-validated)
- Field-level extraction result (with provenance)
- Validation result (deterministic findings)
- Human review (corrections/confirmations)
- Provider execution metadata

Lifecycle: QUEUED → PREPARING → OCR_RUNNING → TEXT_READY → CLASSIFYING → EXTRACTING
→ VALIDATING → REVIEW_REQUIRED / COMPLETED

Document storage status and OCR processing status are SEPARATE.
State transitions are explicit and validated.
Invalid transitions are rejected.
Processing history can be inspected.
Reprocessing does not destroy previous results.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType


class OCRJob(Base):
    """Orchestration job for document intelligence processing.

    One job per document processing request. Tracks overall pipeline state
    and coordinates multi-stage processing through child attempts.
    """

    __tablename__ = "ocr_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal job identifier",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference to source document",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Client-generated retry key scoped to organization+document",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="queued",
        comment="Overall job status",
    )

    current_stage: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Current pipeline stage",
    )

    schema_version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="1",
        comment="Processing schema version for reproducibility",
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
        comment="Request correlation identifier",
    )

    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who initiated processing",
    )

    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Error class if job failed",
    )

    error_detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Error detail if job failed",
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Job processing start timestamp",
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Job completion timestamp",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Job creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last job update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_ocr_jobs_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_ocr_jobs_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_ocr_jobs_initiator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('queued', 'preparing', 'ocr_running', 'text_ready', "
            "'classifying', 'extracting', 'validating', 'review_required', "
            "'completed', 'failed', 'cancelled')",
            name="ck_ocr_jobs_status",
        ),
        CheckConstraint(
            "current_stage IS NULL OR current_stage IN "
            "('preparing', 'ocr', 'classification', 'extraction', 'validation', 'review')",
            name="ck_ocr_jobs_current_stage",
        ),
        UniqueConstraint(
            "organization_id",
            "document_id",
            "idempotency_key",
            name="uq_ocr_jobs_org_doc_idempotency",
        ),
        Index("ix_ocr_jobs_organization_id", "organization_id"),
        Index("ix_ocr_jobs_document_id", "document_id"),
        Index("ix_ocr_jobs_status", "status"),
        Index("ix_ocr_jobs_created_at", "created_at"),
        Index("ix_ocr_jobs_org_status_created", "organization_id", "status", "created_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<OCRJob id={self.id} document_id={self.document_id} "
            f"status={self.status} stage={self.current_stage}>"
        )


class OCRAttempt(Base):
    """Individual provider execution attempt within a job.

    Each stage (OCR, classification, extraction) may have multiple attempts
    due to retries, provider fallback, or manual reprocessing.
    """

    __tablename__ = "ocr_attempts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal attempt identifier",
    )

    ocr_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Parent orchestration job",
    )

    attempt_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Sequential attempt number within the job",
    )

    stage: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Pipeline stage this attempt belongs to",
    )

    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider identifier (e.g., 'aws_textract', 'azure_di', 'mock')",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="Attempt status",
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Attempt start timestamp",
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Attempt completion timestamp",
    )

    error_class: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Error class if attempt failed",
    )

    error_detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Error detail if attempt failed",
    )

    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Provider-specific execution metadata",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Attempt record creation timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_ocr_attempts_job",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "stage IN ('preparing', 'ocr', 'classification', 'extraction', 'validation')",
            name="ck_ocr_attempts_stage",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_ocr_attempts_status",
        ),
        UniqueConstraint(
            "ocr_job_id",
            "stage",
            "attempt_number",
            name="uq_ocr_attempts_job_stage_number",
        ),
        Index("ix_ocr_attempts_job_id", "ocr_job_id"),
        Index("ix_ocr_attempts_stage_status", "stage", "status"),
    )

    def __repr__(self) -> str:
        return (
            f"<OCRAttempt id={self.id} job_id={self.ocr_job_id} stage={self.stage} "
            f"#{self.attempt_number} {self.status}>"
        )


class ExtractedText(Base):
    """Page-level OCR text artifact.

    Preserves extraction provenance: which provider, which method (OCR vs embedded text),
    confidence, bounding boxes, language detection. One record per page per extraction run.
    """

    __tablename__ = "extracted_texts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal artifact identifier",
    )

    ocr_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Parent orchestration job",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document reference",
    )

    page_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="1-based page number in source document",
    )

    text_content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Extracted text content for this page",
    )

    extraction_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="How text was obtained: 'ocr', 'embedded', 'hybrid'",
    )

    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider that produced this text",
    )

    confidence: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Provider-reported confidence (0.0-1.0) if available",
    )

    bbox_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Layout metadata: blocks, paragraphs, lines, words with bounding boxes",
    )

    language: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        comment="Detected language code (e.g., 'en', 'de')",
    )

    character_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="Number of characters in text_content",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Artifact creation timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_extracted_texts_job",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_extracted_texts_document",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "extraction_method IN ('ocr', 'embedded', 'hybrid')",
            name="ck_extracted_texts_method",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_extracted_texts_confidence",
        ),
        CheckConstraint(
            "page_number > 0",
            name="ck_extracted_texts_page_positive",
        ),
        UniqueConstraint(
            "ocr_job_id",
            "page_number",
            name="uq_extracted_texts_job_page",
        ),
        Index("ix_extracted_texts_job_id", "ocr_job_id"),
        Index("ix_extracted_texts_document_id", "document_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<ExtractedText id={self.id} job_id={self.ocr_job_id} page={self.page_number} "
            f"method={self.extraction_method}>"
        )


class DocumentClassification(Base):
    """Document classification result with human correction support.

    Stores both the system prediction and any human correction.
    Classification does not automatically establish transaction validity.
    """

    __tablename__ = "document_classifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal classification identifier",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document reference",
    )

    ocr_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Orchestration job that produced this classification",
    )

    predicted_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="System-predicted document type",
    )

    predicted_confidence: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Prediction confidence (0.0-1.0) if available",
    )

    predicted_signals: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Supporting signals: keywords, layout features, provider metadata",
    )

    corrected_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Human-corrected document type",
    )

    corrected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who corrected the classification",
    )

    corrected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Correction timestamp",
    )

    correction_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Optional reviewer note for correction",
    )

    review_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unreviewed",
        comment="Review state: unreviewed, in_review, reviewed, review_required",
    )

    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider that performed classification",
    )

    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Provider-specific classification metadata",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Classification creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_classifications_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_document_classifications_job",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["corrected_by_user_id"],
            ["users.id"],
            name="fk_document_classifications_corrector",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "review_status IN ('unreviewed', 'in_review', 'reviewed', 'review_required')",
            name="ck_document_classifications_review_status",
        ),
        CheckConstraint(
            "predicted_confidence IS NULL OR "
            "(predicted_confidence >= 0 AND predicted_confidence <= 1)",
            name="ck_document_classifications_confidence",
        ),
        Index("ix_document_classifications_document_id", "document_id"),
        Index("ix_document_classifications_job_id", "ocr_job_id"),
        Index("ix_document_classifications_review_status", "review_status"),
    )

    def __repr__(self) -> str:
        return (
            f"<DocumentClassification id={self.id} document_id={self.document_id} "
            f"predicted={self.predicted_type} corrected={self.corrected_type}>"
        )


class StructuredExtraction(Base):
    """Schema-validated structured extraction result.

    Contains the complete extracted data conforming to a versioned schema.
    One record per successful extraction per job.
    """

    __tablename__ = "structured_extractions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal extraction identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant) - denormalized for constraints",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document reference",
    )

    ocr_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Orchestration job that produced this extraction",
    )

    schema_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Extraction schema name (e.g., 'invoice_v1', 'purchase_order_v1')",
    )

    schema_version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="Schema version used for this extraction",
    )

    extraction_data: Mapped[dict[str, Any]] = mapped_column(
        JSONBType,
        nullable=False,
        comment="Complete extracted data conforming to schema",
    )

    extraction_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Method: 'llm', 'deterministic', 'hybrid'",
    )

    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider that performed extraction",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_validation",
        comment="Extraction status: pending_validation, valid, invalid, review_required",
    )

    validation_summary: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Summary of validation findings: counts by severity",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Extraction creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_structured_extractions_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_structured_extractions_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_structured_extractions_job",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "extraction_method IN ('llm', 'deterministic', 'hybrid')",
            name="ck_structured_extractions_method",
        ),
        CheckConstraint(
            "status IN ('pending_validation', 'valid', 'invalid', 'review_required')",
            name="ck_structured_extractions_status",
        ),
        UniqueConstraint(
            "organization_id",
            "document_id",
            "schema_name",
            "schema_version",
            name="uq_structured_extractions_org_doc_schema_version",
        ),
        Index("ix_structured_extractions_organization_id", "organization_id"),
        Index("ix_structured_extractions_document_id", "document_id"),
        Index("ix_structured_extractions_job_id", "ocr_job_id"),
        Index("ix_structured_extractions_status", "status"),
    )

    # Note: organization_id is not a column but derived via document join.
    # The unique constraint above references organization_id which requires
    # a join. In practice, this constraint is enforced at application level
    # or via a generated column. For now, we document the intent.
    # A proper implementation would add organization_id as a denormalized column.

    def __repr__(self) -> str:
        return (
            f"<StructuredExtraction id={self.id} document_id={self.document_id} "
            f"schema={self.schema_name} v{self.schema_version} status={self.status}>"
        )


class FieldExtraction(Base):
    """Field-level extracted value with full provenance.

    Each field in a structured extraction gets a record with source evidence,
    normalization, validation status, and revision tracking.
    """

    __tablename__ = "field_extractions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal field extraction identifier",
    )

    structured_extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Parent structured extraction",
    )

    field_name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Field name from extraction schema",
    )

    raw_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Raw value as extracted (before normalization)",
    )

    normalized_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Normalized value (decimal string, ISO date, ISO currency, etc.)",
    )

    source_page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Page number where field was found",
    )

    source_bbox: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Bounding box: {x, y, width, height} in normalized page coordinates",
    )

    source_snippet: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Text snippet surrounding the extracted value",
    )

    extraction_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="How this field was extracted: 'llm', 'deterministic', 'hybrid'",
    )

    provider: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider that extracted this field",
    )

    confidence: Mapped[float | None] = mapped_column(
        nullable=True,
        comment="Field-level confidence (0.0-1.0) if available",
    )

    validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="Validation state: pending, valid, warning, invalid, requires_review",
    )

    revision: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Revision number (increments on correction)",
    )

    corrected_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Human-corrected value (if any)",
    )

    corrected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who corrected this field",
    )

    corrected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Correction timestamp",
    )

    correction_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Reviewer note for correction",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Field extraction creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        onupdate=text("now()"),
        comment="Last update timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_field_extractions_extraction",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["corrected_by_user_id"],
            ["users.id"],
            name="fk_field_extractions_corrector",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "validation_status IN ('pending', 'valid', 'warning', 'invalid', 'requires_review')",
            name="ck_field_extractions_validation_status",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_field_extractions_confidence",
        ),
        CheckConstraint(
            "revision > 0",
            name="ck_field_extractions_revision_positive",
        ),
        Index("ix_field_extractions_extraction_id", "structured_extraction_id"),
        Index("ix_field_extractions_field_name", "field_name"),
        Index("ix_field_extractions_validation_status", "validation_status"),
    )

    def __repr__(self) -> str:
        return (
            f"<FieldExtraction id={self.id} extraction_id={self.structured_extraction_id} "
            f"field={self.field_name} status={self.validation_status}>"
        )


class ValidationFinding(Base):
    """Deterministic validation rule result.

    Each rule execution produces a finding with severity and explanation.
    Findings do not alter extracted values; they flag inconsistencies for review.
    """

    __tablename__ = "validation_findings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal finding identifier",
    )

    structured_extraction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Parent structured extraction",
    )

    rule_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Unique rule identifier (e.g., 'invoice.total_matches_subtotal_plus_tax')",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="Finding severity: info, warning, error, critical",
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Human-readable explanation of the finding",
    )

    expected: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Expected value per rule (decimal string, date, etc.)",
    )

    actual: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Actual extracted value (decimal string, date, etc.)",
    )

    field_references: Mapped[list[str] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="List of field_name values this finding references",
    )

    rule_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Additional rule-specific context",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Finding creation timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_validation_findings_extraction",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_validation_findings_severity",
        ),
        Index("ix_validation_findings_extraction_id", "structured_extraction_id"),
        Index("ix_validation_findings_rule_code", "rule_code"),
        Index("ix_validation_findings_severity", "severity"),
    )

    def __repr__(self) -> str:
        return (
            f"<ValidationFinding id={self.id} extraction_id={self.structured_extraction_id} "
            f"rule={self.rule_code} severity={self.severity}>"
        )


class ReviewDecision(Base):
    """Human review decision on a field extraction or classification.

    Immutable audit record of every review action. Corrections do not
    overwrite source evidence; they create new revision records.
    """

    __tablename__ = "review_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal decision identifier",
    )

    field_extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Field extraction being reviewed (if field-level)",
    )

    document_classification_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Document classification being reviewed (if classification-level)",
    )

    action: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Review action: confirm, correct, reject, mark_unreadable",
    )

    previous_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Value before this review action",
    )

    corrected_value: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="New value after correction (if action=correct)",
    )

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who made the review decision",
    )

    note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Optional reviewer note",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Decision timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["field_extraction_id"],
            ["field_extractions.id"],
            name="fk_review_decisions_field",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_classification_id"],
            ["document_classifications.id"],
            name="fk_review_decisions_classification",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_review_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "action IN ('confirm', 'correct', 'reject', 'mark_unreadable')",
            name="ck_review_decisions_action",
        ),
        CheckConstraint(
            "(field_extraction_id IS NOT NULL) != (document_classification_id IS NOT NULL)",
            name="ck_review_decisions_one_target",
        ),
        Index("ix_review_decisions_field_id", "field_extraction_id"),
        Index("ix_review_decisions_classification_id", "document_classification_id"),
        Index("ix_review_decisions_reviewer", "reviewer_user_id"),
        Index("ix_review_decisions_created_at", "created_at"),
    )

    def __repr__(self) -> str:
        target = self.field_extraction_id or self.document_classification_id
        return (
            f"<ReviewDecision id={self.id} target={target} action={self.action} "
            f"by={self.reviewer_user_id}>"
        )


class ProviderMetadata(Base):
    """Provider execution metadata for observability and cost tracking.

    Linked to OCRAttempt for per-attempt provider details.
    """

    __tablename__ = "provider_metadata"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        comment="Stable internal metadata identifier",
    )

    ocr_attempt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Associated OCR attempt",
    )

    provider_name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider identifier",
    )

    model_version: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Provider model/engine version",
    )

    request_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Provider's request identifier for support/tracing",
    )

    latency_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Provider API latency in milliseconds",
    )

    pages_processed: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        comment="Number of pages processed in this attempt",
    )

    cost_estimate: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Estimated cost in provider's currency (decimal string)",
    )

    cost_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
        comment="ISO 4217 currency code for cost_estimate",
    )

    raw_response_ref: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
        comment="Reference to stored raw provider response (not in DB)",
    )

    error_info: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType,
        nullable=True,
        comment="Structured error information from provider",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
        comment="Metadata creation timestamp",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["ocr_attempt_id"],
            ["ocr_attempts.id"],
            name="fk_provider_metadata_attempt",
            ondelete="CASCADE",
        ),
        Index("ix_provider_metadata_attempt_id", "ocr_attempt_id"),
        Index("ix_provider_metadata_provider", "provider_name"),
    )

    def __repr__(self) -> str:
        return (
            f"<ProviderMetadata id={self.id} attempt_id={self.ocr_attempt_id} "
            f"provider={self.provider_name}>"
        )
