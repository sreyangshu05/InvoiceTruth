"""Persist per-user dashboard visibility settings by tenant.

Revision ID: 0053
Revises: 0052
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dashboard_preferences",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("visible_sections", postgresql.JSONB(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_dashboard_preference_user_org"),
        sa.CheckConstraint(
            "jsonb_typeof(visible_sections) = 'array'",
            name="ck_dashboard_preferences_visible_sections_array",
        ),
    )
    op.create_index(
        "ix_dashboard_preferences_organization_id",
        "dashboard_preferences",
        ["organization_id"],
    )
    op.create_index("ix_dashboard_preferences_user_id", "dashboard_preferences", ["user_id"])
    op.execute("ALTER TABLE dashboard_preferences ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE dashboard_preferences FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY it_dashboard_preferences_tenant ON dashboard_preferences "
        "FOR ALL USING (organization_id = "
        "NULLIF(current_setting('app.tenant_id', true), '')::uuid) "
        "WITH CHECK (organization_id = "
        "NULLIF(current_setting('app.tenant_id', true), '')::uuid)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS it_dashboard_preferences_tenant ON dashboard_preferences")
    op.drop_index("ix_dashboard_preferences_user_id", table_name="dashboard_preferences")
    op.drop_index("ix_dashboard_preferences_organization_id", table_name="dashboard_preferences")
    op.drop_table("dashboard_preferences")
