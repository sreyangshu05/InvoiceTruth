"""Merge the document-access and workflow migration heads.

Revision ID: 0036
Revises: 0035, 0023_workflowflow
Create Date: 2026-12-22
"""
from __future__ import annotations

revision = "0036"
down_revision = ("0035", "0023_workflowflow")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
