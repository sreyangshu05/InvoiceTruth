"""Create organizations, memberships, roles, role_permissions tables.

Revision ID: 0003_org_memberships_roles
Revises: 0002_users
Create Date: 2026-12-02

P04-009 / P04-011 / P04-012 — Multi-tenant organization, membership and RBAC schema.

Creates the core multi-tenant foundation:
- organizations: independent business tenants
- memberships: user-to-organization relationships with role and status
- roles: role definitions scoped to organization or system-wide
- role_permissions: role-to-permission grants

No plaintext credentials are stored. All tenant-owned tables carry non-null
organization identity and soft-deletion fields.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_org_memberships_roles"
down_revision: Union[str, None] = "0002_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create organization, membership, role and role_permission tables."""
    op.create_table(
        "organizations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal organization identifier",
        ),
        sa.Column(
            "name",
            sa.String(length=255),
            nullable=False,
            comment="Business or trading name",
        ),
        sa.Column(
            "slug",
            sa.String(length=100),
            nullable=False,
            comment="URL-safe organization identifier (display/routing only)",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="active",
            comment="active | suspended | closed",
        ),
        sa.Column(
            "country",
            sa.String(length=2),
            nullable=True,
            comment="ISO 3166-1 alpha-2 country code",
        ),
        sa.Column(
            "timezone",
            sa.String(length=64),
            nullable=True,
            comment="IANA time zone identifier",
        ),
        sa.Column(
            "default_currency",
            sa.String(length=3),
            nullable=True,
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Organization creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last organization update timestamp",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Soft-deletion flag",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft-deletion timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_organizations"),
        sa.UniqueConstraint("slug", name="uq_organizations_slug"),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'closed')",
            name="ck_organizations_status",
        ),
    )
    op.create_index("ix_organizations_name", "organizations", ["name"], unique=False)
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=False)
    op.create_index("ix_organizations_status", "organizations", ["status"], unique=False)
    op.create_index("ix_organizations_is_deleted", "organizations", ["is_deleted"], unique=False)
    op.create_index(
        "ix_organizations_slug_uniq",
        "organizations",
        ["slug"],
        unique=True,
        postgresql_where=sa.text("is_deleted = FALSE"),
    )

    op.create_table(
        "memberships",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal membership identifier",
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the user",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the organization",
        ),
        sa.Column(
            "role",
            sa.String(length=64),
            nullable=False,
            server_default="member",
            comment="Role assigned within the organization",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="active",
            comment="pending | active | suspended | revoked",
        ),
        sa.Column(
            "invitation_source",
            sa.String(length=128),
            nullable=True,
            comment="Origin of the membership",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Membership creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last membership update timestamp",
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Soft-deletion flag",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Soft-deletion timestamp",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_memberships"),
        sa.CheckConstraint(
            "status IN ('pending', 'active', 'suspended', 'revoked')",
            name="ck_memberships_status",
        ),
    )
    op.create_index("ix_memberships_user_id", "memberships", ["user_id"], unique=False)
    op.create_index(
        "ix_memberships_organization_id",
        "memberships",
        ["organization_id"],
        unique=False,
    )
    op.create_index("ix_memberships_status", "memberships", ["status"], unique=False)
    op.create_index("ix_memberships_is_deleted", "memberships", ["is_deleted"], unique=False)
    op.create_index(
        "ix_memberships_user_org_active_uniq",
        "memberships",
        ["user_id", "organization_id"],
        unique=True,
        postgresql_where=sa.text("is_deleted = FALSE AND status = 'active'"),
    )
    op.create_foreign_key(
        "fk_memberships_user_id",
        "memberships",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_memberships_organization_id",
        "memberships",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_table(
        "roles",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal role identifier",
        ),
        sa.Column(
            "name",
            sa.String(length=64),
            nullable=False,
            comment="Role name (e.g. owner, admin, finance_manager, viewer)",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Owning organization; NULL for system-wide roles",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
            comment="Human-readable role description",
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="True for built-in system roles that cannot be deleted",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.CheckConstraint(
            "(organization_id IS NOT NULL) OR is_system = TRUE",
            name="ck_roles_org_or_system",
        ),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=False)
    op.create_index("ix_roles_organization_id", "roles", ["organization_id"], unique=False)
    op.create_index("ix_roles_is_system", "roles", ["is_system"], unique=False)
    op.create_index("ix_roles_is_deleted", "roles", ["is_deleted"], unique=False)
    op.create_index(
        "ix_roles_name_org_uniq",
        "roles",
        ["name", "organization_id"],
        unique=True,
        postgresql_where=sa.text("is_deleted = FALSE"),
    )
    op.create_foreign_key(
        "fk_roles_organization_id",
        "roles",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.create_table(
        "role_permissions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference to the role",
        ),
        sa.Column(
            "permission",
            sa.String(length=128),
            nullable=False,
            comment="Permission name (e.g. documents.read, members.invite)",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_role_permissions"),
    )
    op.create_index("ix_role_permissions_role_id", "role_permissions", ["role_id"], unique=False)
    op.create_index(
        "ix_role_permissions_permission",
        "role_permissions",
        ["permission"],
        unique=False,
    )
    op.create_index(
        "ix_role_permissions_role_perm_uniq",
        "role_permissions",
        ["role_id", "permission"],
        unique=True,
    )
    op.create_foreign_key(
        "fk_role_permissions_role_id",
        "role_permissions",
        "roles",
        ["role_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    """Drop the multi-tenant tables in dependency order.

    DESTRUCTIVE: only safe before any tenant data exists. After data exists,
    use a forward-fix migration instead of reversing this change.
    """
    op.drop_constraint("fk_role_permissions_role_id", "role_permissions", type_="foreignkey")
    op.drop_index("ix_role_permissions_role_perm_uniq", table_name="role_permissions")
    op.drop_index("ix_role_permissions_permission", table_name="role_permissions")
    op.drop_index("ix_role_permissions_role_id", table_name="role_permissions")
    op.drop_table("role_permissions")

    op.drop_constraint("fk_roles_organization_id", "roles", type_="foreignkey")
    op.drop_index("ix_roles_name_org_uniq", table_name="roles")
    op.drop_index("ix_roles_is_deleted", table_name="roles")
    op.drop_index("ix_roles_is_system", table_name="roles")
    op.drop_index("ix_roles_organization_id", table_name="roles")
    op.drop_index("ix_roles_name", table_name="roles")
    op.drop_table("roles")

    op.drop_constraint("fk_memberships_organization_id", "memberships", type_="foreignkey")
    op.drop_constraint("fk_memberships_user_id", "memberships", type_="foreignkey")
    op.drop_index("ix_memberships_user_org_active_uniq", table_name="memberships")
    op.drop_index("ix_memberships_is_deleted", table_name="memberships")
    op.drop_index("ix_memberships_status", table_name="memberships")
    op.drop_index("ix_memberships_organization_id", table_name="memberships")
    op.drop_index("ix_memberships_user_id", table_name="memberships")
    op.drop_table("memberships")

    op.drop_index("ix_organizations_slug_uniq", table_name="organizations")
    op.drop_index("ix_organizations_is_deleted", table_name="organizations")
    op.drop_index("ix_organizations_status", table_name="organizations")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_index("ix_organizations_name", table_name="organizations")
    op.drop_table("organizations")
