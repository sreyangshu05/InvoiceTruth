"""Store transaction level match metadata used by the PayMatch API.

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "bank_transactions",
        sa.Column("match_confidence", sa.Numeric(precision=3, scale=2), nullable=True),
    )
    op.add_column(
        "bank_transactions",
        sa.Column("match_method", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("bank_transactions", "match_method")
    op.drop_column("bank_transactions", "match_confidence")
