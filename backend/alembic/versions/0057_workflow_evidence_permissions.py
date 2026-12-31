"""Grant missing WorkflowFlow & EvidenceVault permissions to existing owner roles.

Revision ID: 0057
Revises: 0056
"""

from __future__ import annotations

from uuid import uuid4

import sqlalchemy as sa
from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None

MISSING_PERMISSIONS = (
    "workflow.read",
    "workflow.manage",
    "workflow.execute",
    "approval.read",
    "evidence.register",
    "evidence.export",
    "audit.manage",
)


def upgrade() -> None:
    bind = op.get_bind()
    roles = bind.execute(sa.text("SELECT id FROM roles WHERE name = 'owner'")).fetchall()
    for (role_id,) in roles:
        for permission in MISSING_PERMISSIONS:
            exists = bind.execute(
                sa.text(
                    "SELECT 1 FROM role_permissions WHERE role_id = :rid AND permission = :perm"
                ),
                {"rid": role_id, "perm": permission},
            ).first()
            if not exists:
                bind.execute(
                    sa.text(
                        "INSERT INTO role_permissions (id, role_id, permission) "
                        "VALUES (:id, :rid, :perm)"
                    ),
                    {"id": str(uuid4()), "rid": role_id, "perm": permission},
                )


def downgrade() -> None:
    bind = op.get_bind()
    for permission in MISSING_PERMISSIONS:
        bind.execute(
            sa.text("DELETE FROM role_permissions WHERE permission = :perm"),
            {"perm": permission},
        )
