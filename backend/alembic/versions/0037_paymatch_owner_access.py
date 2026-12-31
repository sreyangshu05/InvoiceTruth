"""Grant existing organization owners PayMatch workspace access.

Revision ID: 0037
Revises: 0036
Create Date: 2026-12-23
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

_PAYMATCH_OWNER_PERMISSIONS = (
    "financial.read",
    "financial.adjust",
    "payment.manage",
    "approval.decide",
    "reconciliation.decide",
    "discrepancy.resolve",
)


def upgrade() -> None:
    permissions = ", ".join(f"('{permission}')" for permission in _PAYMATCH_OWNER_PERMISSIONS)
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
            permissions=list(_PAYMATCH_OWNER_PERMISSIONS)
        )
    )
