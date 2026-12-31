"""Add fail-closed security scan state and document audit history.

Revision ID: 0009_document_security_audit
Revises: 0008_documents
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_document_security_audit"
down_revision: str | None = "0008_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_documents_org_created", "documents", ["organization_id", "created_at", "id"]
    )
    op.add_column("documents", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.create_index(
        "ix_documents_org_idempotency_uniq",
        "documents",
        ["organization_id", "idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.add_column(
        "documents",
        sa.Column(
            "security_scan_status",
            sa.String(length=24),
            server_default="quarantined",
            nullable=False,
            comment="Unscanned document bytes are unavailable pending a security scan",
        ),
    )
    op.create_check_constraint(
        "ck_documents_security_scan_status",
        "documents",
        "security_scan_status IN ('quarantined', 'clean', 'rejected', 'unavailable')",
    )
    op.create_table(
        "document_audit_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_document_audit_events"),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_document_audit_events_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_document_audit_events_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_document_audit_events_actor",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "event_type IN ('document.uploaded', 'document.metadata.updated', "
            "'document.archived', 'document.restored', 'document.deleted', "
            "'document.downloaded', 'document.version.created', "
            "'document.scan.completed', 'document.scan.rejected', "
            "'document.lifecycle.transitioned', 'ocr.job.transitioned', "
            "'ocr.job.reprocess_triggered', 'classification.corrected', "
            "'classification.confirmed', 'classification.rejected', "
            "'classification.review_started', 'extraction.field.corrected', "
            "'extraction.field.confirmed', 'extraction.field.marked_unreadable', "
            "'extraction.field.rejected', 'document.review.started', "
            "'document.review.assigned', 'document.review.completed')",
            name="ck_document_audit_event_type",
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_document_audit_outcome",
        ),
    )
    op.create_index(
        "ix_document_audit_events_org_time",
        "document_audit_events",
        ["organization_id", "occurred_at"],
    )
    op.create_index(
        "ix_document_audit_events_document_time",
        "document_audit_events",
        ["document_id", "occurred_at"],
    )
    op.create_index(
        "ix_document_audit_events_correlation_id",
        "document_audit_events",
        ["correlation_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_org_idempotency_uniq", table_name="documents")
    op.drop_column("documents", "idempotency_key")
    op.drop_index("ix_documents_org_created", table_name="documents")
    op.drop_index("ix_document_audit_events_correlation_id", table_name="document_audit_events")
    op.drop_index("ix_document_audit_events_document_time", table_name="document_audit_events")
    op.drop_index("ix_document_audit_events_org_time", table_name="document_audit_events")
    op.drop_table("document_audit_events")
    op.drop_constraint("ck_documents_security_scan_status", "documents", type_="check")
    op.drop_column("documents", "security_scan_status")
