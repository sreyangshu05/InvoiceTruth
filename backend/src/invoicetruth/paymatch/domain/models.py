"""PayMatch domain models.

P11-002 through P11-003 — Payment Domain Model & Database Schema

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines the complete payment processing and financial reconciliation domain:
- Financial Accounts (bank accounts, payment gateways, cash accounts)
- Payment Obligations (liabilities from invoices, expenses, commitments)
- Payment Records (payment instructions, authorizations, evidence)
- Payment Allocations (many-to-many payment ↔ obligation mapping)
- Bank Statements & Transactions (statement import, transaction records)
- Transaction Categorization (rule-based classification)
- Payment Evidence & Provenance (evidence from statements, receipts, confirmations)
- Matching & Reconciliation (matching engine, exceptions, decisions)
- Settlement & Exceptions (settlement, refunds, reversals, chargebacks)
- Audit & Lifecycle (complete audit trail)

Key design principles:
1. Payment initiation ≠ Payment authorization ≠ Payment settlement
2. Payer debit ≠ Supplier receipt (require independent settlement evidence)
3. All monetary values use Decimal with explicit precision (Numeric(19,4) for amounts,
   Numeric(18,6) for quantities)
4. All tables tenant-scoped via organization_id with RLS
5. Soft-delete pattern on all mutable tables
6. Full provenance chain: Document → Extraction → Evidence → Mapping → Reconciliation
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    case,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, synonym

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# FINANCIAL ACCOUNTS
# =============================================================================


class FinancialAccount(Base):
    """Financial account representing a bank account, payment gateway, cash account, etc."""

    __tablename__ = "financial_accounts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal account identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Human-readable account name",
    )

    account_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="bank | payment_gateway | cash | digital_wallet | credit_card | other",
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        comment="ISO 4217 currency code",
    )

    # Account identifiers (encrypted/sensitive fields would be handled separately)
    institution_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Bank or provider name",
    )

    account_number_masked: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Masked account number (last 4 digits)",
    )

    # Account ownership & permissions
    account_owner_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Legal name on the account",
    )

    account_owner_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="organization | individual | joint",
    )

    # Account status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        comment="active | inactive | closed | frozen",
    )

    # Purpose
    purpose: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="operating | payroll | tax | savings | investment | escrow | other",
    )

    # Configuration
    is_default_for_currency: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Default account for this currency",
    )

    auto_reconcile_enabled: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        comment="Enable automatic reconciliation for this account",
    )

    # Balances (updated via reconciliation)
    current_balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Current reconciled balance",
    )

    available_balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Available balance (excl. pending)",
    )

    # Opening balance
    opening_balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Opening balance when account was added",
    )

    opening_balance_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Date of opening balance",
    )

    # Metadata
    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who created the account",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_financial_accounts_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_financial_accounts_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "account_type IN "
                "('bank','payment_gateway','cash','digital_wa"
                "llet','credit_card','other')"
            ),
            name="ck_financial_accounts_type",
        ),
        CheckConstraint(
            "status IN ('active','inactive','closed','frozen')",
            name="ck_financial_accounts_status",
        ),
        CheckConstraint(
            (
                "purpose IS NULL OR purpose IN "
                "('operating','payroll','tax','savings','inve"
                "stment','escrow','other')"
            ),
            name="ck_financial_accounts_purpose",
        ),
        CheckConstraint(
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
        {"comment": "Financial accounts (bank, gateway, cash, etc.)"},
    )


class FinancialAccountBalanceHistory(Base):
    """Historical balance snapshots for financial accounts."""

    __tablename__ = "financial_account_balance_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    financial_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    balance_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date of balance snapshot",
    )

    balance_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    available_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="reconciliation",
        comment="reconciliation | manual | import | adjustment",
    )

    source_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Reference to reconciliation job, import, etc.",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_financial_account_balance_history_account",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "financial_account_id",
            "balance_date",
            name="uq_financial_account_balance_history_account_date",
        ),
        Index("ix_financial_account_balance_history_account_id", "financial_account_id"),
        Index("ix_financial_account_balance_history_date", "balance_date"),
        {"comment": "Historical balance snapshots for financial accounts"},
    )


# =============================================================================
# PAYMENT OBLIGATIONS
# =============================================================================


class PaymentObligation(Base):
    """Payment obligation representing a liability to pay (from invoice, expense, commitment)."""

    __tablename__ = "payment_obligations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal obligation identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Source of obligation
    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="purchase_invoice | purchase_order | expense | contract | manual | recurring",
    )

    source_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source entity ID (e.g., purchase_invoice.id, purchase_order.id)",
    )

    source_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Type of source entity (e.g., purchase_invoice, purchase_order)",
    )

    # Obligation details
    obligation_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Human-readable obligation reference",
    )

    obligation_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Normalized for matching",
    )

    # Counterparty
    counterparty_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Supplier/customer entity (FK to entities)",
    )

    counterparty_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Counterparty name at time of obligation",
    )

    # Financial details
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        comment="ISO 4217 currency code",
    )

    original_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Original obligation amount",
    )

    adjusted_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Adjustments (credits, debits, write-offs)",
    )

    # Calculated
    outstanding_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="original_amount + adjusted_amount - allocated_amount",
    )

    allocated_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Amount allocated via payments",
    )

    # Dates
    obligation_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date obligation was created",
    )

    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Payment due date",
    )

    # Payment terms
    payment_terms: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="e.g., Net 30, 2/10 Net 30, immediate",
    )

    payment_terms_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Payment terms in days",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="open",
        comment="open | partially_paid | paid | overdue | disputed | cancelled | written_off",
    )

    # Dispute
    is_disputed: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    dispute_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    dispute_initiated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who created the obligation",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_obligations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["counterparty_entity_id"],
            ["entities.id"],
            name="fk_payment_obligations_counterparty",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_obligations_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "source_type IN "
                "('purchase_invoice','purchase_order','expens"
                "e','contract','manual','recurring')"
            ),
            name="ck_payment_obligations_source_type",
        ),
        CheckConstraint(
            (
                "status IN "
                "('open','partially_paid','paid','overdue','d"
                "isputed','cancelled','written_off')"
            ),
            name="ck_payment_obligations_status",
        ),
        CheckConstraint(
            "original_amount >= 0",
            name="ck_payment_obligations_original_amount",
        ),
        CheckConstraint(
            "outstanding_amount >= 0",
            name="ck_payment_obligations_outstanding_amount",
        ),
        CheckConstraint(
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
        {"comment": "Payment obligations - liabilities to pay"},
    )


class PaymentObligationAdjustment(Base):
    """Adjustments to payment obligations (credits, debits, write-offs)."""

    __tablename__ = "payment_obligation_adjustments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    adjustment_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="credit | debit | write_off | discount | penalty | interest",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Positive for credits (reduce obligation), negative for debits",
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    reference_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Credit note, debit note, etc. (FK to documents)",
    )

    reference_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    effective_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_obligation_adjustments_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_obligation_adjustments_obligation",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_payment_obligation_adjustments_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_obligation_adjustments_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "adjustment_type IN ('credit','debit','write_off','discount','penalty','interest')",
            name="ck_payment_obligation_adjustments_type",
        ),
        CheckConstraint(
            "amount != 0",
            name="ck_payment_obligation_adjustments_amount_nonzero",
        ),
        Index("ix_payment_obligation_adjustments_org_id", "organization_id"),
        Index("ix_payment_obligation_adjustments_obligation_id", "payment_obligation_id"),
        Index("ix_payment_obligation_adjustments_type", "adjustment_type"),
        Index("ix_payment_obligation_adjustments_effective_date", "effective_date"),
        {"comment": "Adjustments to payment obligations (credits, debits, write-offs)"},
    )


# =============================================================================
# PAYMENT RECORDS
# =============================================================================


class PaymentRecord(Base):
    """Payment record representing a payment instruction/authorization."""

    __tablename__ = "payment_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal payment identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    # Payment identification
    payment_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Human-readable payment reference",
    )

    payment_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Normalized for matching",
    )

    external_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="External system reference (bank ref, gateway ID, cheque #)",
    )

    external_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Payer/Payee
    payer_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Payer entity (FK to entities)",
    )

    payee_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Payee entity (FK to entities)",
    )

    # Financial details
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        comment="ISO 4217 currency code",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Payment amount",
    )

    # Payment method
    payment_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "bank_transfer | neft | rtgs | imps | upi | "
            "card | cheque | cash | gateway | wire | "
            "other"
        ),
    )

    payment_channel: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Specific channel (e.g., HDFC NEFT, Stripe, PayPal, specific bank)",
    )

    # Financial account
    financial_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source financial account (FK to financial_accounts)",
    )

    destination_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Destination account (for internal transfers)",
    )

    # Related obligations
    primary_obligation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Primary obligation this payment addresses",
    )

    # Payment dates
    payment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date payment was initiated",
    )

    value_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Value date (when funds are available)",
    )

    expected_settlement_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment=(
            "draft | pending_approval | approved | "
            "initiated | processing | authorized | failed "
            "| cancelled | settled | partially_settled | "
            "reversed | refunded | disputed | unresolved"
        ),
    )

    # Authorization
    requires_approval: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approved_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Approved amount (may differ from requested)",
    )

    # Processing
    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Settlement
    settled_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    settlement_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    settlement_evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Link to settlement evidence (bank transaction, confirmation)",
    )

    # Fees
    fees_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
        comment="Total fees deducted",
    )

    fees_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Metadata
    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    remittance_information: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Remittance advice / payment description",
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payer_entity_id"],
            ["entities.id"],
            name="fk_payment_records_payer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["payee_entity_id"],
            ["entities.id"],
            name="fk_payment_records_payee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_payment_records_financial_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["destination_account_id"],
            ["financial_accounts.id"],
            name="fk_payment_records_destination_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["primary_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_records_primary_obligation",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_payment_records_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_payment_records_creator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["settlement_evidence_id"],
            ["payment_evidence.id"],
            name="fk_payment_records_settlement_evidence",
            ondelete="SET NULL",
            use_alter=True,
        ),
        CheckConstraint(
            (
                "status IN "
                "('draft','pending_approval','approved','init"
                "iated','processing','authorized','failed','c"
                "ancelled','settled','partially_settled','rev"
                "ersed','refunded','disputed','unresolved')"
            ),
            name="ck_payment_records_status",
        ),
        CheckConstraint(
            (
                "payment_method IN "
                "('bank_transfer','neft','rtgs','imps','upi',"
                "'card','cheque','cash','gateway','wire','oth"
                "er')"
            ),
            name="ck_payment_records_method",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_payment_records_amount_positive",
        ),
        CheckConstraint(
            "fees_amount >= 0",
            name="ck_payment_records_fees_nonneg",
        ),
        CheckConstraint(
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
        {"comment": "Payment records - payment instructions and authorizations"},
    )


class PaymentRecordEvidence(Base):
    """Evidence linked to a payment record (confirmation, receipt, bank confirmation)."""

    __tablename__ = "payment_record_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    evidence_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "payment_confirmation | bank_confirmation | "
            "receipt | gateway_receipt | cheque_image | "
            "swift_mt103 | other"
        ),
    )

    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source document in DocumentHub",
    )

    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="TruthOCR job that extracted this evidence",
    )

    evidence_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    extracted_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    extracted_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    extracted_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_review",
        comment="pending_review | verified | disputed | rejected",
    )

    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    review_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_payment_record_evidence_record",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_payment_record_evidence_doc",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_payment_record_evidence_ocr",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_payment_record_evidence_reviewer",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "evidence_type IN "
                "('payment_confirmation','bank_confirmation',"
                "'receipt','gateway_receipt','cheque_image','"
                "swift_mt103','other')"
            ),
            name="ck_payment_record_evidence_type",
        ),
        CheckConstraint(
            "status IN ('pending_review','verified','disputed','rejected')",
            name="ck_payment_record_evidence_status",
        ),
        Index("ix_payment_record_evidence_record_id", "payment_record_id"),
        Index("ix_payment_record_evidence_document_id", "document_id"),
        Index("ix_payment_record_evidence_type", "evidence_type"),
        Index("ix_payment_record_evidence_status", "status"),
        {"comment": "Evidence linked to payment records"},
    )


# =============================================================================
# PAYMENT ALLOCATIONS
# =============================================================================


class PaymentAllocation(Base):
    """Allocation of a payment to one or more obligations (many-to-many)."""

    __tablename__ = "payment_allocations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_obligation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    allocated_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Amount allocated from payment to obligation",
    )

    allocation_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # If payment and obligation currencies differ
    exchange_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=12, scale=6),
        nullable=True,
        comment="Exchange rate used for allocation (payment_ccy / obligation_ccy)",
    )

    exchange_rate_source: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="ecb | fixer | manual | payment_record",
    )

    exchange_rate_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Allocation method
    allocation_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="manual",
        comment="manual | automatic | rule_based | priority_based",
    )

    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        comment="Allocation priority (higher = first)",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        comment="active | reversed | adjusted",
    )

    # Reversal
    reversed_by_allocation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    reversal_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Optional notes for this allocation",
    )

    reversed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reversed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_allocations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_payment_allocations_payment",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_payment_allocations_obligation",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reversed_by_allocation_id"],
            ["payment_allocations.id"],
            name="fk_payment_allocations_reversed_by",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["reversed_by_user_id"],
            ["users.id"],
            name="fk_payment_allocations_reverser",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "allocated_amount > 0",
            name="ck_payment_allocations_amount_positive",
        ),
        CheckConstraint(
            "status IN ('active','reversed','adjusted')",
            name="ck_payment_allocations_status",
        ),
        CheckConstraint(
            "allocation_method IN ('manual','automatic','rule_based','priority_based')",
            name="ck_payment_allocations_method",
        ),
        Index("ix_payment_allocations_org_id", "organization_id"),
        Index("ix_payment_allocations_payment_id", "payment_record_id"),
        Index("ix_payment_allocations_obligation_id", "payment_obligation_id"),
        Index("ix_payment_allocations_status", "status"),
        Index("ix_payment_allocations_priority", "priority"),
        {"comment": "Allocations of payments to obligations (many-to-many)"},
    )


class PaymentAllocationHistory(Base):
    """History of allocation changes for audit trail."""

    __tablename__ = "payment_allocation_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_allocation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="created | updated | reversed | adjusted",
    )

    previous_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_allocation_history_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_allocation_id"],
            ["payment_allocations.id"],
            name="fk_payment_allocation_history_allocation",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_payment_allocation_history_actor",
            ondelete="RESTRICT",
        ),
        Index("ix_payment_allocation_history_org_id", "organization_id"),
        Index("ix_payment_allocation_history_allocation_id", "payment_allocation_id"),
        Index("ix_payment_allocation_history_action", "action"),
        Index("ix_payment_allocation_history_changed_at", "changed_at"),
        {"comment": "History of payment allocation changes"},
    )


# =============================================================================
# BANK STATEMENTS & TRANSACTIONS
# =============================================================================


class BankStatement(Base):
    """Bank statement import record."""

    __tablename__ = "bank_statements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    financial_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    statement_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Bank's statement number",
    )

    statement_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    statement_period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # Balances
    opening_balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    closing_balance: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Import details
    import_source: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="csv | xlsx | ofx | qif | camt | pdf | api | manual",
    )

    source_file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Original file in DocumentHub",
    )

    source_file_checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="SHA-256 of original file",
    )

    import_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | processing | completed | failed | partial | rolled_back",
    )

    import_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    import_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    import_error: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Validation results
    validation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | valid | invalid | warning",
    )

    validation_errors: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of validation errors",
    )

    opening_balance_match: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
        comment="Does opening balance match expected?",
    )

    closing_balance_match: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
        comment="Does closing balance match calculated?",
    )

    debit_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    credit_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    transaction_count: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    # Processing
    imported_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_bank_statements_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_bank_statements_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_file_id"],
            ["documents.id"],
            name="fk_bank_statements_source_file",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["imported_by_user_id"],
            ["users.id"],
            name="fk_bank_statements_importer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "import_status IN "
                "('pending','processing','completed','failed'"
                ",'partial','rolled_back')"
            ),
            name="ck_bank_statements_import_status",
        ),
        CheckConstraint(
            "validation_status IN ('pending','valid','invalid','warning')",
            name="ck_bank_statements_validation_status",
        ),
        CheckConstraint(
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
        {"comment": "Bank statement imports"},
    )


class BankStatementImport(Base):
    """Import session for a bank statement (for tracking partial imports, retries)."""

    __tablename__ = "bank_statement_imports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    bank_statement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    import_attempt: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="started",
        comment=(
            "started | parsing | validating | persisting "
            "| completed | partial | failed | rolled_back"
        ),
    )

    parser_used: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="csv | xlsx | ofx | qif | camt | pdf_ocr | api",
    )

    parser_version: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    rows_processed: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    rows_succeeded: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    rows_failed: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    error_details: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rolled_back_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_bank_statement_imports_statement",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "bank_statement_id",
            "import_attempt",
            name="uq_bank_statement_imports_attempt",
        ),
        Index("ix_bank_statement_imports_statement_id", "bank_statement_id"),
        Index("ix_bank_statement_imports_status", "status"),
        {"comment": "Bank statement import sessions"},
    )


class BankTransaction(Base):
    """Individual bank transaction from a statement."""

    __tablename__ = "bank_transactions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    bank_statement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    financial_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Transaction identification
    transaction_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Bank's transaction reference (UTR, RRN, etc.)",
    )

    transaction_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    # Dates
    transaction_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Transaction date (posting date)",
    )

    value_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Value date (when funds are available)",
    )

    # Amount
    is_debit: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        comment="True for debit (outgoing), False for credit (incoming)",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Absolute amount (always positive)",
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Running balance
    balance_after: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Balance after this transaction",
    )

    # Description
    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Original transaction description",
    )

    normalized_description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Normalized description for matching",
    )

    # Counterparty
    counterparty_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    counterparty_account: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Counterparty account number (masked)",
    )

    counterparty_bank: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    counterparty_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Counterparty's reference",
    )

    # Transaction type/category
    transaction_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment=(
            "payment | receipt | fee | interest | "
            "transfer | refund | reversal | tax | payroll "
            "| unknown"
        ),
    )

    bank_category_code: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Bank's internal category code",
    )

    # Categorization
    assigned_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Assigned transaction category (FK to transaction_categories)",
    )

    categorization_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="auto | manual | rule_based | ml_suggested",
    )

    categorization_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    categorized_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    categorized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Reconciliation
    reconciliation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unmatched",
        comment="unmatched | matched | partially_matched | disputed | excluded",
    )

    matched_payment_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    matched_obligation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Metadata
    raw_data: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Original parsed row data",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    is_deleted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        index=True,
    )

    match_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    match_method: Mapped[str | None] = mapped_column(String(32), nullable=True)

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reference = synonym("transaction_reference")
    transaction_id_normalized = synonym("transaction_reference_normalized")
    running_balance = synonym("balance_after")
    category_id = synonym("assigned_category_id")

    @hybrid_property
    def direction(self) -> str:
        return "debit" if self.is_debit else "credit"

    @direction.setter
    def direction(self, value: Any) -> None:
        normalized = getattr(value, "value", value)
        self.is_debit = normalized == "debit"

    @direction.expression
    def direction(self):
        return case((self.is_debit.is_(True), "debit"), else_="credit")

    @hybrid_property
    def is_reconciled(self) -> bool:
        return self.reconciliation_status in {"matched", "partially_matched"}

    @is_reconciled.setter
    def is_reconciled(self, value: bool) -> None:
        self.reconciliation_status = "matched" if value else "unmatched"

    @is_reconciled.expression
    def is_reconciled(self):
        return self.reconciliation_status.in_(("matched", "partially_matched"))

    @property
    def categorized_by(self) -> str | None:
        return str(self.categorized_by_user_id) if self.categorized_by_user_id else None

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_bank_transactions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_bank_transactions_statement",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_bank_transactions_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assigned_category_id"],
            ["transaction_categories.id"],
            name="fk_bank_transactions_category",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["categorized_by_user_id"],
            ["users.id"],
            name="fk_bank_transactions_categorizer",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["matched_payment_record_id"],
            ["payment_records.id"],
            name="fk_bank_transactions_matched_payment",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["matched_obligation_id"],
            ["payment_obligations.id"],
            name="fk_bank_transactions_matched_obligation",
            ondelete="SET NULL",
            use_alter=True,
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_bank_transactions_amount_positive",
        ),
        CheckConstraint(
            (
                "transaction_type IS NULL OR transaction_type "
                "IN "
                "('payment','receipt','fee','interest','trans"
                "fer','refund','reversal','tax','payroll','un"
                "known')"
            ),
            name="ck_bank_transactions_type",
        ),
        CheckConstraint(
            (
                "categorization_method IS NULL OR "
                "categorization_method IN "
                "('auto','manual','rule_based','ml_suggested'"
                ")"
            ),
            name="ck_bank_transactions_cat_method",
        ),
        CheckConstraint(
            (
                "reconciliation_status IN "
                "('unmatched','matched','partially_matched','"
                "disputed','excluded')"
            ),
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
        {"comment": "Individual bank transactions from statements"},
    )


# =============================================================================
# TRANSACTION CATEGORIZATION
# =============================================================================


class TransactionCategory(Base):
    """Configurable transaction categories for classification."""

    __tablename__ = "transaction_categories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    name_normalized: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Category hierarchy
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Category type
    category_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="general",
        comment="payment | receipt | fee | tax | payroll | transfer | interest | refund | other",
    )

    # Default direction
    default_direction: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        comment="debit | credit | both",
    )

    # Rules
    keywords: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of keywords for auto-matching",
    )

    counterparty_patterns: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of counterparty name patterns (regex)",
    )

    reference_patterns: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of reference patterns (regex)",
    )

    amount_range_min: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    amount_range_max: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    # Priority (higher = evaluated first)
    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    is_system: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Built-in categories that cannot be deleted",
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_transaction_categories_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["parent_category_id"],
            ["transaction_categories.id"],
            name="fk_transaction_categories_parent",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_transaction_categories_creator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "category_type IN "
                "('payment','receipt','fee','tax','payroll','"
                "transfer','interest','refund','other','gener"
                "al')"
            ),
            name="ck_transaction_categories_type",
        ),
        CheckConstraint(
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
        {"comment": "Configurable transaction categories for classification"},
    )


class CategorizationRule(Base):
    """Explicit categorization rules (alternative to category keywords)."""

    __tablename__ = "categorization_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Conditions (all must match)
    description_contains: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    description_regex: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    counterparty_name_contains: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    counterparty_name_regex: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    reference_contains: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    reference_regex: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    amount_min: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    amount_max: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    is_debit: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Priority (higher = evaluated first)
    priority: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_categorization_rules_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["category_id"],
            ["transaction_categories.id"],
            name="fk_categorization_rules_category",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_categorization_rules_creator",
            ondelete="SET NULL",
        ),
        Index("ix_categorization_rules_org_id", "organization_id"),
        Index("ix_categorization_rules_category_id", "category_id"),
        Index("ix_categorization_rules_priority", "priority"),
        Index("ix_categorization_rules_active", "is_active"),
        {"comment": "Explicit categorization rules for transaction classification"},
    )


# =============================================================================
# PAYMENT EVIDENCE & PROVENANCE
# =============================================================================


class PaymentEvidence(Base):
    """Evidence from documents, bank statements, or external confirmations."""

    __tablename__ = "payment_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Source
    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "bank_statement | payment_confirmation | "
            "receipt | remittance_advice | gateway_report "
            "| cheque_record | swift_mt103 | other"
        ),
    )

    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source document in DocumentHub",
    )

    source_bank_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source bank transaction",
    )

    source_payment_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source payment record",
    )

    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="TruthOCR job that processed this evidence",
    )

    # Extracted key fields
    evidence_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "payment_confirmation | remittance_advice | bank_statement | receipt | invoice | other"
        ),
    )

    evidence_type_confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    # Extracted fields
    payer_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    payer_tax_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    payee_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    payee_tax_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    payment_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    payment_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    invoice_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    invoice_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    payment_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    value_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    payment_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Bank details
    bank_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    bank_account: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="extracted",
        comment="extracted | classified | mapped | verified | disputed | rejected",
    )

    # Provenance
    extraction_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="rule_based | tesseract | pdf_text | hybrid | api",
    )

    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    extraction_revision: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="SHA-256 of original document bytes",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_evidence_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["source_document_id"],
            ["documents.id"],
            name="fk_payment_evidence_document",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["source_bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_payment_evidence_bank_txn",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["source_payment_record_id"],
            ["payment_records.id"],
            name="fk_payment_evidence_payment_record",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_payment_evidence_ocr",
            ondelete="SET NULL",
            use_alter=True,
        ),
        CheckConstraint(
            (
                "source_type IN "
                "('bank_statement','payment_confirmation','re"
                "ceipt','remittance_advice','gateway_report',"
                "'cheque_record','swift_mt103','other')"
            ),
            name="ck_payment_evidence_source_type",
        ),
        CheckConstraint(
            (
                "evidence_type IN "
                "('payment_confirmation','remittance_advice',"
                "'bank_statement','receipt','invoice','other'"
                ")"
            ),
            name="ck_payment_evidence_type",
        ),
        CheckConstraint(
            "status IN ('extracted','classified','mapped','verified','disputed','rejected')",
            name="ck_payment_evidence_status",
        ),
        CheckConstraint(
            "evidence_type_confidence >= 0 AND evidence_type_confidence <= 1",
            name="ck_payment_evidence_type_conf",
        ),
        Index("ix_payment_evidence_org_id", "organization_id"),
        Index("ix_payment_evidence_document_id", "source_document_id"),
        Index("ix_payment_evidence_bank_txn_id", "source_bank_transaction_id"),
        Index("ix_payment_evidence_payment_record_id", "source_payment_record_id"),
        Index("ix_payment_evidence_type", "evidence_type"),
        Index("ix_payment_evidence_ref", "payment_reference_normalized"),
        Index("ix_payment_evidence_invoice_ref", "invoice_reference_normalized"),
        Index("ix_payment_evidence_date", "payment_date"),
        Index("ix_payment_evidence_status", "status"),
        {"comment": "Payment evidence extracted from documents via TruthOCR or bank statements"},
    )


class EvidenceMapping(Base):
    """Mapping between extracted evidence and payment/obligation records."""

    __tablename__ = "paymatch_evidence_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Target entity (polymorphic)
    target_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "payment_obligation | payment_record | "
            "bank_transaction | bank_statement | "
            "financial_account"
        ),
    )

    target_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Mapping details
    mapped_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Which extracted fields map to which target fields",
    )

    mapping_method: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="automatic",
        comment="automatic | manual | confirmed",
    )

    confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
        comment="Mapping confidence 0.0-1.0",
    )

    # Review
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    reviewer_confirmed: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
        comment="Human reviewer confirmed this mapping is correct",
    )

    reviewer_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_evidence_mappings_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_evidence_id"],
            ["payment_evidence.id"],
            name="fk_evidence_mappings_evidence",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_evidence_mappings_reviewer",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "target_entity_type IN "
                "('payment_obligation','payment_record','bank"
                "_transaction','bank_statement','financial_ac"
                "count')"
            ),
            name="ck_evidence_mappings_target_type",
        ),
        CheckConstraint(
            "mapping_method IN ('automatic','manual','confirmed')",
            name="ck_evidence_mappings_method",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_evidence_mappings_confidence",
        ),
        Index("ix_evidence_mappings_org_id", "organization_id"),
        Index("ix_evidence_mappings_evidence_id", "payment_evidence_id"),
        Index("ix_evidence_mappings_target", "target_entity_type", "target_entity_id"),
        Index("ix_evidence_mappings_method", "mapping_method"),
        {"comment": "Mappings between extracted evidence and payment/obligation records"},
    )


class EvidenceProvenance(Base):
    """Provenance and authenticity metadata for payment evidence."""

    __tablename__ = "evidence_provenance"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    payment_evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        unique=True,
    )

    # Document provenance
    original_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    document_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    document_checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    document_uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    document_uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    # OCR provenance
    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    ocr_attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    ocr_provider: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    ocr_provider_version: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    extraction_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    extraction_schema_version: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
    )

    # Integrity indicators
    evidence_checksum_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Checksum of the extracted evidence JSON",
    )

    evidence_modified: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether evidence has been modified after extraction",
    )

    last_integrity_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    integrity_check_result: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="verified | modified | corrupted | unavailable",
    )

    # Authenticity indicators (NOT proof of truth)
    authenticity_indicators: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Indicators: {'has_original_document': true, "
            "'checksum_verified': true, "
            "'signature_detected': false, "
            "'known_supplier_template': false, "
            "'source_system_verified': false}"
        ),
    )

    authenticity_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
        comment="0.0-1.0 authenticity indicator score (NOT truth verification)",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["payment_evidence_id"],
            ["payment_evidence.id"],
            name="fk_evidence_provenance_evidence",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_document_id"],
            ["documents.id"],
            name="fk_evidence_provenance_doc",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_evidence_provenance_ocr",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["document_uploaded_by_user_id"],
            ["users.id"],
            name="fk_evidence_provenance_uploader",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "integrity_check_result IS NULL OR "
                "integrity_check_result IN "
                "('verified','modified','corrupted','unavaila"
                "ble')"
            ),
            name="ck_evidence_provenance_integrity",
        ),
        CheckConstraint(
            "authenticity_score IS NULL OR (authenticity_score >= 0 AND authenticity_score <= 1)",
            name="ck_evidence_provenance_auth_score",
        ),
        {"comment": "Provenance and authenticity metadata for payment evidence"},
    )


# =============================================================================
# RECONCILIATION ENGINE
# =============================================================================


class ReconciliationSession(Base):
    """Orchestration job for payment reconciliation."""

    __tablename__ = "reconciliation_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    financial_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Specific account to reconcile, NULL for all",
    )

    bank_statement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Specific statement to reconcile, NULL for all pending",
    )

    reconciliation_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="payment_obligation | bank_statement | full_account | scheduled_batch",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="queued",
        comment="queued | running | completed | failed | partial",
    )

    initiated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="NULL for scheduled jobs",
    )

    # Configuration snapshot
    config_snapshot: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Reconciliation config used for this run",
    )

    # Results summary
    total_entities_checked: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    matches_found: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    discrepancies_found: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    critical_exceptions: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_sessions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["financial_account_id"],
            ["financial_accounts.id"],
            name="fk_reconciliation_sessions_account",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["bank_statement_id"],
            ["bank_statements.id"],
            name="fk_reconciliation_sessions_statement",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_reconciliation_sessions_initiator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "reconciliation_type IN "
                "('payment_obligation','bank_statement','full"
                "_account','scheduled_batch')"
            ),
            name="ck_reconciliation_type",
        ),
        CheckConstraint(
            "status IN ('queued','running','completed','failed','partial')",
            name="ck_reconciliation_status",
        ),
        Index("ix_reconciliation_sessions_org_id", "organization_id"),
        Index("ix_reconciliation_sessions_account_id", "financial_account_id"),
        Index("ix_reconciliation_sessions_statement_id", "bank_statement_id"),
        Index("ix_reconciliation_sessions_status", "status"),
        Index("ix_reconciliation_sessions_created_at", "created_at"),
        {"comment": "Payment reconciliation orchestration jobs"},
    )


class ReconciliationMatch(Base):
    """Payment-to-obligation/bank-transaction match result."""

    __tablename__ = "reconciliation_matches"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reconciliation_session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Matched entities
    primary_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="payment_record | bank_transaction | payment_obligation",
    )

    primary_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    matched_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="payment_obligation | payment_record | bank_transaction",
    )

    matched_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Match quality
    match_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "exact | amount | reference | date | "
            "counterparty | composite | manual | "
            "system_suggested"
        ),
    )

    match_confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        comment="0.0-1.0",
    )

    match_criteria: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Criteria that led to this match",
    )

    # Evidence
    supporting_evidence_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of payment_evidence IDs supporting this match",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="proposed",
        comment="proposed | confirmed | rejected | superseded | pending_review",
    )

    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_matches_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reconciliation_session_id"],
            ["reconciliation_sessions.id"],
            name="fk_reconciliation_matches_session",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_reconciliation_matches_confirmer",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "primary_entity_type IN ('payment_record','bank_transaction','payment_obligation')",
            name="ck_recon_match_primary_type",
        ),
        CheckConstraint(
            "matched_entity_type IN ('payment_obligation','payment_record','bank_transaction')",
            name="ck_recon_match_matched_type",
        ),
        CheckConstraint(
            (
                "match_type IN "
                "('exact','amount','reference','date','counte"
                "rparty','composite','manual','system_suggest"
                "ed')"
            ),
            name="ck_recon_match_type",
        ),
        CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 1",
            name="ck_recon_match_confidence",
        ),
        CheckConstraint(
            "status IN ('proposed','confirmed','rejected','superseded','pending_review')",
            name="ck_recon_match_status",
        ),
        Index("ix_recon_matches_org_id", "organization_id"),
        Index("ix_recon_matches_session_id", "reconciliation_session_id"),
        Index("ix_recon_matches_primary_entity", "primary_entity_type", "primary_entity_id"),
        Index("ix_recon_matches_matched_entity", "matched_entity_type", "matched_entity_id"),
        Index("ix_recon_matches_status", "status"),
        Index("ix_recon_matches_confidence", "match_confidence"),
        {"comment": "Payment-to-obligation/bank-transaction match results"},
    )


class ReconciliationException(Base):
    """Exceptions/discrepancies detected during reconciliation."""

    __tablename__ = "reconciliation_exceptions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reconciliation_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Exception classification
    exception_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "Standardized code: PAY-001, AMT-001, REF-001, DATE-001, CTP-001, EVID-001, SET-001"
        ),
    )

    exception_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="payment | amount | reference | date | counterparty | evidence | settlement",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="warning",
        comment="info | warning | error | critical",
    )

    # Affected entities
    affected_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    affected_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    purchase_order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    payment_obligation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    payment_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    bank_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Details
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    # Source of exception
    source_records: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Source records that triggered this exception",
    )

    conflicting_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Conflicting field values: {'field': {'source_a': 'val', 'source_b': 'val'}}",
    )

    # Quantifiable impact
    quantity_impact: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=True,
    )

    financial_impact: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    financial_impact_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Rule
    triggered_rule_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    triggered_rule_metadata: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="open",
        comment=(
            "open | acknowledged | investigating | resolved | waived | escalated | false_positive"
        ),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_exceptions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reconciliation_session_id"],
            ["reconciliation_sessions.id"],
            name="fk_reconciliation_exceptions_session",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_reconciliation_exceptions_po",
            ondelete="SET NULL",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["payment_obligation_id"],
            ["payment_obligations.id"],
            name="fk_reconciliation_exceptions_obligation",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_reconciliation_exceptions_payment",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_reconciliation_exceptions_bank_txn",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "exception_category IN "
                "('payment','amount','reference','date','coun"
                "terparty','evidence','settlement')"
            ),
            name="ck_recon_exception_category",
        ),
        CheckConstraint(
            "severity IN ('info','warning','error','critical')",
            name="ck_recon_exception_severity",
        ),
        CheckConstraint(
            (
                "status IN "
                "('open','acknowledged','investigating','reso"
                "lved','waived','escalated','false_positive')"
            ),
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
        {"comment": "Exceptions/discrepancies detected during reconciliation"},
    )


class ReconciliationDecision(Base):
    """Human review decision on a reconciliation exception."""

    __tablename__ = "reconciliation_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reconciliation_exception_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "accepted | corrected | waived | escalated | "
            "deferred | false_positive | "
            "requires_additional_evidence"
        ),
    )

    corrected_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Corrected field values if decision is 'corrected'",
    )

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    review_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    requires_follow_up: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    follow_up_due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reconciliation_decisions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reconciliation_exception_id"],
            ["reconciliation_exceptions.id"],
            name="fk_reconciliation_decisions_exception",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_reconciliation_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "decision IN "
                "('accepted','corrected','waived','escalated'"
                ",'deferred','false_positive','requires_addit"
                "ional_evidence')"
            ),
            name="ck_reconciliation_decision",
        ),
        Index("ix_recon_decisions_org_id", "organization_id"),
        Index("ix_recon_decisions_exception_id", "reconciliation_exception_id"),
        Index("ix_recon_decisions_reviewer", "reviewer_user_id"),
        {"comment": "Human review decisions on reconciliation exceptions"},
    )


# =============================================================================
# SETTLEMENT & EXCEPTIONS
# =============================================================================


class SettlementRecord(Base):
    """Settlement verification record."""

    __tablename__ = "settlement_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Settlement verification
    settlement_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_verification",
        comment="pending_verification | verified | failed | disputed | requires_evidence",
    )

    # Evidence
    bank_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Bank transaction confirming settlement",
    )

    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Payment evidence confirming settlement",
    )

    # Settlement details
    settled_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    settled_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    settlement_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    value_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Fees
    settlement_fees: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    settlement_fees_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    net_settlement_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        comment="Settled amount minus fees",
    )

    # Verification
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    verification_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Dispute
    is_disputed: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    dispute_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    dispute_initiated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    dispute_resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    dispute_resolution: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_settlement_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["payment_record_id"],
            ["payment_records.id"],
            name="fk_settlement_records_payment",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["bank_transaction_id"],
            ["bank_transactions.id"],
            name="fk_settlement_records_bank_txn",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["evidence_id"],
            ["payment_evidence.id"],
            name="fk_settlement_records_evidence",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["verified_by_user_id"],
            ["users.id"],
            name="fk_settlement_records_verifier",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "settlement_status IN "
                "('pending_verification','verified','failed',"
                "'disputed','requires_evidence')"
            ),
            name="ck_settlement_status",
        ),
        CheckConstraint(
            "settled_amount >= 0",
            name="ck_settlement_amount_nonneg",
        ),
        Index("ix_settlement_records_org_id", "organization_id"),
        Index("ix_settlement_records_payment_id", "payment_record_id"),
        Index("ix_settlement_records_bank_txn_id", "bank_transaction_id"),
        Index("ix_settlement_records_status", "settlement_status"),
        Index("ix_settlement_records_date", "settlement_date"),
        {"comment": "Settlement verification records"},
    )


class RefundRecord(Base):
    """Refund record (customer refund or supplier refund)."""

    __tablename__ = "refund_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Original payment
    original_payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Refund details
    refund_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    refund_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    refund_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="full | partial | goodwill | warranty | overpayment | duplicate_payment",
    )

    refund_direction: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="customer_refund | supplier_refund",
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Reason
    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="requested",
        comment="requested | approved | processing | completed | failed | cancelled | rejected",
    )

    # Authorization
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Processing
    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failure_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Settlement
    refund_payment_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Payment record for the refund disbursement",
    )

    settlement_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_refund_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_refund_records_original_payment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_refund_records_requester",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_refund_records_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["refund_payment_record_id"],
            ["payment_records.id"],
            name="fk_refund_records_refund_payment",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "refund_type IN "
                "('full','partial','goodwill','warranty','ove"
                "rpayment','duplicate_payment')"
            ),
            name="ck_refund_type",
        ),
        CheckConstraint(
            "refund_direction IN ('customer_refund','supplier_refund')",
            name="ck_refund_direction",
        ),
        CheckConstraint(
            (
                "status IN "
                "('requested','approved','processing','comple"
                "ted','failed','cancelled','rejected')"
            ),
            name="ck_refund_status",
        ),
        CheckConstraint(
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
        {"comment": "Refund records"},
    )


class ReversalRecord(Base):
    """Payment reversal record."""

    __tablename__ = "reversal_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Original payment
    original_payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Reversal details
    reversal_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    reversal_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    reversal_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "bank_initiated | customer_requested | "
            "error_correction | fraud | duplicate | "
            "compliance"
        ),
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Reason
    reason: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="initiated",
        comment="initiated | processing | completed | failed | cancelled",
    )

    # Authorization
    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Processing
    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    failure_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Settlement
    reversal_payment_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Payment record for the reversal",
    )

    settlement_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Metadata
    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_reversal_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_reversal_records_original_payment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_reversal_records_initiator",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_reversal_records_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["reversal_payment_record_id"],
            ["payment_records.id"],
            name="fk_reversal_records_reversal_payment",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "reversal_type IN "
                "('bank_initiated','customer_requested','erro"
                "r_correction','fraud','duplicate','complianc"
                "e')"
            ),
            name="ck_reversal_type",
        ),
        CheckConstraint(
            "status IN ('initiated','processing','completed','failed','cancelled')",
            name="ck_reversal_status",
        ),
        CheckConstraint(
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
        {"comment": "Payment reversal records"},
    )


class ChargebackRecord(Base):
    """Chargeback record (card payment disputes)."""

    __tablename__ = "chargeback_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Original payment
    original_payment_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Chargeback details
    chargeback_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    chargeback_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Card network
    card_network: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="visa | mastercard | amex | discover | other",
    )

    # Reason
    reason_code: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Card network reason code (e.g., 10.4, 13.1, etc.)",
    )

    reason_description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Amounts
    chargeback_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    chargeback_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    # Fees
    chargeback_fee: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    chargeback_fee_currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="received",
        comment="received | responded | won | lost | arbitration | expired",
    )

    # Dates
    chargeback_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    response_due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    responded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Response
    response_submitted: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    response_evidence_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Evidence submitted in response",
    )

    response_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Outcome
    outcome_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Amount recovered (if won) or lost",
    )

    # Metadata
    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_chargeback_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_payment_record_id"],
            ["payment_records.id"],
            name="fk_chargeback_records_original_payment",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "card_network IS NULL OR card_network IN "
                "('visa','mastercard','amex','discover','othe"
                "r')"
            ),
            name="ck_chargeback_card_network",
        ),
        CheckConstraint(
            "status IN ('received','responded','won','lost','arbitration','expired')",
            name="ck_chargeback_status",
        ),
        CheckConstraint(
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
        {"comment": "Chargeback records (card payment disputes)"},
    )


# =============================================================================
# AUDIT & LIFECYCLE
# =============================================================================


class PaymentAuditEvent(Base):
    """Immutable audit trail for all payment operations."""

    __tablename__ = "payment_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "obligation_created | obligation_paid | "
            "payment_created | payment_approved | "
            "payment_executed | payment_settled | "
            "payment_reversed | refund_processed | "
            "refund_completed | chargeback_received | "
            "chargeback_resolved | "
            "bank_statement_imported | "
            "transaction_categorized | reconciliation_run "
            "| match_confirmed | match_rejected | "
            "exception_created | decision_made | "
            "allocation_created | allocation_reversed | "
            "settlement_verified | verification_run"
        ),
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    previous_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_values: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_payment_audit_actor",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_audit_org",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_payment_audit_outcome",
        ),
        Index("ix_payment_audit_org_time", "organization_id", "occurred_at"),
        Index("ix_payment_audit_entity_time", "entity_type", "entity_id", "occurred_at"),
        Index("ix_payment_audit_correlation", "correlation_id"),
        Index("ix_payment_audit_event_type", "event_type"),
        {"comment": "Immutable audit trail for all payment operations"},
    )


class PaymentStatusHistory(Base):
    """State transition history for payment entities."""

    __tablename__ = "payment_status_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    from_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    to_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    transition_reason: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    transitioned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    transitioned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    transition_metadata: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_payment_status_history_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["transitioned_by_user_id"],
            ["users.id"],
            name="fk_payment_status_history_actor",
            ondelete="SET NULL",
        ),
        Index("ix_payment_status_history_org_id", "organization_id"),
        Index("ix_payment_status_history_entity", "entity_type", "entity_id"),
        Index("ix_payment_status_history_time", "transitioned_at"),
        {"comment": "State transition history for payment entities"},
    )


# =============================================================================
# EXPORTS
# =============================================================================

__all__ = [
    # Financial Accounts
    "FinancialAccount",
    "FinancialAccountBalanceHistory",
    # Payment Obligations
    "PaymentObligation",
    "PaymentObligationAdjustment",
    # Payment Records
    "PaymentRecord",
    "PaymentRecordEvidence",
    # Payment Allocations
    "PaymentAllocation",
    "PaymentAllocationHistory",
    # Bank Statements & Transactions
    "BankStatement",
    "BankStatementImport",
    "BankTransaction",
    # Transaction Categorization
    "TransactionCategory",
    "CategorizationRule",
    # Payment Evidence
    "PaymentEvidence",
    "EvidenceMapping",
    "EvidenceProvenance",
    # Reconciliation Engine
    "ReconciliationSession",
    "ReconciliationMatch",
    "ReconciliationException",
    "ReconciliationDecision",
    # Settlement & Exceptions
    "SettlementRecord",
    "RefundRecord",
    "ReversalRecord",
    "ChargebackRecord",
    # Audit & Lifecycle
    "PaymentAuditEvent",
    "PaymentStatusHistory",
]
