"""P19-004: Invoicing, Payments, Financial Ledger

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-17

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

# revision identifiers, used by Alembic.
revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # =========================================================================
    # ENUM TYPES
    # =========================================================================
    
    # Invoice status enum
    invoice_status_enum = postgresql.ENUM(
        "draft",
        "open",
        "paid",
        "partially_paid",
        "void",
        "uncollectible",
        "credit_note",
        name="invoice_status",
        create_type=False,
    )
    invoice_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Credit note status enum
    credit_note_status_enum = postgresql.ENUM(
        "draft",
        "issued",
        "applied",
        "voided",
        name="credit_note_status",
        create_type=False,
    )
    credit_note_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Credit note reason enum
    credit_note_reason_enum = postgresql.ENUM(
        "refund",
        "cancellation",
        "proration",
        "dispute",
        "goodwill",
        "billing_error",
        "price_adjustment",
        name="credit_note_reason",
        create_type=False,
    )
    credit_note_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment attempt status enum
    payment_attempt_status_enum = postgresql.ENUM(
        "initiated",
        "pending",
        "authorized",
        "captured",
        "processing",
        "settled",
        "failed",
        "refunded",
        "cancelled",
        "disputed",
        name="payment_attempt_status",
        create_type=False,
    )
    payment_attempt_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment failure reason enum
    payment_failure_reason_enum = postgresql.ENUM(
        "insufficient_funds",
        "card_expired",
        "card_declined",
        "processing_error",
        "fraud_suspected",
        "cancelled_by_customer",
        "insufficient_permissions",
        "invalid_payment_method",
        name="payment_failure_reason",
        create_type=False,
    )
    payment_failure_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Refund status enum
    refund_status_enum = postgresql.ENUM(
        "pending",
        "processing",
        "succeeded",
        "failed",
        "cancelled",
        name="refund_status",
        create_type=False,
    )
    refund_status_enum.create(op.get_bind(), checkfirst=True)
    
    # Refund reason enum
    refund_reason_enum = postgresql.ENUM(
        "customer_request",
        "duplicate_charge",
        "fraudulent",
        "service_not_delivered",
        "billing_error",
        "goodwill",
        name="refund_reason",
        create_type=False,
    )
    refund_reason_enum.create(op.get_bind(), checkfirst=True)
    
    # Billing ledger entry type enum
    ledger_entry_type_enum = postgresql.ENUM(
        "invoice_issued",
        "payment_received",
        "payment_failed",
        "refund_issued",
        "credit_note_issued",
        "adjustment",
        "proration_charge",
        "proration_credit",
        "write_off",
        name="ledger_entry_type",
        create_type=False,
    )
    ledger_entry_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Ledger entry direction enum
    ledger_direction_enum = postgresql.ENUM(
        "debit",
        "credit",
        name="ledger_direction",
        create_type=False,
    )
    ledger_direction_enum.create(op.get_bind(), checkfirst=True)
    
    # Tax type enum
    tax_type_enum = postgresql.ENUM(
        "cgst",
        "sgst",
        "igst",
        "vat",
        "gst",
        name="tax_type",
        create_type=False,
    )
    tax_type_enum.create(op.get_bind(), checkfirst=True)
    
    # Tax behavior enum
    tax_behavior_enum = postgresql.ENUM(
        "exclusive",
        "inclusive",
        "unspecified",
        name="tax_behavior",
        create_type=False,
    )
    tax_behavior_enum.create(op.get_bind(), checkfirst=True)
    
    # Payment attempt status enum (reusing from 0030)
    # Payment attempt status enum
    # payment_attempt_status_enum already created
    
    # =========================================================================
    # INVOICING TABLES
    # =========================================================================
    
    # Invoices
    op.create_table(
        "invoices",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("invoice_number", sa.String(50), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("status", postgresql.ENUM("draft", "open", "paid", "partially_paid", "void", "uncollectible", "credit_note", name="invoice_status", create_type=False), nullable=False, default="draft"),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("subtotal", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("discount_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("tax_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("total_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("amount_paid", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("amount_due", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("tax_inclusive", sa.Boolean(), nullable=False, default=False),
        sa.Column("tax_rates", JSONB, nullable=True),
        sa.Column("billing_address_snapshot", JSONB, nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("pdf_generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pdf_url", sa.String(512), nullable=True),
        sa.Column("pdf_version", sa.Integer(), nullable=False, default=1),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_invoices_billing_account", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_invoices_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_invoices_subscription", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_invoices_creator", ondelete="SET NULL"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_invoices_currency"),
        sa.CheckConstraint("total_amount >= 0", name="ck_invoices_total_positive"),
        sa.CheckConstraint("amount_due >= 0", name="ck_invoices_due_nonnegative"),
        sa.UniqueConstraint("organization_id", "sequence_number", name="uq_invoice_seq"),
        sa.Index("ix_invoices_billing_account_status", "billing_account_id", "status"),
        sa.Index("ix_invoices_org_status", "organization_id", "status"),
        sa.Index("ix_invoices_due_date", "due_date"),
        sa.Index("ix_invoices_subscription", "subscription_id"),
        sa.Index("ix_invoices_number", "invoice_number"),
        comment="Customer-facing invoices",
    )
    
    # Invoice Lines
    op.create_table(
        "invoice_lines",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("price_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("price_version", sa.Integer(), nullable=True),
        sa.Column("plan_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("detail", JSONB, nullable=True),
        sa.Column("quantity", sa.Numeric(19, 4), nullable=False, default=1),
        sa.Column("unit_price", sa.Numeric(19, 4), nullable=False),
        sa.Column("discount_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("discount_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False, default=0),
        sa.Column("tax_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("tax_type", sa.String(20), nullable=True),
        sa.Column("taxable", sa.Boolean(), nullable=False, default=True),
        sa.Column("line_subtotal", sa.Numeric(19, 4), nullable=False),
        sa.Column("line_total", sa.Numeric(19, 4), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_invoice_lines_invoice", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["price_id"], ["prices.id"], name="fk_invoice_lines_price", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], name="fk_invoice_lines_plan", ondelete="SET NULL"),
        sa.CheckConstraint("quantity > 0", name="ck_invoice_lines_quantity_positive"),
        sa.Index("ix_invoice_lines_invoice", "invoice_id"),
        comment="Line items on an invoice",
    )
    
    # Invoice Taxes (detailed tax breakdown)
    op.create_table(
        "invoice_taxes",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("line_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("tax_type", postgresql.ENUM("cgst", "sgst", "igst", "vat", "gst", name="tax_type", create_type=False), nullable=False),
        sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("taxable_amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("jurisdiction", sa.String(100), nullable=True),
        sa.Column("tax_code", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_invoice_taxes_invoice", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["line_id"], ["invoice_lines.id"], name="fk_invoice_taxes_line", ondelete="SET NULL"),
        sa.Index("ix_invoice_taxes_invoice", "invoice_id"),
        comment="Detailed tax breakdown for invoices",
    )
    
    # Credit Notes
    op.create_table(
        "credit_notes",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("credit_number", sa.String(50), nullable=False),
        sa.Column("reason", postgresql.ENUM("refund", "cancellation", "proration", "dispute", "goodwill", "billing_error", "price_adjustment", name="credit_note_reason", create_type=False), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("total_amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("status", postgresql.ENUM("draft", "issued", "applied", "voided", name="credit_note_status", create_type=False), nullable=False, default="draft"),
        sa.Column("applied_amount", sa.Numeric(19, 4), nullable=False, default=0),
        sa.Column("remaining_amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_credit_notes_invoice", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_credit_notes_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_credit_notes_account", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_credit_notes_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_credit_notes_currency"),
        sa.CheckConstraint("amount > 0", name="ck_credit_notes_amount_positive"),
        sa.UniqueConstraint("credit_number", name="uq_credit_note_number"),
        sa.Index("ix_credit_notes_invoice", "invoice_id"),
        sa.Index("ix_credit_notes_status", "status"),
        comment="Credit notes for refunds and adjustments",
    )
    
    # Credit Note Applications (tracking what invoices a credit note was applied to)
    op.create_table(
        "credit_note_applications",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("credit_note_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("amount_applied", sa.Numeric(19, 4), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["credit_note_id"], ["credit_notes.id"], name="fk_cn_applications_credit_note", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_cn_applications_invoice", ondelete="RESTRICT"),
        sa.UniqueConstraint("credit_note_id", "invoice_id", name="uq_credit_note_application"),
        comment="Tracks which invoices a credit note was applied to",
    )
    
    # =========================================================================
    # PAYMENT TABLES
    # =========================================================================
    
    # Payment Attempts
    op.create_table(
        "payment_attempts",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("billing_account_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_payment_id", sa.String(255), nullable=True),
        sa.Column("provider_transaction_id", sa.String(255), nullable=True),
        sa.Column("provider_payment_method_id", sa.String(255), nullable=True),
        sa.Column("status", postgresql.ENUM("initiated", "pending", "authorized", "captured", "processing", "settled", "failed", "refunded", "cancelled", "disputed", name="payment_attempt_status", create_type=False), nullable=False, default="initiated"),
        sa.Column("failure_code", sa.String(50), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.String(100), nullable=True),
        sa.Column("idempotency_key", sa.String(256), nullable=False),
        sa.Column("initiated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("authorized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_retry", sa.Boolean(), nullable=False, default=False),
        sa.Column("parent_attempt_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("retry_number", sa.Integer(), nullable=False, default=0),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["billing_account_id"], ["billing_accounts.id"], name="fk_payment_attempts_account", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_payment_attempts_subscription", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_payment_attempts_invoice", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["parent_attempt_id"], ["payment_attempts.id"], name="fk_payment_attempts_parent", ondelete="SET NULL"),
        sa.UniqueConstraint("idempotency_key", name="uq_payment_attempt_idempotency"),
        sa.Index("ix_payment_attempts_account_status", "billing_account_id", "status"),
        sa.Index("ix_payment_attempts_invoice", "invoice_id"),
        sa.Index("ix_payment_attempts_provider", "provider", "provider_payment_id"),
        sa.Index("ix_payment_attempts_status_time", "status", "initiated_at"),
        comment="Record of every payment attempt",
    )
    
    # Refunds
    op.create_table(
        "refunds",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("payment_attempt_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("invoice_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("credit_note_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("reason", postgresql.ENUM("customer_request", "duplicate_charge", "fraudulent", "service_not_delivered", "billing_error", "goodwill", name="refund_reason", create_type=False), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("provider_refund_id", sa.String(255), nullable=True),
        sa.Column("status", postgresql.ENUM("pending", "processing", "succeeded", "failed", "cancelled", name="refund_status", create_type=False), nullable=False, default="pending"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("initiated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["payment_attempt_id"], ["payment_attempts.id"], name="fk_refunds_payment_attempt", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], name="fk_refunds_invoice", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["credit_note_id"], ["credit_notes.id"], name="fk_refunds_credit_note", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_refunds_creator", ondelete="RESTRICT"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_refunds_currency"),
        sa.CheckConstraint("amount > 0", name="ck_refunds_amount_positive"),
        sa.Index("ix_refunds_payment_attempt", "payment_attempt_id"),
        sa.Index("ix_refunds_invoice", "invoice_id"),
        sa.Index("ix_refunds_status", "status"),
        comment="Refund records",
    )
    
    # =========================================================================
    # FINANCIAL LEDGER
    # =========================================================================
    
    # Billing Ledger (Append-only, Immutable)
    op.create_table(
        "billing_ledger",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organization_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("entry_type", postgresql.ENUM(
            "invoice_issued", "payment_received", "payment_failed",
            "refund_issued", "credit_note_issued", "adjustment",
            "proration_charge", "proration_credit", "write_off",
            name="ledger_entry_type"
        , create_type=False), nullable=False),
        sa.Column("amount", sa.Numeric(19, 4), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("direction", postgresql.ENUM("debit", "credit", name="ledger_direction", create_type=False), nullable=False),
        sa.Column("reference_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("reference_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("balance_after", sa.Numeric(19, 4), nullable=False),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_by", PG_UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_billing_ledger_org", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_billing_ledger_creator", ondelete="SET NULL"),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_ledger_currency"),
        sa.CheckConstraint("amount > 0", name="ck_ledger_amount_positive"),
        sa.Index("ix_ledger_org_date", "organization_id", "created_at"),
        sa.Index("ix_ledger_reference", "reference_id", "reference_type"),
        sa.Index("ix_ledger_type_date", "entry_type", "created_at"),
        comment="Immutable financial transaction ledger (append-only)",
    )
    
    # =========================================================================
    # DUNNING TABLES
    # =========================================================================
    
    # Dunning Policies
    op.create_table(
        "dunning_policies",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("grace_period_days", sa.Integer(), nullable=False, default=7),
        sa.Column("retry_schedule", JSONB, nullable=False, default=[]),
        sa.Column("max_retries", sa.Integer(), nullable=False, default=3),
        sa.Column("escalation_action", postgresql.ENUM("suspend", "cancel", "notify_admin", name="dunning_escalation_action", create_type=False), nullable=False, default="suspend"),
        sa.Column("escalation_after_retries", sa.Integer(), nullable=False, default=3),
        sa.Column("notification_template", sa.String(100), nullable=True),
        sa.Column("notify_customer", sa.Boolean(), nullable=False, default=True),
        sa.Column("notify_admin", sa.Boolean(), nullable=False, default=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, default=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.CheckConstraint("grace_period_days >= 0", name="ck_dunning_grace_positive"),
        sa.CheckConstraint("max_retries >= 0", name="ck_dunning_max_retries_positive"),
        sa.Index("ix_dunning_policies_default", "is_default"),
        comment="Configurable dunning workflow policies",
    )
    
    # Dunning Events
    op.create_table(
        "dunning_events",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("subscription_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("policy_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", postgresql.ENUM("scheduled", "sent", "payment_received", "failed", "escalated", "resolved", "exhausted", name="dunning_event_status", create_type=False), nullable=False, default="scheduled"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payment_attempt_id", PG_UUID(as_uuid=True), nullable=True),
        sa.Column("meta_data", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"), onupdate=sa.text("now()")),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"], name="fk_dunning_events_subscription", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["policy_id"], ["dunning_policies.id"], name="fk_dunning_events_policy", ondelete="RESTRICT"),
        sa.Index("ix_dunning_events_subscription", "subscription_id"),
        sa.Index("ix_dunning_events_status_time", "status", "scheduled_at"),
        sa.Index("ix_dunning_events_next_retry", "next_retry_at"),
        comment="Dunning events for subscriptions",
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("dunning_events")
    op.drop_table("dunning_policies")
    op.drop_table("credit_note_applications")
    op.drop_table("credit_notes")
    op.drop_table("billing_ledger")
    op.drop_table("refunds")
    op.drop_table("payment_attempts")
    op.drop_table("invoice_taxes")
    op.drop_table("invoice_lines")
    op.drop_table("invoices")
    
    # Drop enums
    enum_names = [
        "credit_note_reason",
        "credit_note_status",
        "invoice_status",
        "refund_reason",
        "refund_status",
        "payment_failure_reason",
        "payment_attempt_status",
        "ledger_direction",
        "ledger_entry_type",
        "tax_type",
        "tax_behavior",
        "dunning_escalation_action",
        "dunning_event_status",
        "dunning_policy_status",
    ]
    
    bind = op.get_bind()
    for enum_name in enum_names:
        postgresql.ENUM(name=enum_name, create_type=False).drop(bind, checkfirst=True)