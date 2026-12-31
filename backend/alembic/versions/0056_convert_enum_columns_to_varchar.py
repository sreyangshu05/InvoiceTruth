"""Convert PostgreSQL native enum columns in notifications/billing to VARCHAR.

SQLAlchemy ORM models in notifications and billing declare these columns as
String(...) with CheckConstraints, while migrations 0027-0033 created native
PostgreSQL ENUM types. That causes runtime errors such as:
  operator does not exist: notification_channel = character varying

Revision ID: 0056
Revises: 0055
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    rows = bind.execute(
        sa.text(
            "SELECT table_name, column_name "
            "FROM information_schema.columns "
            "WHERE table_schema = 'public' AND data_type = 'USER-DEFINED' "
            "ORDER BY table_name, column_name"
        )
    ).fetchall()

    for table_name, column_name in rows:
        # Quote identifiers safely since they come from information_schema.
        bind.execute(
            sa.text(
                f'ALTER TABLE "{table_name}" '
                f'ALTER COLUMN "{column_name}" TYPE varchar(64) '
                f'USING "{column_name}"::text'
            )
        )


def downgrade() -> None:
    # Intentionally a no-op: reverting VARCHAR columns to legacy native PG ENUM
    # types would reintroduce the SQLAlchemy String/ENUM operator mismatch.
    pass
