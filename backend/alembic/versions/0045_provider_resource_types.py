"""Allow the resource types exposed by configured provider adapters.

Revision ID: 0045
Revises: 0044
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

_ALLOWED = (
    "bank_account", "accounting_organization", "payment_gateway_account", "erp_organization",
    "workspace", "supplier", "customer", "invoice", "bill", "transaction", "settlement",
    "refund", "account_balance", "chart_of_accounts", "credit_note", "payment", "journal_entry",
    "bank_transaction", "identity", "investment_holding", "liability", "payout", "dispute",
)


def _replace_constraint(values: tuple[str, ...]) -> None:
    escaped = ",".join("'" + value.replace("'", "''") + "'" for value in values)
    op.drop_constraint("ck_external_resources_type", "external_resources", type_="check")
    op.create_check_constraint(
        "ck_external_resources_type", "external_resources", f"resource_type IN ({escaped})"
    )


def upgrade() -> None:
    _replace_constraint(_ALLOWED)


def downgrade() -> None:
    _replace_constraint((
        "bank_account", "accounting_organization", "payment_gateway_account", "erp_organization",
        "workspace", "supplier", "customer", "invoice", "bill", "transaction", "settlement",
        "refund", "account_balance", "chart_of_accounts",
    ))
