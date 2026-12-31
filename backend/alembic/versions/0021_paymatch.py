"""Create PayMatch payment processing and reconciliation tables.

Revision ID: 0021_paymatch
Revises: 0020_deliveryproof
Create Date: 2026-12-09

P11-003 — Payment Database Schema & Migration Implementation

Creates core payment processing and financial reconciliation tables:
- Financial accounts (bank, gateway, cash, etc.)
- Payment obligations (liabilities from invoices, expenses)
- Payment records (payment instructions, authorizations)
- Payment allocations (many-to-many payment ↔ obligation)
- Bank statements & transactions
- Transaction categorization
- Payment evidence & provenance
- Reconciliation engine (matching, exceptions, decisions)
- Settlement & exceptions (settlement, refunds, reversals, chargebacks)
- Audit & status history

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Index
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0021_paymatch"
down_revision: str | None = "0020_deliveryproof"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ============================================================
    # 1. FINANCIAL ACCOUNTS (no dependencies)
    # ============================================================
    op.create_table(
        "financial_accounts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal account identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
            comment="Human-readable account name",
        ),
        sa.Column(
            "account_type",
            sa.String(32),
            nullable=False,
            comment="bank | payment_gateway | cash | digital_wallet | credit_card | other",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
            server_default="USD",
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "institution_name",
            sa.String(255),
            nullable=True,
            comment="Bank or provider name",
        ),
        sa.Column(
            "account_number_masked",
            sa.String(32),
            nullable=True,
            comment="Masked account number (last 4 digits)",
        ),
        sa.Column(
            "account_owner_name",
            sa.String(255),
            nullable=True,
            comment="Legal name on the account",
        ),
        sa.Column(
            "account_owner_type",
            sa.String(32),
            nullable=True,
            comment="organization | individual | joint",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="active",
            comment="active | inactive | closed | frozen",
        ),
        sa.Column(
            "purpose",
            sa.String(64),
            nullable=True,
            comment="operating | payroll | tax | savings | investment | escrow | other",
        ),
        sa.Column(
            "is_default_for_currency",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Default account for this currency",
        ),
        sa.Column(
            "auto_reconcile_enabled",
            sa.Boolean(),
            nullable=False,
            server_default="true",
            comment="Enable automatic reconciliation for this account",
        ),
        sa.Column(
            "current_balance",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Current reconciled balance",
        ),
        sa.Column(
            "available_balance",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Available balance (excl. pending)",
        ),
        sa.Column(
            "opening_balance",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Opening balance when account was added",
        ),
        sa.Column(
            "opening_balance_date",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Date of opening balance",
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who created the account",
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_financial_accounts_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_financial_accounts_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "account_type IN ('bank','payment_gateway','cash','digital_wallet','credit_card','other')",
            name="ck_financial_accounts_type",
        ),
        sa.CheckConstraint(
            "status IN ('active','inactive','closed','frozen')",
            name="ck_financial_accounts_status",
        ),
        sa.CheckConstraint(
            "purpose IS NULL OR purpose IN ('operating','payroll','tax','savings','investment','escrow','other')",
            name="ck_financial_accounts_purpose",
        ),
        sa.CheckConstraint(
            "current_balance >= 0 OR account_type IN ('credit_card')",
            name="ck_financial_accounts_balance",
        ),
        Index(
            "uq_financial_accounts_org_name",
            "organization_id",
            "name",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_financial_accounts_org_id", "organization_id"),
        Index("ix_financial_accounts_type", "account_type"),
        Index("ix_financial_accounts_currency", "currency"),
        Index("ix_financial_accounts_status", "status"),
        Index(
            "ix_financial_accounts_default_curr",
            "organization_id",
            "currency",
            "is_default_for_currency",
        ),
        comment="Financial accounts (bank, gateway, cash, etc.)",
    )

    # Financial Account Balance History
    op.create_table(
        "financial_account_balance_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "financial_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "balance_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Date of balance snapshot",
        ),
        sa.Column(
            "balance_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "available_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "source",
            sa.String(32),
            nullable=False,
            server_default="reconciliation",
            comment="reconciliation | manual | import | adjustment",
        ),
        sa.Column(
            "source_reference",
            sa.String(128),
            nullable=True,
            comment="Reference to reconciliation job, import, etc.",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_financial_account_balance_history_account",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "financial_account_id",
            "balance_date",
            name="uq_financial_account_balance_history_account_date",
        ),
        Index("ix_financial_account_balance_history_account_id", "financial_account_id"),
        Index("ix_financial_account_balance_history_date", "balance_date"),
        comment="Historical balance snapshots for financial accounts",
    )

    # ============================================================
    # 2. TRANSACTION CATEGORIES (no dependencies)
    # ============================================================
    op.create_table(
        "transaction_categories",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "name",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "name_normalized",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "parent_category_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "category_type",
            sa.String(32),
            nullable=False,
            server_default="general",
            comment="payment | receipt | fee | tax | payroll | transfer | interest | refund | other",
        ),
        sa.Column(
            "default_direction",
            sa.String(16),
            nullable=True,
            comment="debit | credit | both",
        ),
        sa.Column(
            "keywords",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of keywords for auto-matching",
        ),
        sa.Column(
            "counterparty_patterns",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of counterparty name patterns (regex)",
        ),
        sa.Column(
            "reference_patterns",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of reference patterns (regex)",
        ),
        sa.Column(
            "amount_range_min",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "amount_range_max",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
        sa.Column(
            "is_system",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Built-in categories that cannot be deleted",
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_transaction_categories_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_category_id"],
            ["transaction_categories.id"],
            name="fk_transaction_categories_parent",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_transaction_categories_creator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "category_type IN ('payment','receipt','fee','tax','payroll','transfer','interest','refund','other','general')",
            name="ck_transaction_categories_type",
        ),
        sa.CheckConstraint(
            "default_direction IS NULL OR default_direction IN ('debit','credit','both')",
            name="ck_transaction_categories_direction",
        ),
        Index("ix_transaction_categories_org_id", "organization_id"),
        Index("ix_transaction_categories_parent_id", "parent_category_id"),
        Index("ix_transaction_categories_type", "category_type"),
        Index("ix_transaction_categories_active", "is_active"),
        Index("ix_transaction_categories_priority", "priority"),
        Index(
            "uq_transaction_categories_org_name",
            "organization_id",
            "name_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        comment="Configurable transaction categories for classification",
    )

    # Categorization Rules
    op.create_table(
        "categorization_rules",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "rule_name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description_contains",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "description_regex",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "counterparty_name_contains",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "counterparty_name_regex",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "reference_contains",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "reference_regex",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "amount_min",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "amount_max",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "is_debit",
            sa.Boolean(),
            nullable=True,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_categorization_rules_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["transaction_categories.id"],
            name="fk_categorization_rules_category",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_categorization_rules_creator",
            ondelete="SET NULL",
        ),
        Index("ix_categorization_rules_org_id", "organization_id"),
        Index("ix_categorization_rules_category_id", "category_id"),
        Index("ix_categorization_rules_priority", "priority"),
        Index("ix_categorization_rules_active", "is_active"),
        comment="Explicit categorization rules for transaction classification",
    )

    # ============================================================
    # 3. PAYMENT OBLIGATIONS (depends on entities)
    # ============================================================
    op.create_table(
        "payment_obligations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal obligation identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "source_type",
            sa.String(32),
            nullable=False,
            comment="purchase_invoice | purchase_order | expense | contract | manual | recurring",
        ),
        sa.Column(
            "source_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source entity ID (e.g., purchase_invoice.id, purchase_order.id)",
        ),
        sa.Column(
            "source_entity_type",
            sa.String(64),
            nullable=True,
            comment="Type of source entity (e.g., purchase_invoice, purchase_order)",
        ),
        sa.Column(
            "obligation_number",
            sa.String(64),
            nullable=False,
            comment="Human-readable obligation reference",
        ),
        sa.Column(
            "obligation_number_normalized",
            sa.String(64),
            nullable=False,
            comment="Normalized for matching",
        ),
        sa.Column(
            "counterparty_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Supplier/customer entity (FK to entities)",
        ),
        sa.Column(
            "counterparty_name",
            sa.String(255),
            nullable=True,
            comment="Counterparty name at time of obligation",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
            server_default="USD",
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "original_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Original obligation amount",
        ),
        sa.Column(
            "adjusted_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Adjustments (credits, debits, write-offs)",
        ),
        sa.Column(
            "outstanding_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="original_amount + adjusted_amount - allocated_amount",
        ),
        sa.Column(
            "allocated_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Amount allocated via payments",
        ),
        sa.Column(
            "obligation_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Date obligation was created",
        ),
        sa.Column(
            "due_date",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Payment due date",
        ),
        sa.Column(
            "payment_terms",
            sa.String(128),
            nullable=True,
            comment="e.g., Net 30, 2/10 Net 30, immediate",
        ),
        sa.Column(
            "payment_terms_days",
            sa.Integer(),
            nullable=True,
            comment="Payment terms in days",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="open",
            comment="open | partially_paid | paid | overdue | disputed | cancelled | written_off",
        ),
        sa.Column(
            "is_disputed",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "dispute_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "dispute_initiated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="User who created the obligation",
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_obligations_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["counterparty_entity_id"],
            ["entities.id"],
            name="fk_payment_obligations_counterparty",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_obligations_creator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "source_type IN ('purchase_invoice','purchase_order','expense','contract','manual','recurring')",
            name="ck_payment_obligations_source_type",
        ),
        sa.CheckConstraint(
            "status IN ('open','partially_paid','paid','overdue','disputed','cancelled','written_off')",
            name="ck_payment_obligations_status",
        ),
        sa.CheckConstraint(
            "original_amount >= 0",
            name="ck_payment_obligations_original_amount",
        ),
        sa.CheckConstraint(
            "outstanding_amount >= 0",
            name="ck_payment_obligations_outstanding_amount",
        ),
        sa.CheckConstraint(
            "allocated_amount >= 0",
            name="ck_payment_obligations_allocated_amount",
        ),
        Index(
            "uq_payment_obligations_org_number",
            "organization_id",
            "obligation_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_payment_obligations_org_id", "organization_id"),
        Index("ix_payment_obligations_counterparty_id", "counterparty_entity_id"),
        Index("ix_payment_obligations_source", "source_entity_type", "source_entity_id"),
        Index("ix_payment_obligations_status", "status"),
        Index("ix_payment_obligations_due_date", "due_date"),
        Index("ix_payment_obligations_currency", "currency"),
        Index("ix_payment_obligations_outstanding", "outstanding_amount"),
        comment="Payment obligations - liabilities to pay",
    )

    # Payment Obligation Adjustments
    op.create_table(
        "payment_obligation_adjustments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_obligation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "adjustment_type",
            sa.String(32),
            nullable=False,
            comment="credit | debit | write_off | discount | penalty | interest",
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Positive for credits (reduce obligation), negative for debits",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "reference_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Credit note, debit note, etc. (FK to documents)",
        ),
        sa.Column(
            "reference_number",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "approved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "effective_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_obligation_adjustments_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_obligation_adjustments_obligation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_payment_obligation_adjustments_approver",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_obligation_adjustments_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "adjustment_type IN ('credit','debit','write_off','discount','penalty','interest')",
            name="ck_payment_obligation_adjustments_type",
        ),
        sa.CheckConstraint(
            "amount != 0",
            name="ck_payment_obligation_adjustments_amount_nonzero",
        ),
        Index("ix_payment_obligation_adjustments_org_id", "organization_id"),
        Index("ix_payment_obligation_adjustments_obligation_id", "payment_obligation_id"),
        Index("ix_payment_obligation_adjustments_type", "adjustment_type"),
        Index("ix_payment_obligation_adjustments_effective_date", "effective_date"),
        comment="Adjustments to payment obligations (credits, debits, write-offs)",
    )

    # ============================================================
    # 4. PAYMENT RECORDS (no FK to payment_evidence yet - added later)
    # ============================================================
    op.create_table(
        "payment_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal payment identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "payment_number",
            sa.String(64),
            nullable=False,
            comment="Human-readable payment reference",
        ),
        sa.Column(
            "payment_number_normalized",
            sa.String(64),
            nullable=False,
            comment="Normalized for matching",
        ),
        sa.Column(
            "external_reference",
            sa.String(128),
            nullable=True,
            comment="External system reference (bank ref, gateway ID, cheque #)",
        ),
        sa.Column(
            "external_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "payer_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Payer entity (FK to entities)",
        ),
        sa.Column(
            "payee_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Payee entity (FK to entities)",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
            server_default="USD",
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Payment amount",
        ),
        sa.Column(
            "payment_method",
            sa.String(32),
            nullable=False,
            comment="bank_transfer | neft | rtgs | imps | upi | card | cheque | cash | gateway | wire | other",
        ),
        sa.Column(
            "payment_channel",
            sa.String(64),
            nullable=True,
            comment="Specific channel (e.g., HDFC NEFT, Stripe, PayPal, specific bank)",
        ),
        sa.Column(
            "financial_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source financial account (FK to financial_accounts)",
        ),
        sa.Column(
            "destination_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Destination account (for internal transfers)",
        ),
        sa.Column(
            "primary_obligation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Primary obligation this payment addresses",
        ),
        sa.Column(
            "payment_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Date payment was initiated",
        ),
        sa.Column(
            "value_date",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Value date (when funds are available)",
        ),
        sa.Column(
            "expected_settlement_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="draft",
            comment="draft | pending_approval | approved | initiated | processing | authorized | failed | cancelled | settled | partially_settled | reversed | refunded | disputed | unresolved",
        ),
        sa.Column(
            "requires_approval",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "approved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "approved_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Approved amount (may differ from requested)",
        ),
        sa.Column(
            "processing_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "processing_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "processing_error",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "settled_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "settlement_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "settlement_evidence_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Link to settlement evidence (bank transaction, confirmation)",
        ),
        sa.Column(
            "fees_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
            comment="Total fees deducted",
        ),
        sa.Column(
            "fees_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "remittance_information",
            sa.Text(),
            nullable=True,
            comment="Remittance advice / payment description",
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payer_entity_id"],
            ["entities.id"],
            name="fk_payment_records_payer",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["payee_entity_id"],
            ["entities.id"],
            name="fk_payment_records_payee",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_payment_records_financial_account",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["destination_account_id"],
            ["financial_accounts.id"],
            name="fk_payment_records_destination_account",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["primary_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_records_primary_obligation",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_payment_records_approver",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_records_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','pending_approval','approved','initiated','processing','authorized','failed','cancelled','settled','partially_settled','reversed','refunded','disputed','unresolved')",
            name="ck_payment_records_status",
        ),
        sa.CheckConstraint(
            "payment_method IN ('bank_transfer','neft','rtgs','imps','upi','card','cheque','cash','gateway','wire','other')",
            name="ck_payment_records_method",
        ),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_payment_records_amount_positive",
        ),
        sa.CheckConstraint(
            "fees_amount >= 0",
            name="ck_payment_records_fees_nonneg",
        ),
        sa.CheckConstraint(
            "settled_amount >= 0 AND settled_amount <= amount",
            name="ck_payment_records_settled_amount",
        ),
        Index(
            "uq_payment_records_org_number",
            "organization_id",
            "payment_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_payment_records_org_id", "organization_id"),
        Index("ix_payment_records_payer_id", "payer_entity_id"),
        Index("ix_payment_records_payee_id", "payee_entity_id"),
        Index("ix_payment_records_financial_account_id", "financial_account_id"),
        Index("ix_payment_records_primary_obligation_id", "primary_obligation_id"),
        Index("ix_payment_records_status", "status"),
        Index("ix_payment_records_payment_date", "payment_date"),
        Index("ix_payment_records_currency", "currency"),
        Index("ix_payment_records_external_ref", "external_reference_normalized"),
        Index("ix_payment_records_payment_method", "payment_method"),
        comment="Payment records - payment instructions and authorizations",
    )

    # ============================================================
    # 5. BANK STATEMENTS (depends on financial_accounts)
    # ============================================================
    op.create_table(
        "bank_statements",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "financial_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "statement_number",
            sa.String(128),
            nullable=True,
            comment="Bank's statement number",
        ),
        sa.Column(
            "statement_period_start",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "statement_period_end",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "opening_balance",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "closing_balance",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "import_source",
            sa.String(32),
            nullable=False,
            comment="csv | xlsx | ofx | qif | camt | pdf | api | manual",
        ),
        sa.Column(
            "source_file_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Original file in DocumentHub",
        ),
        sa.Column(
            "source_file_checksum",
            sa.String(64),
            nullable=True,
            comment="SHA-256 of original file",
        ),
        sa.Column(
            "import_status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | processing | completed | failed | partial | rolled_back",
        ),
        sa.Column(
            "import_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "import_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "import_error",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "validation_status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | valid | invalid | warning",
        ),
        sa.Column(
            "validation_errors",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of validation errors",
        ),
        sa.Column(
            "opening_balance_match",
            sa.Boolean(),
            nullable=True,
            comment="Does opening balance match expected?",
        ),
        sa.Column(
            "closing_balance_match",
            sa.Boolean(),
            nullable=True,
            comment="Does closing balance match calculated?",
        ),
        sa.Column(
            "debit_total",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "credit_total",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "transaction_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "imported_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_bank_statements_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_bank_statements_account",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_file_id"],
            ["documents.id"],
            name="fk_bank_statements_source_file",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["imported_by_user_id"],
            ["users.id"],
            name="fk_bank_statements_importer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "import_status IN ('pending','processing','completed','failed','partial','rolled_back')",
            name="ck_bank_statements_import_status",
        ),
        sa.CheckConstraint(
            "validation_status IN ('pending','valid','invalid','warning')",
            name="ck_bank_statements_validation_status",
        ),
        sa.CheckConstraint(
            "import_source IN ('csv','xlsx','ofx','qif','camt','pdf','api','manual')",
            name="ck_bank_statements_import_source",
        ),
        Index("ix_bank_statements_org_id", "organization_id"),
        Index("ix_bank_statements_account_id", "financial_account_id"),
        Index("ix_bank_statements_period", "statement_period_start", "statement_period_end"),
        Index("ix_bank_statements_status", "import_status"),
        Index("ix_bank_statements_validation", "validation_status"),
        Index("ix_bank_statements_imported_by", "imported_by_user_id"),
        Index("ix_bank_statements_created_at", "created_at"),
        comment="Bank statement imports",
    )

    # Bank Statement Imports
    op.create_table(
        "bank_statement_imports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "bank_statement_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "import_attempt",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="started",
            comment="started | parsing | validating | persisting | completed | failed | rolled_back",
        ),
        sa.Column(
            "parser_used",
            sa.String(64),
            nullable=True,
            comment="csv | xlsx | ofx | qif | camt | pdf_ocr | api",
        ),
        sa.Column(
            "parser_version",
            sa.String(32),
            nullable=True,
        ),
        sa.Column(
            "rows_processed",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "rows_succeeded",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "rows_failed",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "error_details",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "rolled_back_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_bank_statement_imports_statement",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "bank_statement_id",
            "import_attempt",
            name="uq_bank_statement_imports_attempt",
        ),
        Index("ix_bank_statement_imports_statement_id", "bank_statement_id"),
        Index("ix_bank_statement_imports_status", "status"),
        comment="Bank statement import sessions",
    )

    # ============================================================
    # 5. BANK TRANSACTIONS (depends on bank_statements, financial_accounts, transaction_categories, payment_records, payment_obligations)
    # ============================================================
    op.create_table(
        "bank_transactions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "bank_statement_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "financial_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "transaction_reference",
            sa.String(128),
            nullable=True,
            comment="Bank's transaction reference (UTR, RRN, etc.)",
        ),
        sa.Column(
            "transaction_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "transaction_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Transaction date (posting date)",
        ),
        sa.Column(
            "value_date",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Value date (when funds are available)",
        ),
        sa.Column(
            "is_debit",
            sa.Boolean(),
            nullable=False,
            comment="True for debit (outgoing), False for credit (incoming)",
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Absolute amount (always positive)",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "balance_after",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Balance after this transaction",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
            comment="Original transaction description",
        ),
        sa.Column(
            "normalized_description",
            sa.Text(),
            nullable=True,
            comment="Normalized description for matching",
        ),
        sa.Column(
            "counterparty_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "counterparty_account",
            sa.String(128),
            nullable=True,
            comment="Counterparty account number (masked)",
        ),
        sa.Column(
            "counterparty_bank",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "counterparty_reference",
            sa.String(128),
            nullable=True,
            comment="Counterparty's reference",
        ),
        sa.Column(
            "transaction_type",
            sa.String(64),
            nullable=True,
            comment="payment | receipt | fee | interest | transfer | refund | reversal | tax | payroll | unknown",
        ),
        sa.Column(
            "bank_category_code",
            sa.String(32),
            nullable=True,
            comment="Bank's internal category code",
        ),
        sa.Column(
            "assigned_category_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Assigned transaction category (FK to transaction_categories)",
        ),
        sa.Column(
            "categorization_method",
            sa.String(32),
            nullable=True,
            comment="auto | manual | rule_based | ml_suggested",
        ),
        sa.Column(
            "categorization_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
        ),
        sa.Column(
            "categorized_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "categorized_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "reconciliation_status",
            sa.String(32),
            nullable=False,
            server_default="unmatched",
            comment="unmatched | matched | partially_matched | disputed | excluded",
        ),
        sa.Column(
            "matched_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "matched_obligation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "raw_data",
            postgresql.JSONB(),
            nullable=True,
            comment="Original parsed row data",
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_bank_transactions_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_bank_transactions_statement",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_bank_transactions_account",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_category_id"],
            ["transaction_categories.id"],
            name="fk_bank_transactions_category",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["categorized_by_user_id"],
            ["users.id"],
            name="fk_bank_transactions_categorizer",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["matched_payment_record_id"],
            ["payment_records.id"],
            name="fk_bank_transactions_matched_payment",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["matched_obligation_id"],
            ["payment_obligations.id"],
            name="fk_bank_transactions_matched_obligation",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_bank_transactions_amount_positive",
        ),
        sa.CheckConstraint(
            "transaction_type IS NULL OR transaction_type IN ('payment','receipt','fee','interest','transfer','refund','reversal','tax','payroll','unknown')",
            name="ck_bank_transactions_type",
        ),
        sa.CheckConstraint(
            "categorization_method IS NULL OR categorization_method IN ('auto','manual','rule_based','ml_suggested')",
            name="ck_bank_transactions_cat_method",
        ),
        sa.CheckConstraint(
            "reconciliation_status IN ('unmatched','matched','partially_matched','disputed','excluded')",
            name="ck_bank_transactions_recon_status",
        ),
        Index("ix_bank_transactions_org_id", "organization_id"),
        Index("ix_bank_transactions_statement_id", "bank_statement_id"),
        Index("ix_bank_transactions_account_id", "financial_account_id"),
        Index("ix_bank_transactions_date", "transaction_date"),
        Index("ix_bank_transactions_value_date", "value_date"),
        Index("ix_bank_transactions_is_debit", "is_debit"),
        Index("ix_bank_transactions_ref", "transaction_reference_normalized"),
        Index("ix_bank_transactions_counterparty", "counterparty_name"),
        Index("ix_bank_transactions_type", "transaction_type"),
        Index("ix_bank_transactions_category", "assigned_category_id"),
        Index("ix_bank_transactions_recon_status", "reconciliation_status"),
        Index("ix_bank_transactions_matched_payment", "matched_payment_record_id"),
        Index("ix_bank_transactions_matched_obligation", "matched_obligation_id"),
        comment="Individual bank transactions from statements",
    )

    # ============================================================
    # 8. PAYMENT EVIDENCE (now both payment_records and bank_transactions exist)
    # ============================================================
    op.create_table(
        "payment_evidence",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "source_type",
            sa.String(32),
            nullable=False,
            comment="bank_statement | payment_confirmation | receipt | remittance_advice | gateway_report | cheque_record | swift_mt103 | other",
        ),
        sa.Column(
            "source_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source document in DocumentHub",
        ),
        sa.Column(
            "source_bank_transaction_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source bank transaction",
        ),
        sa.Column(
            "source_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source payment record",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="TruthOCR job that processed this evidence",
        ),
        sa.Column(
            "evidence_type",
            sa.String(64),
            nullable=False,
            comment="payment_confirmation | remittance_advice | bank_statement | receipt | invoice | other",
        ),
        sa.Column(
            "evidence_type_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "payer_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "payer_tax_id",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "payee_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "payee_tax_id",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "payment_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "payment_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "invoice_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "invoice_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "payment_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "value_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "payment_method",
            sa.String(32),
            nullable=True,
        ),
        sa.Column(
            "bank_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "bank_account",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="extracted",
            comment="extracted | classified | mapped | verified | disputed | rejected",
        ),
        sa.Column(
            "extraction_method",
            sa.String(32),
            nullable=True,
            comment="rule_based | tesseract | pdf_text | hybrid | api",
        ),
        sa.Column(
            "extraction_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
        ),
        sa.Column(
            "extraction_revision",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column(
            "checksum_sha256",
            sa.String(64),
            nullable=False,
            comment="SHA-256 of original document bytes",
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_evidence_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_document_id"],
            ["documents.id"],
            name="fk_payment_evidence_document",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["source_bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_payment_evidence_bank_txn",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_payment_evidence_ocr",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "source_type IN ('bank_statement','payment_confirmation','receipt','remittance_advice','gateway_report','cheque_record','swift_mt103','other')",
            name="ck_payment_evidence_source_type",
        ),
        sa.CheckConstraint(
            "evidence_type IN ('payment_confirmation','remittance_advice','bank_statement','receipt','invoice','other')",
            name="ck_payment_evidence_type",
        ),
        sa.CheckConstraint(
            "status IN ('extracted','classified','mapped','verified','disputed','rejected')",
            name="ck_payment_evidence_status",
        ),
        sa.CheckConstraint(
            "evidence_type_confidence >= 0 AND evidence_type_confidence <= 1",
            name="ck_payment_evidence_type_conf",
        ),
        Index("ix_payment_evidence_org_id", "organization_id"),
        Index("ix_payment_evidence_document_id", "source_document_id"),
        Index("ix_payment_evidence_bank_txn_id", "source_bank_transaction_id"),
        Index("ix_payment_evidence_type", "evidence_type"),
        Index("ix_payment_evidence_ref", "payment_reference_normalized"),
        Index("ix_payment_evidence_invoice_ref", "invoice_reference_normalized"),
        Index("ix_payment_evidence_date", "payment_date"),
        Index("ix_payment_evidence_status", "status"),
        comment="Payment evidence extracted from documents via TruthOCR or bank statements",
    )

    # Now add the FKs that were deferred (payment_records -> payment_evidence, payment_evidence -> payment_records)
    op.create_foreign_key(
        "fk_payment_records_settlement_evidence",
        "payment_records",
        "payment_evidence",
        ["settlement_evidence_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "fk_payment_evidence_payment_record",
        "payment_evidence",
        "payment_records",
        ["source_payment_record_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # ============================================================
    # 8. PAYMENT RECORD EVIDENCE
    # ============================================================
    op.create_table(
        "payment_record_evidence",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "evidence_type",
            sa.String(64),
            nullable=False,
            comment="payment_confirmation | bank_confirmation | receipt | gateway_receipt | cheque_image | swift_mt103 | other",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source document in DocumentHub",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="TruthOCR job that extracted this evidence",
        ),
        sa.Column(
            "evidence_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "extracted_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "extracted_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "extracted_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="pending_review",
            comment="pending_review | verified | disputed | rejected",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "review_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_payment_record_evidence_record",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_payment_record_evidence_doc",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_payment_record_evidence_ocr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_payment_record_evidence_reviewer",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "evidence_type IN ('payment_confirmation','bank_confirmation','receipt','gateway_receipt','cheque_image','swift_mt103','other')",
            name="ck_payment_record_evidence_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending_review','verified','disputed','rejected')",
            name="ck_payment_record_evidence_status",
        ),
        Index("ix_payment_record_evidence_record_id", "payment_record_id"),
        Index("ix_payment_record_evidence_document_id", "document_id"),
        Index("ix_payment_record_evidence_type", "evidence_type"),
        Index("ix_payment_record_evidence_status", "status"),
        comment="Evidence linked to payment records",
    )

    # ============================================================
    # 9. PAYMENT ALLOCATIONS
    # ============================================================
    op.create_table(
        "payment_allocations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_obligation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "allocated_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Amount allocated from payment to obligation",
        ),
        sa.Column(
            "allocation_currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "exchange_rate",
            sa.Numeric(precision=12, scale=6),
            nullable=True,
            comment="Exchange rate used for allocation (payment_ccy / obligation_ccy)",
        ),
        sa.Column(
            "exchange_rate_source",
            sa.String(64),
            nullable=True,
            comment="ecb | fixer | manual | payment_record",
        ),
        sa.Column(
            "exchange_rate_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "allocation_method",
            sa.String(32),
            nullable=False,
            server_default="manual",
            comment="manual | automatic | rule_based | priority_based",
        ),
        sa.Column(
            "priority",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Allocation priority (higher = first)",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="active",
            comment="active | reversed | adjusted",
        ),
        sa.Column(
            "reversed_by_allocation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "reversal_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "reversed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "reversed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_allocations_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_payment_allocations_payment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_allocations_obligation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reversed_by_allocation_id"],
            ["payment_allocations.id"],
            name="fk_payment_allocations_reversed_by",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reversed_by_user_id"],
            ["users.id"],
            name="fk_payment_allocations_reverser",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "allocated_amount > 0",
            name="ck_payment_allocations_amount_positive",
        ),
        sa.CheckConstraint(
            "status IN ('active','reversed','adjusted')",
            name="ck_payment_allocations_status",
        ),
        sa.CheckConstraint(
            "allocation_method IN ('manual','automatic','rule_based','priority_based')",
            name="ck_payment_allocations_method",
        ),
        Index("ix_payment_allocations_org_id", "organization_id"),
        Index("ix_payment_allocations_payment_id", "payment_record_id"),
        Index("ix_payment_allocations_obligation_id", "payment_obligation_id"),
        Index("ix_payment_allocations_status", "status"),
        Index("ix_payment_allocations_priority", "priority"),
        comment="Allocations of payments to obligations (many-to-many)",
    )

    # Payment Allocation History
    op.create_table(
        "payment_allocation_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_allocation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "action",
            sa.String(32),
            nullable=False,
            comment="created | updated | reversed | adjusted",
        ),
        sa.Column(
            "previous_values",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "new_values",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "changed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_allocation_history_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_allocation_id"],
            ["payment_allocations.id"],
            name="fk_payment_allocation_history_allocation",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_payment_allocation_history_actor",
            ondelete="RESTRICT",
        ),
        Index("ix_payment_allocation_history_org_id", "organization_id"),
        Index("ix_payment_allocation_history_allocation_id", "payment_allocation_id"),
        Index("ix_payment_allocation_history_action", "action"),
        Index("ix_payment_allocation_history_changed_at", "changed_at"),
        comment="History of payment allocation changes",
    )

    # ============================================================
    # 10. EVIDENCE MAPPINGS & PROVENANCE
    # ============================================================
    op.create_table(
        "paymatch_evidence_mappings",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_evidence_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "target_entity_type",
            sa.String(64),
            nullable=False,
            comment="payment_obligation | payment_record | bank_transaction | bank_statement | financial_account",
        ),
        sa.Column(
            "target_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "mapped_fields",
            postgresql.JSONB(),
            nullable=True,
            comment="Which extracted fields map to which target fields",
        ),
        sa.Column(
            "mapping_method",
            sa.String(32),
            nullable=False,
            server_default="automatic",
            comment="automatic | manual | confirmed",
        ),
        sa.Column(
            "confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            server_default="0",
            comment="Mapping confidence 0.0-1.0",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "reviewer_confirmed",
            sa.Boolean(),
            nullable=True,
            comment="Human reviewer confirmed this mapping is correct",
        ),
        sa.Column(
            "reviewer_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_mappings_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_evidence_id"],
            ["payment_evidence.id"],
            name="fk_evidence_mappings_evidence",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_evidence_mappings_reviewer",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "target_entity_type IN ('payment_obligation','payment_record','bank_transaction','bank_statement','financial_account')",
            name="ck_evidence_mappings_target_type",
        ),
        sa.CheckConstraint(
            "mapping_method IN ('automatic','manual','confirmed')",
            name="ck_evidence_mappings_method",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_evidence_mappings_confidence",
        ),
        Index("ix_evidence_mappings_org_id", "organization_id"),
        Index("ix_evidence_mappings_evidence_id", "payment_evidence_id"),
        Index("ix_evidence_mappings_target", "target_entity_type", "target_entity_id"),
        Index("ix_evidence_mappings_method", "mapping_method"),
        comment="Mappings between extracted evidence and payment/obligation records",
    )

    op.create_table(
        "evidence_provenance",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "payment_evidence_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "original_document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "document_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column(
            "document_checksum_sha256",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "document_uploaded_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "document_uploaded_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "ocr_attempt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "ocr_provider",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "ocr_provider_version",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "extraction_timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "extraction_schema_version",
            sa.String(16),
            nullable=False,
        ),
        sa.Column(
            "evidence_checksum_sha256",
            sa.String(64),
            nullable=False,
            comment="Checksum of the extracted evidence JSON",
        ),
        sa.Column(
            "evidence_modified",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Whether evidence has been modified after extraction",
        ),
        sa.Column(
            "last_integrity_check_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "integrity_check_result",
            sa.String(32),
            nullable=True,
            comment="verified | modified | corrupted | unavailable",
        ),
        sa.Column(
            "authenticity_indicators",
            postgresql.JSONB(),
            nullable=True,
            comment="Indicators: {'has_original_document': true, 'checksum_verified': true, 'signature_detected': false, 'known_supplier_template': false, 'source_system_verified': false}",
        ),
        sa.Column(
            "authenticity_score",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
            comment="0.0-1.0 authenticity indicator score (NOT truth verification)",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_evidence_id"],
            ["payment_evidence.id"],
            name="fk_evidence_provenance_evidence",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_document_id"],
            ["documents.id"],
            name="fk_evidence_provenance_doc",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_evidence_provenance_ocr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["document_uploaded_by_user_id"],
            ["users.id"],
            name="fk_evidence_provenance_uploader",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "integrity_check_result IS NULL OR integrity_check_result IN ('verified','modified','corrupted','unavailable')",
            name="ck_evidence_provenance_integrity",
        ),
        sa.CheckConstraint(
            "authenticity_score IS NULL OR (authenticity_score >= 0 AND authenticity_score <= 1)",
            name="ck_evidence_provenance_auth_score",
        ),
        comment="Provenance and authenticity metadata for payment evidence",
    )

    # ============================================================
    # 11. RECONCILIATION ENGINE
    # ============================================================
    op.create_table(
        "reconciliation_sessions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "financial_account_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Specific account to reconcile, NULL for all",
        ),
        sa.Column(
            "bank_statement_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Specific statement to reconcile, NULL for all pending",
        ),
        sa.Column(
            "reconciliation_type",
            sa.String(32),
            nullable=False,
            comment="payment_obligation | bank_statement | full_account | scheduled_batch",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="queued",
            comment="queued | running | completed | failed | partial",
        ),
        sa.Column(
            "initiated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="NULL for scheduled jobs",
        ),
        sa.Column(
            "config_snapshot",
            postgresql.JSONB(),
            nullable=True,
            comment="Reconciliation config used for this run",
        ),
        sa.Column(
            "total_entities_checked",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "matches_found",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "discrepancies_found",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "critical_exceptions",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_sessions_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_reconciliation_sessions_account",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_reconciliation_sessions_statement",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_reconciliation_sessions_initiator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "reconciliation_type IN ('payment_obligation','bank_statement','full_account','scheduled_batch')",
            name="ck_reconciliation_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','completed','failed','partial')",
            name="ck_reconciliation_status",
        ),
        Index("ix_reconciliation_sessions_org_id", "organization_id"),
        Index("ix_reconciliation_sessions_account_id", "financial_account_id"),
        Index("ix_reconciliation_sessions_statement_id", "bank_statement_id"),
        Index("ix_reconciliation_sessions_status", "status"),
        Index("ix_reconciliation_sessions_created_at", "created_at"),
        comment="Payment reconciliation orchestration jobs",
    )

    op.create_table(
        "reconciliation_matches",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reconciliation_session_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "primary_entity_type",
            sa.String(64),
            nullable=False,
            comment="payment_record | bank_transaction | payment_obligation",
        ),
        sa.Column(
            "primary_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "matched_entity_type",
            sa.String(64),
            nullable=False,
            comment="payment_obligation | payment_record | bank_transaction",
        ),
        sa.Column(
            "matched_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "match_type",
            sa.String(32),
            nullable=False,
            comment="exact | amount | reference | date | counterparty | composite | manual | system_suggested",
        ),
        sa.Column(
            "match_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            comment="0.0-1.0",
        ),
        sa.Column(
            "match_criteria",
            postgresql.JSONB(),
            nullable=True,
            comment="Criteria that led to this match",
        ),
        sa.Column(
            "supporting_evidence_ids",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of payment_evidence IDs supporting this match",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="proposed",
            comment="proposed | confirmed | rejected | superseded | pending_review",
        ),
        sa.Column(
            "confirmed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "rejection_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_matches_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reconciliation_session_id"],
            ["reconciliation_sessions.id"],
            name="fk_reconciliation_matches_session",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_reconciliation_matches_confirmer",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "primary_entity_type IN ('payment_record','bank_transaction','payment_obligation')",
            name="ck_recon_match_primary_type",
        ),
        sa.CheckConstraint(
            "matched_entity_type IN ('payment_obligation','payment_record','bank_transaction')",
            name="ck_recon_match_matched_type",
        ),
        sa.CheckConstraint(
            "match_type IN ('exact','amount','reference','date','counterparty','composite','manual','system_suggested')",
            name="ck_recon_match_type",
        ),
        sa.CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 1",
            name="ck_recon_match_confidence",
        ),
        sa.CheckConstraint(
            "status IN ('proposed','confirmed','rejected','superseded','pending_review')",
            name="ck_recon_match_status",
        ),
        Index("ix_recon_matches_org_id", "organization_id"),
        Index("ix_recon_matches_session_id", "reconciliation_session_id"),
        Index("ix_recon_matches_primary_entity", "primary_entity_type", "primary_entity_id"),
        Index("ix_recon_matches_matched_entity", "matched_entity_type", "matched_entity_id"),
        Index("ix_recon_matches_status", "status"),
        Index("ix_recon_matches_confidence", "match_confidence"),
        comment="Payment-to-obligation/bank-transaction match results",
    )

    op.create_table(
        "reconciliation_exceptions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reconciliation_session_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "exception_code",
            sa.String(64),
            nullable=False,
            comment="Standardized code: PAY-001, AMT-001, REF-001, DATE-001, CTP-001, EVID-001, SET-001",
        ),
        sa.Column(
            "exception_category",
            sa.String(32),
            nullable=False,
            comment="payment | amount | reference | date | counterparty | evidence | settlement",
        ),
        sa.Column(
            "severity",
            sa.String(16),
            nullable=False,
            server_default="warning",
            comment="info | warning | error | critical",
        ),
        sa.Column(
            "affected_entity_type",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "affected_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "payment_obligation_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "bank_transaction_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "title",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "source_records",
            postgresql.JSONB(),
            nullable=True,
            comment="Source records that triggered this exception",
        ),
        sa.Column(
            "conflicting_values",
            postgresql.JSONB(),
            nullable=True,
            comment="Conflicting field values: {'field': {'source_a': 'val', 'source_b': 'val'}}",
        ),
        sa.Column(
            "quantity_impact",
            sa.Numeric(precision=18, scale=6),
            nullable=True,
        ),
        sa.Column(
            "financial_impact",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "financial_impact_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "triggered_rule_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "triggered_rule_metadata",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="open",
            comment="open | acknowledged | investigating | resolved | waived | escalated | false_positive",
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_exceptions_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reconciliation_session_id"],
            ["reconciliation_sessions.id"],
            name="fk_reconciliation_exceptions_session",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_reconciliation_exceptions_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_reconciliation_exceptions_obligation",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_reconciliation_exceptions_payment",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_reconciliation_exceptions_bank_txn",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "exception_category IN ('payment','amount','reference','date','counterparty','evidence','settlement')",
            name="ck_recon_exception_category",
        ),
        sa.CheckConstraint(
            "severity IN ('info','warning','error','critical')",
            name="ck_recon_exception_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open','acknowledged','investigating','resolved','waived','escalated','false_positive')",
            name="ck_recon_exception_status",
        ),
        Index("ix_recon_exceptions_org_id", "organization_id"),
        Index("ix_recon_exceptions_session_id", "reconciliation_session_id"),
        Index("ix_recon_exceptions_po_id", "purchase_order_id"),
        Index("ix_recon_exceptions_obligation_id", "payment_obligation_id"),
        Index("ix_recon_exceptions_payment_id", "payment_record_id"),
        Index("ix_recon_exceptions_bank_txn_id", "bank_transaction_id"),
        Index("ix_recon_exceptions_category", "exception_category"),
        Index("ix_recon_exceptions_severity", "severity"),
        Index("ix_recon_exceptions_status", "status"),
        Index("ix_recon_exceptions_code", "exception_code"),
        comment="Exceptions/discrepancies detected during reconciliation",
    )

    op.create_table(
        "reconciliation_decisions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reconciliation_exception_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "decision",
            sa.String(32),
            nullable=False,
            comment="accepted | corrected | waived | escalated | deferred | false_positive | requires_additional_evidence",
        ),
        sa.Column(
            "corrected_values",
            postgresql.JSONB(),
            nullable=True,
            comment="Corrected field values if decision is 'corrected'",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "review_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "requires_follow_up",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "follow_up_due_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_decisions_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reconciliation_exception_id"],
            ["reconciliation_exceptions.id"],
            name="fk_reconciliation_decisions_exception",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_reconciliation_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('accepted','corrected','waived','escalated','deferred','false_positive','requires_additional_evidence')",
            name="ck_reconciliation_decision",
        ),
        Index("ix_recon_decisions_org_id", "organization_id"),
        Index("ix_recon_decisions_exception_id", "reconciliation_exception_id"),
        Index("ix_recon_decisions_reviewer", "reviewer_user_id"),
        comment="Human review decisions on reconciliation exceptions",
    )

    # ============================================================
    # 12. SETTLEMENT & EXCEPTIONS
    # ============================================================
    op.create_table(
        "settlement_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "settlement_status",
            sa.String(32),
            nullable=False,
            server_default="pending_verification",
            comment="pending_verification | verified | failed | disputed | requires_evidence",
        ),
        sa.Column(
            "bank_transaction_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Bank transaction confirming settlement",
        ),
        sa.Column(
            "evidence_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Payment evidence confirming settlement",
        ),
        sa.Column(
            "settled_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "settled_currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "settlement_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "value_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "settlement_fees",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "settlement_fees_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "net_settlement_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            comment="Settled amount minus fees",
        ),
        sa.Column(
            "verified_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "verification_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "is_disputed",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "dispute_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "dispute_initiated_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "dispute_resolved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "dispute_resolution",
            sa.Text(),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_settlement_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_settlement_records_payment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_settlement_records_bank_txn",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["payment_evidence.id"],
            name="fk_settlement_records_evidence",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_settlement_records_verifier",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "settlement_status IN ('pending_verification','verified','failed','disputed','requires_evidence')",
            name="ck_settlement_status",
        ),
        sa.CheckConstraint(
            "settled_amount >= 0",
            name="ck_settlement_amount_nonneg",
        ),
        Index("ix_settlement_records_org_id", "organization_id"),
        Index("ix_settlement_records_payment_id", "payment_record_id"),
        Index("ix_settlement_records_bank_txn_id", "bank_transaction_id"),
        Index("ix_settlement_records_status", "settlement_status"),
        Index("ix_settlement_records_date", "settlement_date"),
        comment="Settlement verification records",
    )

    # Refund Records
    op.create_table(
        "refund_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "refund_number",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "refund_number_normalized",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "refund_type",
            sa.String(32),
            nullable=False,
            comment="full | partial | goodwill | warranty | overpayment | duplicate_payment",
        ),
        sa.Column(
            "refund_direction",
            sa.String(16),
            nullable=False,
            comment="customer_refund | supplier_refund",
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "reason_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="requested",
            comment="requested | approved | processing | completed | failed | cancelled | rejected",
        ),
        sa.Column(
            "requested_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "approved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "processing_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "failed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "failure_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "refund_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Payment record for the refund disbursement",
        ),
        sa.Column(
            "settlement_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_refund_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_refund_records_original_payment",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_refund_records_requester",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_refund_records_approver",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["refund_payment_record_id"],
            ["payment_records.id"],
            name="fk_refund_records_refund_payment",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "refund_type IN ('full','partial','goodwill','warranty','overpayment','duplicate_payment')",
            name="ck_refund_type",
        ),
        sa.CheckConstraint(
            "refund_direction IN ('customer_refund','supplier_refund')",
            name="ck_refund_direction",
        ),
        sa.CheckConstraint(
            "status IN ('requested','approved','processing','completed','failed','cancelled','rejected')",
            name="ck_refund_status",
        ),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_refund_amount_positive",
        ),
        Index(
            "uq_refund_records_org_number",
            "organization_id",
            "refund_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_refund_records_org_id", "organization_id"),
        Index("ix_refund_records_original_payment_id", "original_payment_record_id"),
        Index("ix_refund_records_status", "status"),
        Index("ix_refund_records_direction", "refund_direction"),
        comment="Refund records",
    )

    # Reversal Records
    op.create_table(
        "reversal_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "reversal_number",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "reversal_number_normalized",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "reversal_type",
            sa.String(32),
            nullable=False,
            comment="bank_initiated | customer_requested | error_correction | fraud | duplicate | compliance",
        ),
        sa.Column(
            "amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "reason_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="initiated",
            comment="initiated | processing | completed | failed | cancelled",
        ),
        sa.Column(
            "initiated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "approved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "processing_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "failed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "failure_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "reversal_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Payment record for the reversal",
        ),
        sa.Column(
            "settlement_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reversal_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_reversal_records_original_payment",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_reversal_records_initiator",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_reversal_records_approver",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reversal_payment_record_id"],
            ["payment_records.id"],
            name="fk_reversal_records_reversal_payment",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "reversal_type IN ('bank_initiated','customer_requested','error_correction','fraud','duplicate','compliance')",
            name="ck_reversal_type",
        ),
        sa.CheckConstraint(
            "status IN ('initiated','processing','completed','failed','cancelled')",
            name="ck_reversal_status",
        ),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_reversal_amount_positive",
        ),
        Index(
            "uq_reversal_records_org_number",
            "organization_id",
            "reversal_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_reversal_records_org_id", "organization_id"),
        Index("ix_reversal_records_original_payment_id", "original_payment_record_id"),
        Index("ix_reversal_records_status", "status"),
        Index("ix_reversal_records_type", "reversal_type"),
        comment="Payment reversal records",
    )

    # Chargeback Records
    op.create_table(
        "chargeback_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "original_payment_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "chargeback_number",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "chargeback_number_normalized",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "card_network",
            sa.String(32),
            nullable=True,
            comment="visa | mastercard | amex | discover | other",
        ),
        sa.Column(
            "reason_code",
            sa.String(32),
            nullable=False,
            comment="Card network reason code (e.g., 10.4, 13.1, etc.)",
        ),
        sa.Column(
            "reason_description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "chargeback_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "chargeback_currency",
            sa.String(3),
            nullable=False,
        ),
        sa.Column(
            "chargeback_fee",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "chargeback_fee_currency",
            sa.String(3),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="received",
            comment="received | responded | won | lost | arbitration | expired",
        ),
        sa.Column(
            "chargeback_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "response_due_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "responded_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "resolved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "response_submitted",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "response_evidence_ids",
            postgresql.JSONB(),
            nullable=True,
            comment="Evidence submitted in response",
        ),
        sa.Column(
            "response_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "outcome_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Amount recovered (if won) or lost",
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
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
            onupdate=sa.text("now()"),
        ),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            nullable=False,
            default=False,
            index=True,
        ),
        sa.Column(
            "deleted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_chargeback_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_chargeback_records_original_payment",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "card_network IS NULL OR card_network IN ('visa','mastercard','amex','discover','other')",
            name="ck_chargeback_card_network",
        ),
        sa.CheckConstraint(
            "status IN ('received','responded','won','lost','arbitration','expired')",
            name="ck_chargeback_status",
        ),
        sa.CheckConstraint(
            "chargeback_amount > 0",
            name="ck_chargeback_amount_positive",
        ),
        Index(
            "uq_chargeback_records_org_number",
            "organization_id",
            "chargeback_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_chargeback_records_org_id", "organization_id"),
        Index("ix_chargeback_records_original_payment_id", "original_payment_record_id"),
        Index("ix_chargeback_records_status", "status"),
        Index("ix_chargeback_records_date", "chargeback_date"),
        Index("ix_chargeback_records_due_date", "response_due_date"),
        comment="Chargeback records (card payment disputes)",
    )

    # ============================================================
    # 13. AUDIT & LIFECYCLE
    # ============================================================
    op.create_table(
        "payment_audit_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
            comment="obligation_created | obligation_paid | payment_created | payment_approved | payment_executed | payment_settled | payment_reversed | refund_processed | refund_completed | chargeback_received | chargeback_resolved | bank_statement_imported | transaction_categorized | reconciliation_run | match_confirmed | match_rejected | exception_created | decision_made | allocation_created | allocation_reversed | settlement_verified | verification_run",
        ),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "entity_type",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "correlation_id",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "reason_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "previous_values",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "new_values",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "outcome",
            sa.String(16),
            nullable=False,
            comment="success | denied | failure",
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_payment_audit_actor",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_audit_org",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_payment_audit_outcome",
        ),
        Index("ix_payment_audit_org_time", "organization_id", "occurred_at"),
        Index("ix_payment_audit_entity_time", "entity_type", "entity_id", "occurred_at"),
        Index("ix_payment_audit_correlation", "correlation_id"),
        Index("ix_payment_audit_event_type", "event_type"),
        comment="Immutable audit trail for all payment operations",
    )

    op.create_table(
        "payment_status_history",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "entity_type",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "from_status",
            sa.String(32),
            nullable=True,
        ),
        sa.Column(
            "to_status",
            sa.String(32),
            nullable=False,
        ),
        sa.Column(
            "transition_reason",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "transitioned_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "transitioned_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_status_history_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transitioned_by_user_id"],
            ["users.id"],
            name="fk_payment_status_history_actor",
            ondelete="SET NULL",
        ),
        Index("ix_payment_status_history_org_id", "organization_id"),
        Index("ix_payment_status_history_entity", "entity_type", "entity_id"),
        Index("ix_payment_status_history_time", "transitioned_at"),
        comment="State transition history for payment entities",
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table("payment_status_history")
    op.drop_table("payment_audit_events")
    op.drop_table("chargeback_records")
    op.drop_table("reversal_records")
    op.drop_table("refund_records")
    op.drop_table("settlement_records")
    op.drop_table("reconciliation_decisions")
    op.drop_table("reconciliation_exceptions")
    op.drop_table("reconciliation_matches")
    op.drop_table("reconciliation_sessions")
    op.drop_table("evidence_provenance")
    op.drop_table("paymatch_evidence_mappings")
    op.drop_table("payment_allocation_history")
    op.drop_table("payment_allocations")
    op.drop_table("payment_record_evidence")
    # Drop FKs first
    op.drop_constraint(
        "fk_payment_records_settlement_evidence", "payment_records", type_="foreignkey"
    )
    op.drop_constraint("fk_payment_evidence_payment_record", "payment_evidence", type_="foreignkey")
    op.drop_table("payment_records")
    op.drop_table("payment_evidence")
    op.drop_table("payment_record_evidence")
    op.drop_table("payment_allocations")
    op.drop_table("payment_allocation_history")
    op.drop_table("paymatch_evidence_mappings")
    op.drop_table("evidence_provenance")
    op.drop_table("reconciliation_sessions")
    op.drop_table("reconciliation_matches")
    op.drop_table("reconciliation_exceptions")
    op.drop_table("reconciliation_decisions")
    op.drop_table("settlement_records")
    op.drop_table("refund_records")
    op.drop_table("reversal_records")
    op.drop_table("chargeback_records")
    op.drop_table("payment_audit_events")
    op.drop_table("payment_status_history")
    op.drop_table("payment_obligation_adjustments")
    op.drop_table("payment_obligations")
    op.drop_table("bank_transactions")
    op.drop_table("bank_statement_imports")
    op.drop_table("bank_statements")
    op.drop_table("categorization_rules")
    op.drop_table("transaction_categories")
    op.drop_table("payment_obligation_adjustments")
    op.drop_table("payment_obligations")
    op.drop_table("financial_account_balance_history")
    op.drop_table("financial_accounts")
    op.drop_table("categorization_rules")
    op.drop_table("transaction_categories")
