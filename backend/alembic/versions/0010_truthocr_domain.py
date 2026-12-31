"""Create TruthOCR domain tables.

Revision ID: 0010_truthocr_domain
Revises: 0009_document_security_audit
Create Date: 2026-12-03

P07-003 — TruthOCR Database Schema & Migration Implementation

Creates core TruthOCR tables:
- ocr_jobs: Orchestration jobs for document intelligence processing
- ocr_attempts: Individual provider execution attempts
- extracted_texts: Page-level OCR text artifacts
- document_classifications: Document type predictions and corrections

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0010_truthocr_domain"
down_revision: str | None = "0009_document_security_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- ocr_jobs ---
    op.create_table(
        "ocr_jobs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal job identifier",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to source document",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "idempotency_key",
            sa.String(length=128),
            nullable=False,
            comment="Client-generated retry key scoped to organization+document",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="queued",
            comment="Overall job status",
        ),
        sa.Column(
            "current_stage",
            sa.String(length=32),
            nullable=True,
            comment="Current pipeline stage",
        ),
        sa.Column(
            "schema_version",
            sa.String(length=16),
            nullable=False,
            server_default="1",
            comment="Processing schema version for reproducibility",
        ),
        sa.Column(
            "correlation_id",
            sa.String(length=64),
            nullable=False,
            comment="Request correlation identifier",
        ),
        sa.Column(
            "initiated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who initiated processing",
        ),
        sa.Column(
            "error_class",
            sa.String(length=64),
            nullable=True,
            comment="Error class if job failed",
        ),
        sa.Column(
            "error_detail",
            sa.Text,
            nullable=True,
            comment="Error detail if job failed",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Job processing start timestamp",
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Job completion timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Job creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Last job update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ocr_jobs"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_ocr_jobs_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_ocr_jobs_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_ocr_jobs_initiator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'preparing', 'ocr_running', 'text_ready', "
            "'classifying', 'extracting', 'validating', 'review_required', "
            "'completed', 'failed', 'cancelled')",
            name="ck_ocr_jobs_status",
        ),
        sa.CheckConstraint(
            "current_stage IS NULL OR current_stage IN "
            "('preparing', 'ocr', 'classification', 'extraction', 'validation', 'review')",
            name="ck_ocr_jobs_current_stage",
        ),
        comment="Orchestration job for document intelligence processing",
    )

    op.create_index("ix_ocr_jobs_organization_id", "ocr_jobs", ["organization_id"], unique=False)
    op.create_index("ix_ocr_jobs_document_id", "ocr_jobs", ["document_id"], unique=False)
    op.create_index("ix_ocr_jobs_status", "ocr_jobs", ["status"], unique=False)
    op.create_index("ix_ocr_jobs_created_at", "ocr_jobs", ["created_at"], unique=False)
    op.create_index("ix_ocr_jobs_org_status_created", "ocr_jobs", ["organization_id", "status", "created_at"], unique=False)
    op.create_index(
        "uq_ocr_jobs_org_doc_idempotency",
        "ocr_jobs",
        ["organization_id", "document_id", "idempotency_key"],
        unique=True,
    )

    # --- ocr_attempts ---
    op.create_table(
        "ocr_attempts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal attempt identifier",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Parent orchestration job",
        ),
        sa.Column(
            "attempt_number",
            sa.Integer,
            nullable=False,
            comment="Sequential attempt number within the job",
        ),
        sa.Column(
            "stage",
            sa.String(length=32),
            nullable=False,
            comment="Pipeline stage this attempt belongs to",
        ),
        sa.Column(
            "provider",
            sa.String(length=64),
            nullable=False,
            comment="Provider identifier (e.g., 'aws_textract', 'azure_di', 'mock')",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
            comment="Attempt status",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Attempt start timestamp",
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Attempt completion timestamp",
        ),
        sa.Column(
            "error_class",
            sa.String(length=64),
            nullable=True,
            comment="Error class if attempt failed",
        ),
        sa.Column(
            "error_detail",
            sa.Text,
            nullable=True,
            comment="Error detail if attempt failed",
        ),
        sa.Column(
            "provider_metadata",
            postgresql.JSONB,
            nullable=True,
            comment="Provider-specific execution metadata",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Attempt record creation timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ocr_attempts"),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_ocr_attempts_job",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "stage IN ('preparing', 'ocr', 'classification', 'extraction', 'validation')",
            name="ck_ocr_attempts_stage",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
            name="ck_ocr_attempts_status",
        ),
        sa.UniqueConstraint(
            "ocr_job_id",
            "stage",
            "attempt_number",
            name="uq_ocr_attempts_job_stage_number",
        ),
        comment="Individual provider execution attempt within a job",
    )

    op.create_index("ix_ocr_attempts_job_id", "ocr_attempts", ["ocr_job_id"], unique=False)
    op.create_index("ix_ocr_attempts_stage_status", "ocr_attempts", ["stage", "status"], unique=False)

    # --- extracted_texts ---
    op.create_table(
        "extracted_texts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal artifact identifier",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Parent orchestration job",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source document reference",
        ),
        sa.Column(
            "page_number",
            sa.Integer,
            nullable=False,
            comment="1-based page number in source document",
        ),
        sa.Column(
            "text_content",
            sa.Text,
            nullable=False,
            comment="Extracted text content for this page",
        ),
        sa.Column(
            "extraction_method",
            sa.String(length=32),
            nullable=False,
            comment="How text was obtained: 'ocr', 'embedded', 'hybrid'",
        ),
        sa.Column(
            "provider",
            sa.String(length=64),
            nullable=False,
            comment="Provider that produced this text",
        ),
        sa.Column(
            "confidence",
            sa.Float,
            nullable=True,
            comment="Provider-reported confidence (0.0-1.0) if available",
        ),
        sa.Column(
            "bbox_data",
            postgresql.JSONB,
            nullable=True,
            comment="Layout metadata: blocks, paragraphs, lines, words with bounding boxes",
        ),
        sa.Column(
            "language",
            sa.String(length=16),
            nullable=True,
            comment="Detected language code (e.g., 'en', 'de')",
        ),
        sa.Column(
            "character_count",
            sa.Integer,
            nullable=False,
            server_default="0",
            comment="Number of characters in text_content",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Artifact creation timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_extracted_texts"),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_extracted_texts_job",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_extracted_texts_document",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "extraction_method IN ('ocr', 'embedded', 'hybrid')",
            name="ck_extracted_texts_method",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_extracted_texts_confidence",
        ),
        sa.CheckConstraint(
            "page_number > 0",
            name="ck_extracted_texts_page_positive",
        ),
        sa.UniqueConstraint(
            "ocr_job_id",
            "page_number",
            name="uq_extracted_texts_job_page",
        ),
        comment="Page-level OCR text artifact with provenance",
    )

    op.create_index("ix_extracted_texts_job_id", "extracted_texts", ["ocr_job_id"], unique=False)
    op.create_index("ix_extracted_texts_document_id", "extracted_texts", ["document_id"], unique=False)

    # --- document_classifications ---
    op.create_table(
        "document_classifications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal classification identifier",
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
            comment="Orchestration job that produced this classification",
        ),
        sa.Column(
            "predicted_type",
            sa.String(length=64),
            nullable=False,
            comment="System-predicted document type",
        ),
        sa.Column(
            "predicted_confidence",
            sa.Float,
            nullable=True,
            comment="Prediction confidence (0.0-1.0) if available",
        ),
        sa.Column(
            "predicted_signals",
            postgresql.JSONB,
            nullable=True,
            comment="Supporting signals: keywords, layout features, provider metadata",
        ),
        sa.Column(
            "corrected_type",
            sa.String(length=64),
            nullable=True,
            comment="Human-corrected document type",
        ),
        sa.Column(
            "corrected_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="User who corrected the classification",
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
            comment="Optional reviewer note for correction",
        ),
        sa.Column(
            "review_status",
            sa.String(length=32),
            nullable=False,
            server_default="unreviewed",
            comment="Review state: unreviewed, in_review, reviewed, review_required",
        ),
        sa.Column(
            "provider",
            sa.String(length=64),
            nullable=False,
            comment="Provider that performed classification",
        ),
        sa.Column(
            "provider_metadata",
            postgresql.JSONB,
            nullable=True,
            comment="Provider-specific classification metadata",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Classification creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="Last update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_classifications"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_classifications_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_document_classifications_job",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["corrected_by_user_id"],
            ["users.id"],
            name="fk_document_classifications_corrector",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "review_status IN ('unreviewed', 'in_review', 'reviewed', 'review_required')",
            name="ck_document_classifications_review_status",
        ),
        sa.CheckConstraint(
            "predicted_confidence IS NULL OR (predicted_confidence >= 0 AND predicted_confidence <= 1)",
            name="ck_document_classifications_confidence",
        ),
        comment="Document classification result with human correction support",
    )

    op.create_index("ix_document_classifications_document_id", "document_classifications", ["document_id"], unique=False)
    op.create_index("ix_document_classifications_job_id", "document_classifications", ["ocr_job_id"], unique=False)
    op.create_index("ix_document_classifications_review_status", "document_classifications", ["review_status"], unique=False)


def downgrade() -> None:
    """Drop TruthOCR domain tables.

    DESTRUCTIVE: Only safe before any TruthOCR data exists.
    """
    op.drop_index("ix_document_classifications_review_status", table_name="document_classifications")
    op.drop_index("ix_document_classifications_job_id", table_name="document_classifications")
    op.drop_index("ix_document_classifications_document_id", table_name="document_classifications")
    op.drop_table("document_classifications")

    op.drop_index("ix_extracted_texts_document_id", table_name="extracted_texts")
    op.drop_index("ix_extracted_texts_job_id", table_name="extracted_texts")
    op.drop_table("extracted_texts")

    op.drop_index("ix_ocr_attempts_stage_status", table_name="ocr_attempts")
    op.drop_index("ix_ocr_attempts_job_id", table_name="ocr_attempts")
    op.drop_table("ocr_attempts")

    op.drop_index("uq_ocr_jobs_org_doc_idempotency", table_name="ocr_jobs")
    op.drop_index("ix_ocr_jobs_org_status_created", table_name="ocr_jobs")
    op.drop_index("ix_ocr_jobs_created_at", table_name="ocr_jobs")
    op.drop_index("ix_ocr_jobs_status", table_name="ocr_jobs")
    op.drop_index("ix_ocr_jobs_document_id", table_name="ocr_jobs")
    op.drop_index("ix_ocr_jobs_organization_id", table_name="ocr_jobs")
    op.drop_table("ocr_jobs")