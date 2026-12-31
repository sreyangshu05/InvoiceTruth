"""Create documents table (foundational document identity record).

Revision ID: 0008_documents
Revises: 0007_identity_bootstrap_audit
Create Date: 2026-12-03

P06-003 — Document Metadata Model & Database Schema

Creates the documents table with all identity constraints, check constraints,
and indexes. Depends on the 0007_identity_bootstrap_audit migration.

No plaintext document binaries are stored in the database; only metadata and
storage references. Original document bytes are stored in object storage.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0008_documents"
down_revision: str | None = "0007_identity_bootstrap_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the documents table with constraints and indexes."""
    op.create_table(
        "documents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal document identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "uploader_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who uploaded the document",
        ),
        sa.Column(
            "original_filename",
            sa.String(length=512),
            nullable=False,
            comment="Original file name as submitted (sanitized server-side)",
        ),
        sa.Column(
            "storage_key",
            sa.String(length=1024),
            nullable=False,
            comment="Server-generated object storage key",
        ),
        sa.Column(
            "storage_bucket",
            sa.String(length=255),
            nullable=False,
            comment="Object storage bucket name",
        ),
        sa.Column(
            "content_type",
            sa.String(length=128),
            nullable=False,
            comment="Server-validated MIME type",
        ),
        sa.Column(
            "file_size_bytes",
            sa.BigInteger(),
            nullable=False,
            comment="File size in bytes",
        ),
        sa.Column(
            "checksum_sha256",
            sa.String(length=64),
            nullable=False,
            comment="SHA-256 checksum of original file bytes",
        ),
        sa.Column(
            "category",
            sa.String(length=64),
            nullable=True,
            comment="Document category (supplier_invoice, purchase_order, etc.)",
        ),
        sa.Column(
            "lifecycle_status",
            sa.String(length=32),
            nullable=False,
            server_default="pending_upload",
            comment="Document lifecycle state",
        ),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            nullable=True,
            comment="Document processing (OCR/classification) status",
        ),
        sa.Column(
            "review_status",
            sa.String(length=32),
            nullable=True,
            comment="Document review status",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Soft-deletion flag",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft-deletion timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Document creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last metadata update timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_documents"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_documents_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploader_user_id"],
            ["users.id"],
            name="fk_documents_uploader",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "lifecycle_status IN ('pending_upload', 'uploading', 'uploaded', "
            "'upload_failed', 'processing', 'processing_failed', 'ready', "
            "'archived', 'deleted')",
            name="ck_documents_lifecycle_status",
        ),
        sa.CheckConstraint(
            "processing_status IS NULL OR processing_status IN "
            "('pending', 'processing', 'completed', 'failed')",
            name="ck_documents_processing_status",
        ),
        sa.CheckConstraint(
            "review_status IS NULL OR review_status IN "
            "('unreviewed', 'in_review', 'reviewed', 'review_required')",
            name="ck_documents_review_status",
        ),
        sa.CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_documents_file_size_non_negative",
        ),
        comment=(
            "Foundational document identity record. One document belongs to "
            "exactly one organization. Original file bytes are stored in "
            "object storage; this table holds metadata only."
        ),
    )

    op.create_index("ix_documents_organization_id", "documents", ["organization_id"], unique=False)
    op.create_index(
        "ix_documents_lifecycle_status", "documents", ["lifecycle_status"], unique=False
    )
    op.create_index("ix_documents_checksum_sha256", "documents", ["checksum_sha256"], unique=False)
    op.create_index("ix_documents_created_at", "documents", ["created_at"], unique=False)
    op.create_index(
        "ix_documents_organization_storage_key_uniq",
        "documents",
        ["organization_id", "storage_key"],
        unique=True,
        postgresql_where=sa.text("is_deleted = FALSE"),
    )


def downgrade() -> None:
    """Drop the documents table.

    DESTRUCTIVE: only safe before any document data exists. After data exists,
    use a forward-fix migration instead of reversing this change.
    """
    op.drop_index("ix_documents_organization_storage_key_uniq", table_name="documents")
    op.drop_index("ix_documents_created_at", table_name="documents")
    op.drop_index("ix_documents_checksum_sha256", table_name="documents")
    op.drop_index("ix_documents_lifecycle_status", table_name="documents")
    op.drop_index("ix_documents_organization_id", table_name="documents")
    op.drop_index("ix_documents_is_deleted", table_name="documents")
    op.drop_table("documents")
