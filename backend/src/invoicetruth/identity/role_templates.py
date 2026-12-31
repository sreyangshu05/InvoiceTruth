"""Least-privilege V1 tenant role templates.

These templates describe tenant capabilities only. Platform capabilities and
time-limited auditor grants are separate authorization paths.
"""

from __future__ import annotations

from invoicetruth.auth.authorization import ORGANIZATION_PERMISSIONS

OWNER_PERMISSIONS = frozenset(ORGANIZATION_PERMISSIONS - {"organization.create"})

ROLE_TEMPLATES: dict[str, tuple[str, frozenset[str]]] = {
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
                "discrepancy.read",
                "discrepancy.manage",
                "discrepancy.detect",
                "discrepancy.configure",
                "discrepancy.assess",
                "discrepancy.calibrate",
                "discrepancy.investigate",
                "discrepancy.resolve",
                "discrepancy.waive",
                "approval.read",
                "approval.request",
                "approval.decide",
                "approval.delegate",
                "workflow.read",
                "workflow.manage",
                "workflow.execute",
                "workflow.configure",
                "policy.configure",
                "retention.read",
                "legal_hold.read",
                "report.read",
                "export.create",
                "export.read",
                "audit.read",
                "audit.manage",
                "evidence.register",
                "evidence.export",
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
                "audit.manage",
                "evidence.register",
                "evidence.export",
                "retention.read",
                "legal_hold.read",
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

if not OWNER_PERMISSIONS.issubset(ORGANIZATION_PERMISSIONS):
    raise RuntimeError("The Owner template contains an unknown tenant capability.")
for template_name, (_, permissions) in ROLE_TEMPLATES.items():
    if not permissions.issubset(ORGANIZATION_PERMISSIONS):
        raise RuntimeError(f"Role template {template_name!r} contains an unknown capability.")
    if "membership.transfer_owner" in permissions:
        raise RuntimeError("Owner transfer is not delegable through a business role template.")
