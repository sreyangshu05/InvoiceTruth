"""P19-004: Webhook Events Idempotency Table

Revision ID: 0034
Revises: 0033
Create Date: 2026-12-20

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

# revision identifiers, used by Alembic.
revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "billing_webhook_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("event_id", sa.String(255), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("payload", JSONB, nullable=True),
        sa.Column("headers", JSONB, nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("processing_status", sa.String(30), nullable=False, default="processed"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_billing_webhook_events_org", ondelete="CASCADE"),
        sa.UniqueConstraint("provider", "event_id", name="uq_billing_webhook_event_provider_event"),
        sa.Index("ix_billing_webhook_events_provider", "provider"),
        sa.Index("ix_billing_webhook_events_event_id", "event_id"),
        sa.Index("ix_billing_webhook_events_processed", "processed_at"),
        comment="Immutable record of processed payment provider webhooks",
    )


def downgrade() -> None:
    op.drop_table("billing_webhook_events")
