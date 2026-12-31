"""Add shared PostgreSQL buckets for identity endpoint abuse limits.

Revision ID: 0051
Revises: 0050
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_rate_limit_buckets",
        sa.Column("bucket_key", sa.String(64), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("request_count >= 1", name="ck_api_rate_limit_count_positive"),
    )
    op.create_index("ix_api_rate_limit_buckets_updated", "api_rate_limit_buckets", ["updated_at"])
    op.create_table(
        "api_rate_limit_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("bucket_digest", sa.String(64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "denied_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
        ),
        sa.UniqueConstraint("bucket_digest", "window_start", name="uq_api_rate_limit_event_window"),
    )
    op.create_index("ix_api_rate_limit_events_denied_at", "api_rate_limit_events", ["denied_at"])
    op.execute(
        "CREATE TRIGGER it_api_rate_limit_events_append_only "
        "BEFORE UPDATE OR DELETE ON api_rate_limit_events "
        "FOR EACH ROW EXECUTE FUNCTION invoicetruth_reject_audit_mutation()"
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS it_api_rate_limit_events_append_only ON api_rate_limit_events"
    )
    op.drop_index("ix_api_rate_limit_events_denied_at", table_name="api_rate_limit_events")
    op.drop_table("api_rate_limit_events")
    op.drop_index("ix_api_rate_limit_buckets_updated", table_name="api_rate_limit_buckets")
    op.drop_table("api_rate_limit_buckets")
