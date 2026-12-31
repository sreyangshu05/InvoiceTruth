"""Seed tenant role templates and protect identity/admin audit history.

Revision ID: 0049
Revises: 0048
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

# Freeze the role seeds in this migration. Migrations must not depend on the
# mutable application role registry at upgrade time.
OWNER_PERMISSIONS = frozenset(
    {
        "identity.manage_own",
        "organization.read",
        "organization.configure",
        "membership.read",
        "membership.invite",
        "membership.accept_invitation",
        "membership.manage",
        "membership.transfer_owner",
        "role.read",
        "role.assign",
        "role.configure",
        "document.upload",
        "document.read",
        "document.manage",
        "document.ocr",
        "evidence.read",
        "extraction.correct",
        "partner.read",
        "partner.manage",
        "procurement.manage",
        "delivery.capture",
        "delivery.manage",
        "financial.read",
        "payment.read_sensitive",
        "payment.manage",
        "payments.dashboard.view",
        "allocation.manage",
        "financial.adjust",
        "reconciliation.run",
        "reconciliation.decide",
        "discrepancy.investigate",
        "discrepancy.resolve",
        "discrepancy.waive",
        "approval.request",
        "approval.decide",
        "approval.delegate",
        "workflow.configure",
        "policy.configure",
        "report.read",
        "export.create",
        "export.read",
        "audit.read",
        "integration.manage",
        "integration.read",
        "retention.manage",
        "tenant.offboard",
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
    }
)

ROLE_TEMPLATES = {
    "organization_admin": (
        "Organization membership and non-financial administration.",
        frozenset(
            {
                "organization.read",
                "organization.configure",
                "membership.read",
                "membership.invite",
                "membership.accept_invitation",
                "membership.manage",
                "role.read",
                "role.assign",
                "role.configure",
            }
        ),
    ),
    "finance_manager": (
        "Financial oversight, reconciliation, discrepancy work, and reporting.",
        frozenset(
            {
                "organization.read",
                "document.read",
                "evidence.read",
                "financial.read",
                "payment.read_sensitive",
                "payment.manage",
                "payments.dashboard.view",
                "allocation.manage",
                "financial.adjust",
                "reconciliation.run",
                "reconciliation.decide",
                "discrepancy.investigate",
                "discrepancy.resolve",
                "discrepancy.waive",
                "approval.request",
                "approval.decide",
                "approval.delegate",
                "workflow.configure",
                "policy.configure",
                "report.read",
                "export.create",
                "export.read",
                "audit.read",
                "analytics.dashboard.read",
                "analytics.financial.read",
                "analytics.revenue.read",
                "analytics.receivables.read",
                "analytics.payables.read",
                "analytics.expenses.read",
                "analytics.cash.read",
                "analytics.payment.read",
                "analytics.reconciliation.read",
                "analytics.discrepancy.read",
                "analytics.exposure.read",
                "analytics.investigation.read",
                "analytics.risk.read",
                "analytics.forecast.read",
                "analytics.insight.read",
                "analytics.metric.read",
                "analytics.report.read",
                "analytics.report.execute",
                "analytics.report.export",
            }
        ),
    ),
    "bookkeeper": (
        "Document intake and routine bookkeeping without approval or policy grants.",
        frozenset(
            {
                "organization.read",
                "document.upload",
                "document.read",
                "document.ocr",
                "extraction.correct",
                "partner.read",
                "financial.read",
                "payment.manage",
                "payments.dashboard.view",
                "reconciliation.run",
                "report.read",
            }
        ),
    ),
    "accountant": (
        "Read and review financial evidence, reconciliation, and audit history.",
        frozenset(
            {
                "organization.read",
                "document.read",
                "evidence.read",
                "financial.read",
                "payment.read_sensitive",
                "partner.read",
                "reconciliation.run",
                "discrepancy.investigate",
                "report.read",
                "export.create",
                "export.read",
                "audit.read",
                "analytics.dashboard.read",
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
                "analytics.insight.read",
                "analytics.metric.read",
                "analytics.report.read",
                "analytics.report.execute",
                "analytics.report.export",
            }
        ),
    ),
    "procurement": (
        "Supplier, purchase, and delivery management without bank or payment access.",
        frozenset(
            {
                "organization.read",
                "document.upload",
                "document.read",
                "document.ocr",
                "partner.read",
                "partner.manage",
                "procurement.manage",
                "delivery.capture",
                "delivery.manage",
                "report.read",
                "analytics.dashboard.read",
                "analytics.procurement.read",
                "analytics.supplier.read",
                "analytics.delivery.read",
                "analytics.service.read",
                "analytics.operations.read",
            }
        ),
    ),
    "receiver": (
        "Delivery evidence capture without financial access.",
        frozenset({"organization.read", "document.upload", "delivery.capture"}),
    ),
}


def _audit_tables(bind) -> list[str]:
    return list(
        bind.execute(
            sa.text(
                "SELECT c.relname FROM pg_class c "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=current_schema() AND c.relkind IN ('r','p') "
                "AND (right(c.relname,13) = '_audit_events' "
                "OR c.relname IN ('audit_events','audit_chain')) ORDER BY c.relname"
            )
        ).scalars()
    )


def upgrade() -> None:
    bind = op.get_bind()
    op.execute(
        """
        CREATE FUNCTION invoicetruth_reject_audit_mutation() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit records are append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    organizations = (
        bind.execute(sa.text("SELECT id FROM organizations WHERE is_deleted = false"))
        .scalars()
        .all()
    )
    for organization_id in organizations:
        owner_id = bind.execute(
            sa.text(
                "SELECT id FROM roles WHERE organization_id=:organization_id "
                "AND name='owner' AND is_deleted=false"
            ),
            {"organization_id": organization_id},
        ).scalar_one_or_none()
        if owner_id is not None:
            for permission in sorted(OWNER_PERMISSIONS):
                bind.execute(
                    sa.text(
                        "INSERT INTO role_permissions (id, role_id, permission) "
                        "VALUES (gen_random_uuid(), :role_id, :permission) "
                        "ON CONFLICT (role_id, permission) DO NOTHING"
                    ),
                    {"role_id": owner_id, "permission": permission},
                )

        for role_name, (description, permissions) in ROLE_TEMPLATES.items():
            role_id = bind.execute(
                sa.text(
                    "SELECT id FROM roles WHERE organization_id=:organization_id "
                    "AND name=:name AND is_deleted=false"
                ),
                {"organization_id": organization_id, "name": role_name},
            ).scalar_one_or_none()
            if role_id is None:
                role_id = bind.execute(
                    sa.text(
                        "INSERT INTO roles (id, name, organization_id, description, is_system, "
                        "is_deleted) "
                        "VALUES (gen_random_uuid(), :name, :organization_id, :description, "
                        "false, false) "
                        "RETURNING id"
                    ),
                    {
                        "name": role_name,
                        "organization_id": organization_id,
                        "description": description,
                    },
                ).scalar_one()
            for permission in sorted(permissions):
                bind.execute(
                    sa.text(
                        "INSERT INTO role_permissions (id, role_id, permission) "
                        "VALUES (gen_random_uuid(), :role_id, :permission) "
                        "ON CONFLICT (role_id, permission) DO NOTHING"
                    ),
                    {"role_id": role_id, "permission": permission},
                )

    for table in _audit_tables(bind):
        trigger = f'"it_{table}_phase04_append_only"'
        op.execute(
            f'CREATE TRIGGER {trigger} BEFORE UPDATE OR DELETE ON "{table}" '
            "FOR EACH ROW EXECUTE FUNCTION invoicetruth_reject_audit_mutation()"
        )


def downgrade() -> None:
    # The seeded roles may already be assigned and contain user-created changes.
    # Keep them on downgrade. Remove only the append-only trigger machinery.
    bind = op.get_bind()
    for table in _audit_tables(bind):
        op.execute(f'DROP TRIGGER IF EXISTS "it_{table}_phase04_append_only" ON "{table}"')
    op.execute("DROP FUNCTION IF EXISTS invoicetruth_reject_audit_mutation()")
