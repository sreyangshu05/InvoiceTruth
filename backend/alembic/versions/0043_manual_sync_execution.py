"""Allow manually triggered sync executions without a scheduled job.

Revision ID: 0043
Revises: 0042
"""
from __future__ import annotations

from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("sync_executions", "job_id", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM sync_executions WHERE job_id IS NULL")
    op.alter_column("sync_executions", "job_id", nullable=False)
