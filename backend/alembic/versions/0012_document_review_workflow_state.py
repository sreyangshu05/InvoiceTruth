"""Persist document-level review assignment and decision.

Revision ID: 0012_document_review_state
Revises: 0011_truthocr_extraction
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012_document_review_state"
down_revision: str | None = "0011_truthocr_extraction"
branch_labels: str | Sequence[str] | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("review_assigned_to_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("documents", sa.Column("review_note", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_documents_review_assignee",
        "documents",
        "users",
        ["review_assigned_to_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_documents_reviewed_by",
        "documents",
        "users",
        ["reviewed_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("ck_documents_review_status", "documents", type_="check")
    op.create_check_constraint(
        "ck_documents_review_status",
        "documents",
        "review_status IS NULL OR review_status IN "
        "('unreviewed', 'in_review', 'reviewed', 'review_required', 'approved', 'rejected')",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE documents SET review_status = 'reviewed' WHERE review_status = 'approved'"
    )
    op.execute(
        "UPDATE documents SET review_status = 'review_required' WHERE review_status = 'rejected'"
    )
    op.drop_constraint("ck_documents_review_status", "documents", type_="check")
    op.create_check_constraint(
        "ck_documents_review_status",
        "documents",
        "review_status IS NULL OR review_status IN "
        "('unreviewed', 'in_review', 'reviewed', 'review_required')",
    )
    op.drop_constraint("fk_documents_reviewed_by", "documents", type_="foreignkey")
    op.drop_constraint("fk_documents_review_assignee", "documents", type_="foreignkey")
    op.drop_column("documents", "review_note")
    op.drop_column("documents", "reviewed_at")
    op.drop_column("documents", "reviewed_by_user_id")
    op.drop_column("documents", "review_assigned_to_user_id")
