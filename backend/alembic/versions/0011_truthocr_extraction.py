"""Create TruthOCR extraction and review tables.

Revision ID: 0011_truthocr_extraction
Revises: 0010_truthocr_domain
Create Date: 2026-12-03

P07-003 — TruthOCR Database Schema & Migration Implementation

Creates TruthOCR extraction and review tables:
- structured_extractions: Schema-validated structured extraction results
- field_extractions: Field-level extracted values with provenance
- validation_findings: Deterministic validation rule results
- review_decisions: Human review corrections and confirmations
- provider_metadata: Provider execution metadata for observability

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0011_truthocr_extraction"
down_revision: str | None = "0010_truthocr_domain"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- structured_extractions ---
    op.create_table(
        "structured_extractions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal extraction identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant) - denormalized for constraints",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source document reference",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Orchestration job that produced this extraction",
        ),
        sa.Column(
            "schema_name",
            sa.String(length=64),
            nullable=False,
            comment="Extraction schema name (e.g., 'invoice_v1', 'purchase_order_v1')",
        ),
        sa.Column(
            "schema_version",
            sa.String(length=16),
            nullable=False,
            comment="Schema version used for this extraction",
        ),
        sa.Column(
            "extraction_data",
            postgresql.JSONB,
            nullable=False,
            comment="Complete extracted data conforming to schema",
        ),
        sa.Column(
            "extraction_method",
            sa.String(length=32),
            nullable=False,
            comment="Method: 'llm', 'deterministic', 'hybrid'",
        ),
        sa.Column(
            "provider",
            sa.String(length=64),
            nullable=False,
            comment="Provider that performed extraction",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending_validation",
            comment="Extraction status: pending_validation, valid, invalid, review_required",
        ),
        sa.Column(
            "validation_summary",
            postgresql.JSONB,
            nullable=True,
            comment="Summary of validation findings: counts by severity",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Extraction creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Last update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_structured_extractions"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_structured_extractions_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_structured_extractions_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_structured_extractions_job",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "extraction_method IN ('llm', 'deterministic', 'hybrid')",
            name="ck_structured_extractions_method",
        ),
        sa.CheckConstraint(
            "status IN ('pending_validation', 'valid', 'invalid', 'review_required')",
            name="ck_structured_extractions_status",
        ),
        sa.UniqueConstraint(
            "organization_id",
            "document_id",
            "schema_name",
            "schema_version",
            name="uq_structured_extractions_org_doc_schema_version",
        ),
        comment="Schema-validated structured extraction result",
    )

    op.create_index("ix_structured_extractions_organization_id", "structured_extractions", ["organization_id"], unique=False)
    op.create_index("ix_structured_extractions_document_id", "structured_extractions", ["document_id"], unique=False)
    op.create_index("ix_structured_extractions_job_id", "structured_extractions", ["ocr_job_id"], unique=False)
    op.create_index("ix_structured_extractions_status", "structured_extractions", ["status"], unique=False)

    # --- field_extractions ---
    op.create_table(
        "field_extractions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal field extraction identifier",
        ),
        sa.Column(
            "structured_extraction_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Parent structured extraction",
        ),
        sa.Column(
            "field_name",
            sa.String(length=128),
            nullable=False,
            comment="Field name from extraction schema",
        ),
        sa.Column(
            "raw_value",
            sa.Text,
            nullable=True,
            comment="Raw value as extracted (before normalization)",
        ),
        sa.Column(
            "normalized_value",
            sa.Text,
            nullable=True,
            comment="Normalized value (decimal string, ISO date, ISO currency, etc.)",
        ),
        sa.Column(
            "source_page",
            sa.Integer,
            nullable=True,
            comment="Page number where field was found",
        ),
        sa.Column(
            "source_bbox",
            postgresql.JSONB,
            nullable=True,
            comment="Bounding box: {x, y, width, height} in normalized page coordinates",
        ),
        sa.Column(
            "source_snippet",
            sa.Text,
            nullable=True,
            comment="Text snippet surrounding the extracted value",
        ),
        sa.Column(
            "extraction_method",
            sa.String(length=32),
            nullable=False,
            comment="How this field was extracted: 'llm', 'deterministic', 'hybrid'",
        ),
        sa.Column(
            "provider",
            sa.String(length=64),
            nullable=False,
            comment="Provider that extracted this field",
        ),
        sa.Column(
            "confidence",
            sa.Float,
            nullable=True,
            comment="Field-level confidence (0.0-1.0) if available",
        ),
        sa.Column(
            "validation_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
            comment="Validation state: pending, valid, warning, invalid, requires_review",
        ),
        sa.Column(
            "revision",
            sa.Integer,
            nullable=False,
            server_default="1",
            comment="Revision number (increments on correction)",
        ),
        sa.Column(
            "corrected_value",
            sa.Text,
            nullable=True,
            comment="Human-corrected value (if any)",
        ),
        sa.Column(
            "corrected_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="User who corrected this field",
        ),
        sa.Column(
            "corrected_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Correction timestamp",
        ),
        sa.Column(
            "correction_note",
            sa.Text,
            nullable=True,
            comment="Reviewer note for correction",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Field extraction creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Last update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_field_extractions"),
        sa.ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_field_extractions_extraction",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["corrected_by_user_id"],
            ["users.id"],
            name="fk_field_extractions_corrector",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "validation_status IN ('pending', 'valid', 'warning', 'invalid', 'requires_review')",
            name="ck_field_extractions_validation_status",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_field_extractions_confidence",
        ),
        sa.CheckConstraint(
            "revision > 0",
            name="ck_field_extractions_revision_positive",
        ),
        comment="Field-level extracted value with full provenance",
    )

    op.create_index("ix_field_extractions_extraction_id", "field_extractions", ["structured_extraction_id"], unique=False)
    op.create_index("ix_field_extractions_field_name", "field_extractions", ["field_name"], unique=False)
    op.create_index("ix_field_extractions_validation_status", "field_extractions", ["validation_status"], unique=False)

    # --- validation_findings ---
    op.create_table(
        "validation_findings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal finding identifier",
        ),
        sa.Column(
            "structured_extraction_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Parent structured extraction",
        ),
        sa.Column(
            "rule_code",
            sa.String(length=64),
            nullable=False,
            comment="Unique rule identifier (e.g., 'invoice.total_matches_subtotal_plus_tax')",
        ),
        sa.Column(
            "severity",
            sa.String(length=16),
            nullable=False,
            comment="Finding severity: info, warning, error, critical",
        ),
        sa.Column(
            "message",
            sa.Text,
            nullable=False,
            comment="Human-readable explanation of the finding",
        ),
        sa.Column(
            "expected",
            sa.Text,
            nullable=True,
            comment="Expected value per rule (decimal string, date, etc.)",
        ),
        sa.Column(
            "actual",
            sa.Text,
            nullable=True,
            comment="Actual extracted value (decimal string, date, etc.)",
        ),
        sa.Column(
            "field_references",
            postgresql.JSONB,
            nullable=True,
            comment="List of field_name values this finding references",
        ),
        sa.Column(
            "rule_metadata",
            postgresql.JSONB,
            nullable=True,
            comment="Additional rule-specific context",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Finding creation timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_validation_findings"),
        sa.ForeignKeyConstraint(
            ["structured_extraction_id"],
            ["structured_extractions.id"],
            name="fk_validation_findings_extraction",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_validation_findings_severity",
        ),
        comment="Deterministic validation rule result",
    )

    op.create_index("ix_validation_findings_extraction_id", "validation_findings", ["structured_extraction_id"], unique=False)
    op.create_index("ix_validation_findings_rule_code", "validation_findings", ["rule_code"], unique=False)
    op.create_index("ix_validation_findings_severity", "validation_findings", ["severity"], unique=False)

    # --- review_decisions ---
    op.create_table(
        "review_decisions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal decision identifier",
        ),
        sa.Column(
            "field_extraction_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Field extraction being reviewed (if field-level)",
        ),
        sa.Column(
            "document_classification_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Document classification being reviewed (if classification-level)",
        ),
        sa.Column(
            "action",
            sa.String(length=32),
            nullable=False,
            comment="Review action: confirm, correct, reject, mark_unreadable",
        ),
        sa.Column(
            "previous_value",
            sa.Text,
            nullable=True,
            comment="Value before this review action",
        ),
        sa.Column(
            "corrected_value",
            sa.Text,
            nullable=True,
            comment="New value after correction (if action=correct)",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who made the review decision",
        ),
        sa.Column(
            "note",
            sa.Text,
            nullable=True,
            comment="Optional reviewer note",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Decision timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_review_decisions"),
        sa.ForeignKeyConstraint(
            ["field_extraction_id"],
            ["field_extractions.id"],
            name="fk_review_decisions_field",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_classification_id"],
            ["document_classifications.id"],
            name="fk_review_decisions_classification",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_review_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "action IN ('confirm', 'correct', 'reject', 'mark_unreadable')",
            name="ck_review_decisions_action",
        ),
        sa.CheckConstraint(
            "(field_extraction_id IS NOT NULL) != (document_classification_id IS NOT NULL)",
            name="ck_review_decisions_one_target",
        ),
        comment="Human review decision on a field extraction or classification",
    )

    op.create_index("ix_review_decisions_field_id", "review_decisions", ["field_extraction_id"], unique=False)
    op.create_index("ix_review_decisions_classification_id", "review_decisions", ["document_classification_id"], unique=False)
    op.create_index("ix_review_decisions_reviewer", "review_decisions", ["reviewer_user_id"], unique=False)
    op.create_index("ix_review_decisions_created_at", "review_decisions", ["created_at"], unique=False)

    # --- provider_metadata ---
    op.create_table(
        "provider_metadata",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal metadata identifier",
        ),
        sa.Column(
            "ocr_attempt_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Associated OCR attempt",
        ),
        sa.Column(
            "provider_name",
            sa.String(length=64),
            nullable=False,
            comment="Provider identifier",
        ),
        sa.Column(
            "model_version",
            sa.String(length=64),
            nullable=True,
            comment="Provider model/engine version",
        ),
        sa.Column(
            "request_id",
            sa.String(length=128),
            nullable=True,
            comment="Provider's request identifier for support/tracing",
        ),
        sa.Column(
            "latency_ms",
            sa.Integer,
            nullable=True,
            comment="Provider API latency in milliseconds",
        ),
        sa.Column(
            "pages_processed",
            sa.Integer,
            nullable=True,
            comment="Number of pages processed in this attempt",
        ),
        sa.Column(
            "cost_estimate",
            sa.String(length=32),
            nullable=True,
            comment="Estimated cost in provider's currency (decimal string)",
        ),
        sa.Column(
            "cost_currency",
            sa.String(length=3),
            nullable=True,
            comment="ISO 4217 currency code for cost_estimate",
        ),
        sa.Column(
            "raw_response_ref",
            sa.String(length=256),
            nullable=True,
            comment="Reference to stored raw provider response (not in DB)",
        ),
        sa.Column(
            "error_info",
            postgresql.JSONB,
            nullable=True,
            comment="Structured error information from provider",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Metadata creation timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_provider_metadata"),
        sa.ForeignKeyConstraint(
            ["ocr_attempt_id"],
            ["ocr_attempts.id"],
            name="fk_provider_metadata_attempt",
            ondelete="CASCADE",
        ),
        comment="Provider execution metadata for observability and cost tracking",
    )

    op.create_index("ix_provider_metadata_attempt_id", "provider_metadata", ["ocr_attempt_id"], unique=False)
    op.create_index("ix_provider_metadata_provider", "provider_metadata", ["provider_name"], unique=False)


def downgrade() -> None:
    """Drop TruthOCR extraction and review tables.

    DESTRUCTIVE: Only safe before any TruthOCR data exists.
    """
    op.drop_index("ix_provider_metadata_provider", table_name="provider_metadata")
    op.drop_index("ix_provider_metadata_attempt_id", table_name="provider_metadata")
    op.drop_table("provider_metadata")

    op.drop_index("ix_review_decisions_created_at", table_name="review_decisions")
    op.drop_index("ix_review_decisions_reviewer", table_name="review_decisions")
    op.drop_index("ix_review_decisions_classification_id", table_name="review_decisions")
    op.drop_index("ix_review_decisions_field_id", table_name="review_decisions")
    op.drop_table("review_decisions")

    op.drop_index("ix_validation_findings_severity", table_name="validation_findings")
    op.drop_index("ix_validation_findings_rule_code", table_name="validation_findings")
    op.drop_index("ix_validation_findings_extraction_id", table_name="validation_findings")
    op.drop_table("validation_findings")

    op.drop_index("ix_field_extractions_validation_status", table_name="field_extractions")
    op.drop_index("ix_field_extractions_field_name", table_name="field_extractions")
    op.drop_index("ix_field_extractions_extraction_id", table_name="field_extractions")
    op.drop_table("field_extractions")

    op.drop_index("ix_structured_extractions_status", table_name="structured_extractions")
    op.drop_index("ix_structured_extractions_job_id", table_name="structured_extractions")
    op.drop_index("ix_structured_extractions_document_id", table_name="structured_extractions")
    op.drop_index("ix_structured_extractions_organization_id", table_name="structured_extractions")
    op.drop_table("structured_extractions")