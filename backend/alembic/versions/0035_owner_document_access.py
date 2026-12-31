"""Grant document workspace access to organization owners.

Revision ID: 0035
Revises: 0034
Create Date: 2026-12-22
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

_DOCUMENT_PERMISSIONS = (
    "document.upload",
    "document.read",
    "document.manage",
    "document.ocr",
    "evidence.read",
    "extraction.correct",
    "payments.dashboard.view",
    "reconciliation.run",
    "discrepancy.investigate",
)


def upgrade() -> None:
    permissions = ", ".join(f"('{permission}')" for permission in _DOCUMENT_PERMISSIONS)
    op.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission)
            SELECT roles.id, permissions.permission
            FROM roles
            CROSS JOIN (VALUES """ + permissions + """) AS permissions(permission)
            WHERE roles.name = 'owner'
              AND roles.is_deleted = false
            ON CONFLICT (role_id, permission) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission IN :permissions "
            "AND role_id IN (SELECT id FROM roles WHERE name = 'owner')"
        ).bindparams(sa.bindparam("permissions", expanding=True)).params(
            permissions=list(_DOCUMENT_PERMISSIONS)
        )
    )
