"""Prevent mutation of document audit history.

Revision ID: 0016_document_audit_append_only
Revises: 0015_owner_transfer_permission
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0016_document_audit_append_only"
down_revision: str | None = "0015_owner_transfer_permission"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION invoicetruth_reject_document_audit_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'document audit events are append-only';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_document_audit_append_only
        BEFORE UPDATE OR DELETE ON document_audit_events
        FOR EACH ROW EXECUTE FUNCTION invoicetruth_reject_document_audit_mutation()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_document_audit_append_only ON document_audit_events")
    op.execute("DROP FUNCTION IF EXISTS invoicetruth_reject_document_audit_mutation()")
