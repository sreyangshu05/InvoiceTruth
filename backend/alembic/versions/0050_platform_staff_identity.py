"""Store pre-provisioned identities from the independent staff OIDC provider.

Revision ID: 0050
Revises: 0049
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_staff_identities",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_platform_staff_identity_user", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_platform_staff_identity_creator",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("issuer", "subject", name="uq_platform_staff_identity_issuer_subject"),
        sa.CheckConstraint(
            "status IN ('active','suspended','revoked')", name="ck_platform_staff_identity_status"
        ),
    )
    op.create_index("ix_platform_staff_identity_status", "platform_staff_identities", ["status"])


def downgrade() -> None:
    op.drop_index("ix_platform_staff_identity_status", table_name="platform_staff_identities")
    op.drop_table("platform_staff_identities")
