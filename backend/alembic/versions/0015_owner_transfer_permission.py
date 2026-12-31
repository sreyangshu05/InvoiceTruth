"""Grant the reserved owner-transfer capability to tenant Owner roles.

Revision ID: 0015_owner_transfer_permission
Revises: 0014_tenant_role_creation_audit
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0015_owner_transfer_permission"
down_revision: str | None = "0014_tenant_role_creation_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO role_permissions (id, role_id, permission)
        SELECT gen_random_uuid(), roles.id, 'membership.transfer_owner'
        FROM roles
        WHERE roles.name = 'owner'
          AND roles.organization_id IS NOT NULL
          AND roles.is_deleted = FALSE
          AND NOT EXISTS (
              SELECT 1 FROM role_permissions
              WHERE role_permissions.role_id = roles.id
                AND role_permissions.permission = 'membership.transfer_owner'
          )
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permissions
        WHERE permission = 'membership.transfer_owner'
          AND role_id IN (
              SELECT id FROM roles
              WHERE name = 'owner' AND organization_id IS NOT NULL
          )
        """
    )
