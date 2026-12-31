"""Add immutable document versions and duplicate review decisions.

Revision ID: 0040
Revises: 0039
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("deleted_from_lifecycle_status", sa.String(length=32), nullable=True),
    )
    op.create_table(
        "document_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("uploader_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("original_filename", sa.String(length=512), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), nullable=False),
        sa.Column("storage_bucket", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("security_scan_status", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_document_versions"),
        sa.UniqueConstraint("document_id", "version_number", name="uq_document_versions_number"),
        sa.UniqueConstraint(
            "organization_id", "idempotency_key", name="uq_document_versions_idempotency"
        ),
        sa.CheckConstraint("version_number >= 1", name="ck_document_versions_number_positive"),
    )
    op.create_index(
        "ix_document_versions_org_document", "document_versions", ["organization_id", "document_id"]
    )
    op.execute(
        "INSERT INTO document_versions "
        "(organization_id, document_id, version_number, idempotency_key, uploader_user_id, original_filename, "
        "storage_key, storage_bucket, content_type, file_size_bytes, checksum_sha256, security_scan_status) "
        "SELECT organization_id, id, 1, NULL, uploader_user_id, original_filename, storage_key, "
        "storage_bucket, content_type, file_size_bytes, checksum_sha256, security_scan_status "
        "FROM documents WHERE is_deleted = FALSE"
    )
    op.create_table(
        "document_duplicate_reviews",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
        sa.Column("decision", sa.String(length=24), nullable=True),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_document_duplicate_reviews"),
        sa.UniqueConstraint(
            "document_id", "candidate_document_id", name="uq_document_duplicate_review_pair"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'reviewed') AND "
            "(decision IS NULL OR decision IN ('duplicate', 'distinct'))",
            name="ck_document_duplicate_review_state",
        ),
    )
    op.create_index(
        "ix_document_duplicate_reviews_org_status",
        "document_duplicate_reviews",
        ["organization_id", "status"],
    )
    op.execute(
        "INSERT INTO document_duplicate_reviews "
        "(organization_id, document_id, candidate_document_id, status) "
        "SELECT newer.organization_id, newer.id, older.id, 'pending' "
        "FROM documents AS newer JOIN documents AS older "
        "ON older.organization_id = newer.organization_id "
        "AND older.checksum_sha256 = newer.checksum_sha256 "
        "AND (older.created_at < newer.created_at OR "
        "(older.created_at = newer.created_at AND older.id < newer.id)) "
        "WHERE newer.is_deleted = FALSE AND older.is_deleted = FALSE "
        "ON CONFLICT (document_id, candidate_document_id) DO NOTHING"
    )
    tenant_predicate = "organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"
    for table in ("document_versions", "document_duplicate_reviews"):
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(
            f'''CREATE POLICY "it_tenant_isolation_{table}" ON "{table}"
                USING ({tenant_predicate}) WITH CHECK ({tenant_predicate})'''
        )


def downgrade() -> None:
    for table in ("document_duplicate_reviews", "document_versions"):
        op.execute(f'DROP POLICY IF EXISTS "it_tenant_isolation_{table}" ON "{table}"')
        op.execute(f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY')
    op.drop_index(
        "ix_document_duplicate_reviews_org_status", table_name="document_duplicate_reviews"
    )
    op.drop_table("document_duplicate_reviews")
    op.drop_index("ix_document_versions_org_document", table_name="document_versions")
    op.drop_table("document_versions")
    op.drop_column("documents", "deleted_from_lifecycle_status")
