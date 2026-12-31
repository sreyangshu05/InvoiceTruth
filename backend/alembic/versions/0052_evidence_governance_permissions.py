"""Grant the evidence governance capabilities introduced in Phase 04.

Revision ID: 0052
Revises: 0051
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

OWNER_PERMISSIONS = (
    "evidence.manage",
    "evidence.verify",
    "retention.read",
    "legal_hold.manage",
    "legal_hold.read",
)
READ_ONLY_GOVERNANCE_PERMISSIONS = ("retention.read", "legal_hold.read")


def _grant(bind, organization_id, role_name: str, permissions: tuple[str, ...]) -> None:
    role_id = bind.execute(
        sa.text(
            "SELECT id FROM roles WHERE organization_id=:organization_id "
            "AND name=:role_name AND is_deleted=false"
        ),
        {"organization_id": organization_id, "role_name": role_name},
    ).scalar_one_or_none()
    if role_id is None:
        return
    for permission in permissions:
        bind.execute(
            sa.text(
                "INSERT INTO role_permissions (id, role_id, permission) "
                "VALUES (gen_random_uuid(), :role_id, :permission) "
                "ON CONFLICT (role_id, permission) DO NOTHING"
            ),
            {"role_id": role_id, "permission": permission},
        )


def upgrade() -> None:
    bind = op.get_bind()
    organization_ids = bind.execute(
        sa.text("SELECT id FROM organizations WHERE is_deleted=false")
    ).scalars()
    for organization_id in organization_ids:
        _grant(bind, organization_id, "owner", OWNER_PERMISSIONS)
        _grant(bind, organization_id, "finance_manager", READ_ONLY_GOVERNANCE_PERMISSIONS)
        _grant(bind, organization_id, "accountant", READ_ONLY_GOVERNANCE_PERMISSIONS)


def downgrade() -> None:
    # Existing tenant role grants may have been intentionally assigned after
    # upgrade. Do not remove authorization data on downgrade.
    pass
