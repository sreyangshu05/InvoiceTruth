"""Create users table (foundational user identity record).

Revision ID: 0002_users
Revises: 0001_foundation
Create Date: 2026-12-02

P04-002 — Identity Database Schema & User Entity Implementation

Creates the users table with all identity constraints, check constraints, and
indexes. Depends on the 0001_foundation migration (jobs, outbox_messages,
inbox_messages, dead_letter_jobs).

No plaintext password column is stored; credentials remain with the managed
OIDC identity provider.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_users"
down_revision: str | None = "0001_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the users table with constraints and indexes."""
    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            comment="Stable internal user identifier",
        ),
        sa.Column(
            "email",
            sa.String(length=254),
            nullable=False,
            comment="Mutable contact email address",
        ),
        sa.Column(
            "email_lower",
            sa.String(length=254),
            nullable=False,
            comment="Lowercased email for case-insensitive uniqueness",
        ),
        sa.Column(
            "account_status",
            sa.String(length=20),
            nullable=False,
            server_default="active",
            comment="active | suspended | closed",
        ),
        sa.Column(
            "verification_state",
            sa.String(length=20),
            nullable=False,
            server_default="unverified",
            comment="unverified | verified",
        ),
        sa.Column(
            "last_login_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last successful login timestamp",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Account creation timestamp",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last account update timestamp",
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
        sa.Column(
            "external_identity_issuer",
            sa.String(length=255),
            nullable=True,
            comment="OIDC provider issuer URL (ExternalIdentity link)",
        ),
        sa.Column(
            "external_identity_subject",
            sa.String(length=255),
            nullable=True,
            comment="OIDC provider subject identifier (ExternalIdentity link)",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint(
            "email_lower",
            name="uq_users_email_lower",
        ),
        sa.Index(
            "ix_users_external_identity_uniq",
            "external_identity_issuer",
            "external_identity_subject",
            unique=True,
            postgresql_where=sa.text(
                "external_identity_issuer IS NOT NULL AND "
                "external_identity_subject IS NOT NULL"
            ),
        ),
        sa.CheckConstraint(
            "account_status IN ('active', 'suspended', 'closed')",
            name="ck_users_account_status",
        ),
        sa.CheckConstraint(
            "verification_state IN ('unverified', 'verified')",
            name="ck_users_verification_state",
        ),
        sa.CheckConstraint(
            "(external_identity_issuer IS NULL) = "
            "(external_identity_subject IS NULL)",
            name="ck_users_external_identity_pair",
        ),
    )

    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_index("ix_users_email_lower", "users", ["email_lower"], unique=False)
    op.create_index(
        "ix_users_account_status", "users", ["account_status"], unique=False
    )
    op.create_index("ix_users_is_deleted", "users", ["is_deleted"], unique=False)
    op.create_index(
        "ix_users_external_identity",
        "users",
        ["external_identity_issuer", "external_identity_subject"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the users table.

    DESTRUCTIVE: only safe before any user data exists. After data exists, use a
    forward-fix migration instead of reversing this change.
    """
    op.drop_index("ix_users_external_identity", table_name="users")
    op.drop_index("ix_users_is_deleted", table_name="users")
    op.drop_index("ix_users_account_status", table_name="users")
    op.drop_index("ix_users_email_lower", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
