"""Grant existing organization owners BusinessPulse analytics access.

Revision ID: 0041
Revises: 0040
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None

_BUSINESSPULSE_OWNER_PERMISSIONS = (
    "analytics.dashboard.read",
    "analytics.dashboard.manage",
    "analytics.financial.read",
    "analytics.revenue.read",
    "analytics.receivables.read",
    "analytics.payables.read",
    "analytics.expenses.read",
    "analytics.cash.read",
    "analytics.payment.read",
    "analytics.reconciliation.read",
    "analytics.procurement.read",
    "analytics.supplier.read",
    "analytics.delivery.read",
    "analytics.service.read",
    "analytics.operations.read",
    "analytics.discrepancy.read",
    "analytics.exposure.read",
    "analytics.investigation.read",
    "analytics.risk.read",
    "analytics.forecast.read",
    "analytics.forecast.manage",
    "analytics.insight.read",
    "analytics.insight.manage",
    "analytics.insight.query",
    "analytics.metric.read",
    "analytics.metric.manage",
    "analytics.report.read",
    "analytics.report.manage",
    "analytics.report.execute",
    "analytics.report.schedule",
    "analytics.report.export",
    "analytics.sensitive_data.view",
)


def upgrade() -> None:
    permissions = ", ".join(f"('{permission}')" for permission in _BUSINESSPULSE_OWNER_PERMISSIONS)
    op.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission)
            SELECT roles.id, permissions.permission
            FROM roles
            CROSS JOIN (VALUES """ + permissions + """) AS permissions(permission)
            WHERE roles.name = 'owner'
              AND roles.is_deleted = false
            ON CONFLICT (role_id, permission) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text("DELETE FROM role_permissions WHERE permission IN :permissions AND role_id IN (SELECT id FROM roles WHERE name = 'owner')")
        .bindparams(sa.bindparam("permissions", expanding=True))
        .params(permissions=list(_BUSINESSPULSE_OWNER_PERMISSIONS))
    )
