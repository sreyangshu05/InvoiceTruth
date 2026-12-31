"""Ensure evidence versions have the parent column used by the model.

Revision ID: 0039
Revises: 0038
Create Date: 2026-12-23
"""
from __future__ import annotations

from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE evidence_versions "
        "ADD COLUMN IF NOT EXISTS parent_version_id UUID NULL"
    )


def downgrade() -> None:
    pass
