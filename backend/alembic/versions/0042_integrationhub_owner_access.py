"""Grant existing organization owners IntegrationHub access.

Revision ID: 0042
Revises: 0041
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

_INTEGRATIONHUB_OWNER_PERMISSIONS = ("integration.read", "integration.manage")


def upgrade() -> None:
    permissions = ", ".join(f"('{permission}')" for permission in _INTEGRATIONHUB_OWNER_PERMISSIONS)
    op.execute(sa.text(
        """
        INSERT INTO role_permissions (role_id, permission)
        SELECT roles.id, permissions.permission
        FROM roles
        CROSS JOIN (VALUES """ + permissions + """) AS permissions(permission)
        WHERE roles.name = 'owner' AND roles.is_deleted = false
        ON CONFLICT (role_id, permission) DO NOTHING
        """
    ))


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM role_permissions WHERE permission IN :permissions AND role_id IN (SELECT id FROM roles WHERE name = 'owner')")
        .bindparams(sa.bindparam("permissions", expanding=True))
        .params(permissions=list(_INTEGRATIONHUB_OWNER_PERMISSIONS))
    )
