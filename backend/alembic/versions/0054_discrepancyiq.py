"""Create DiscrepancyIQ tables (18 tenant-scoped tables).

Revision ID: 0054
Revises: 0053
"""

from __future__ import annotations

from alembic import op

from invoicetruth.db.base import Base
from invoicetruth.discrepancyiq.domain import models as _discrepancyiq_models  # noqa: F401

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None

DISCREPANCYIQ_TABLES = [
    "discrepancy_categories",
    "discrepancy_types",
    "detection_rules",
    "detection_rule_version_history",
    "detection_runs",
    "detection_results",
    "discrepancy_findings",
    "evidence_references",
    "investigation_cases",
    "investigation_tasks",
    "investigation_notes",
    "investigation_decisions",
    "corrective_actions",
    "resolution_records",
    "risk_assessments",
    "anomaly_scores",
    "false_positive_records",
    "discrepancy_audit_events",
]


def upgrade() -> None:
    bind = op.get_bind()
    tables = [
        Base.metadata.tables[name]
        for name in DISCREPANCYIQ_TABLES
        if name in Base.metadata.tables
    ]
    Base.metadata.create_all(bind=bind, tables=tables, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    tables = [
        Base.metadata.tables[name]
        for name in reversed(DISCREPANCYIQ_TABLES)
        if name in Base.metadata.tables
    ]
    Base.metadata.drop_all(bind=bind, tables=tables, checkfirst=True)
