"""PurchaseVerify domain models.

P09-002 through P09-003 — Procurement Domain Model & Database Schema

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines the complete procurement domain:
- Purchase Requisition (pre-PO request)
- Purchase Order (core procurement document)
- Purchase Order Items (line items)
- Purchase Order Revisions (version history)
- Supplier Quotations
- Purchase Invoices (from TruthOCR)
- Invoice Items
- Invoice-PO Matches
- PO-Invoice Matches (matching engine results)
- Goods Receipts (delivery evidence)
- Three-Way Matches (PO + Invoice + Receipt)
- Verification Findings & Decisions
- Discrepancies & Resolutions
- Audit Trail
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
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType


class PurchaseRequisition(Base):
    """Pre-PO request for procurement.

    A requisition is an internal request to purchase goods/services.
    It may be converted to a Purchase Order after approval.
    """

    __tablename__ = "purchase_requisitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal requisition identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    requester_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who requested the purchase",
    )

    department: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Requesting department or business unit",
    )

    requested_supplier_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Supplier name if known at request time",
    )

    requested_supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Supplier entity ID if known (FK to entities)",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment="draft | submitted | approved | rejected | converted_to_po | cancelled",
    )

    requested_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        comment="When the purchase is needed by",
    )

    business_justification: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Business justification for the purchase",
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    converted_to_po_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="PO created from this requisition",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        comment="Requisition creation timestamp",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
        onupdate=sa.text("now()"),
        comment="Last update timestamp",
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
            name="fk_purchase_requisitions_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["requester_user_id"],
            ["users.id"],
            name="fk_purchase_requisitions_requester",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_supplier_id"],
            ["entities.id"],
            name="fk_purchase_requisitions_requested_supplier",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_purchase_requisitions_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["converted_to_po_id"],
            ["purchase_orders.id"],
            name="fk_purchase_requisitions_converted_po",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN ('draft', 'submitted', 'approved', "
                "'rejected', 'converted_to_po', 'cancelled')"
            ),
            name="ck_purchase_requisitions_status",
        ),
        CheckConstraint(
            "requested_date >= created_at",
            name="ck_purchase_requisitions_requested_date",
        ),
        Index("ix_purchase_requisitions_organization_id", "organization_id"),
        Index("ix_purchase_requisitions_requester_user_id", "requester_user_id"),
        Index("ix_purchase_requisitions_status", "status"),
        Index("ix_purchase_requisitions_requested_supplier_id", "requested_supplier_id"),
        Index("ix_purchase_requisitions_created_at", "created_at"),
        {"comment": "Purchase requisitions - pre-PO requests for procurement"},
    )

    def __repr__(self) -> str:
        return f"<PurchaseRequisition id={self.id} status={self.status}>"


class PurchaseRequisitionItem(Base):
    """Line items for a purchase requisition."""

    __tablename__ = "purchase_requisition_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    requisition_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    item_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    description: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    unit_of_measure: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    estimated_unit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    estimated_total: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="quantity * estimated_unit_price (computed)",
    )

    item_category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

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
            ["requisition_id"],
            ["purchase_requisitions.id"],
            name="fk_purchase_requisition_items_requisition",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_purchase_requisition_items_quantity_positive",
        ),
        CheckConstraint(
            "estimated_unit_price IS NULL OR estimated_unit_price >= 0",
            name="ck_purchase_requisition_items_price_nonneg",
        ),
        Index("ix_purchase_requisition_items_requisition_id", "requisition_id"),
        {"comment": "Line items for purchase requisitions"},
    )

    def __repr__(self) -> str:
        return (
            f"<PurchaseRequisitionItem id={self.id} req="
            f"{self.requisition_id} line={self.line_number}>"
        )


class PurchaseOrder(Base):
    """Core purchase order entity.

    A purchase order is a formal document issued to a supplier
    committing to purchase goods/services under specified terms.
    """

    __tablename__ = "purchase_orders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal PO identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    requisition_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source requisition if created from one",
    )

    po_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Human-readable PO number",
    )

    revision_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
        comment="Revision number (1 = original)",
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Supplier entity (FK to entities)",
    )

    buyer_organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Buying organization (tenant)",
    )

    issued_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who issued the PO",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment=(
            "draft | submitted | pending_approval | "
            "approved | issued | acknowledged | "
            "partially_invoiced | fully_invoiced | "
            "partially_received | fully_received | closed "
            "| cancelled"
        ),
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        comment="ISO 4217 currency code",
    )

    issue_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )

    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    delivery_address: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    billing_address: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    payment_terms: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    incoterms: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    currency_exchange_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=8),
        nullable=True,
        comment="Exchange rate to base currency (if multi-currency)",
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    currency_code: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        comment="ISO 4217 currency code",
    )

    supplier_contact_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    supplier_contact_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    supplier_contact_phone: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    buyer_contact_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    buyer_contact_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    internal_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Internal notes not visible to supplier",
    )

    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    cancelled_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    cancellation_reason: Mapped[str | None] = mapped_column(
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
        server_default=text("now()"),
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
            name="fk_purchase_orders_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_purchase_orders_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["buyer_organization_id"],
            ["organizations.id"],
            name="fk_purchase_orders_buyer_org",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["issued_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_issuer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_approver",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["cancelled_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_canceller",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN ('draft', 'submitted', "
                "'pending_approval', 'approved', 'issued', "
                "'acknowledged', 'partially_invoiced', "
                "'fully_invoiced', 'partially_received', "
                "'fully_received', 'closed', 'cancelled')"
            ),
            name="ck_purchase_orders_status",
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_purchase_orders_total_nonneg",
        ),
        CheckConstraint(
            "subtotal >= 0",
            name="ck_purchase_orders_subtotal_nonneg",
        ),
        CheckConstraint(
            "discount_amount >= 0",
            name="ck_purchase_orders_discount_nonneg",
        ),
        CheckConstraint(
            "tax_amount >= 0",
            name="ck_purchase_orders_tax_nonneg",
        ),
        CheckConstraint(
            "revision_number >= 1",
            name="ck_purchase_orders_revision_positive",
        ),
        Index(
            "uq_purchase_orders_org_number_revision",
            "organization_id",
            "po_number",
            "revision_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_purchase_orders_organization_id", "organization_id"),
        Index("ix_purchase_orders_supplier_id", "supplier_id"),
        Index("ix_purchase_orders_buyer_organization_id", "buyer_organization_id"),
        Index("ix_purchase_orders_status", "status"),
        Index("ix_purchase_orders_po_number", "po_number"),
        Index("ix_purchase_orders_created_at", "created_at"),
        Index("ix_purchase_orders_supplier_status", "supplier_id", "status"),
        Index("ix_purchase_orders_buyer_org_status", "buyer_organization_id", "status"),
        {"comment": "Purchase orders - core procurement document"},
    )

    def __repr__(self) -> str:
        return (
            f"<PurchaseOrder id={self.id} po="
            f"{self.po_number} rev={self.revision_number} "
            f"status={self.status}>"
        )


class PurchaseOrderItem(Base):
    """Line items for a purchase order."""

    __tablename__ = "purchase_order_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    item_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    description: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    unit_of_measure: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    product_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    product_category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    quantity_invoiced: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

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
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_purchase_order_items_po",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_po_items_quantity_positive",
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="ck_po_items_unit_price_nonneg",
        ),
        CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="ck_po_items_discount_pct_range",
        ),
        CheckConstraint(
            "tax_rate >= 0 AND tax_rate <= 100",
            name="ck_po_items_tax_rate_range",
        ),
        CheckConstraint(
            "quantity_received >= 0",
            name="ck_po_items_qty_received_nonneg",
        ),
        CheckConstraint(
            "quantity_invoiced >= 0",
            name="ck_po_items_qty_invoiced_nonneg",
        ),
        CheckConstraint(
            "line_total >= 0",
            name="ck_po_items_line_total_nonneg",
        ),
        UniqueConstraint(
            "purchase_order_id",
            "line_number",
            name="uq_po_items_po_line",
        ),
        Index("ix_purchase_order_items_po_id", "purchase_order_id"),
        Index("ix_purchase_order_items_product_code", "product_code"),
        {"comment": "Line items for purchase orders"},
    )

    def __repr__(self) -> str:
        return (
            f"<PurchaseOrderItem id={self.id} po="
            f"{self.purchase_order_id} line="
            f"{self.line_number} desc="
            f"{self.description[:30]}>"
        )


class PurchaseOrderRevision(Base):
    """Revision history for purchase orders."""

    __tablename__ = "purchase_order_revisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    revision_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    changed_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    change_summary: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    previous_data: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="JSON snapshot of PO before changes",
    )

    new_data: Mapped[dict[str, Any]] = mapped_column(
        JSONBType(),
        nullable=False,
        comment="JSON snapshot of PO after changes",
    )

    changed_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of field names that changed",
    )

    revision_reason: Mapped[str | None] = mapped_column(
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
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_po_revisions_po",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_po_revisions_changed_by",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "purchase_order_id",
            "revision_number",
            name="uq_po_revisions_po_revision",
        ),
        Index("ix_purchase_order_revisions_po_id", "purchase_order_id"),
        {"comment": "Revision history for purchase orders"},
    )

    def __repr__(self) -> str:
        return f"<PurchaseOrderRevision po={self.purchase_order_id} rev={self.revision_number}>"


class SupplierQuotation(Base):
    """Supplier quotation received during procurement."""

    __tablename__ = "supplier_quotations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    quotation_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    revision_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="pending",
        comment="pending | submitted | accepted | rejected | expired | withdrawn",
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    terms_and_conditions: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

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
            name="fk_supplier_quotations_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_supplier_quotations_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_supplier_quotations_requester",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('pending', 'submitted', 'accepted', 'rejected', 'expired', 'withdrawn')",
            name="ck_supplier_quotations_status",
        ),
        Index(
            "uq_quotation_number_revision_number_uq_supplier_quotations_org_number_revision",
            "organization_id",
            "quotation_number",
            "revision_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_supplier_quotations_org_id", "organization_id"),
        Index("ix_supplier_quotations_supplier_id", "supplier_id"),
        Index("ix_supplier_quotations_status", "status"),
        {"comment": "Supplier quotations received during procurement"},
    )


class SupplierQuotationItem(Base):
    """Line items for supplier quotations."""

    __tablename__ = "supplier_quotation_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    item_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    description: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    unit_of_measure: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
    )

    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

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
            ["quotation_id"],
            ["supplier_quotations.id"],
            name="fk_supplier_quotation_items_quotation",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_sq_items_quantity_positive",
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="ck_sq_items_unit_price_nonneg",
        ),
        CheckConstraint(
            "tax_rate >= 0 AND tax_rate <= 100",
            name="ck_sq_items_tax_rate_range",
        ),
        UniqueConstraint(
            "quotation_id",
            "line_number",
            name="uq_sq_items_quotation_line",
        ),
        Index("ix_supplier_quotation_items_quotation_id", "quotation_id"),
        {"comment": "Line items for supplier quotations"},
    )


class PurchaseInvoice(Base):
    """Purchase invoice ingested from DocumentHub/TruthOCR."""

    __tablename__ = "purchase_invoices"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal invoice identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document in DocumentHub",
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Supplier entity",
    )

    supplier_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Supplier name as extracted from invoice",
    )

    supplier_tax_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Supplier tax identifier from invoice",
    )

    invoice_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Invoice number as shown on document",
    )

    invoice_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    due_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )

    invoice_number_raw: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Raw invoice number as extracted (before normalization)",
    )

    invoice_date_raw: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    due_date_raw: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    supplier_name_raw: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    supplier_tax_id_raw: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    currency_raw: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    balance_due: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    payment_terms: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    po_reference_raw: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="PO reference as extracted from invoice",
    )

    po_reference_normalized: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Normalized PO reference for matching",
    )

    extraction_revision: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
        comment="TruthOCR extraction revision used",
    )

    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
        comment="Overall extraction confidence (0.0-1.0)",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="pending_extraction",
        comment=(
            "pending_extraction | extracted | matched | "
            "matched_with_discrepancies | verified | "
            "disputed | cancelled"
        ),
    )

    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
        comment="Overall extraction confidence (0.0-1.0)",
    )

    extraction_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="rule_based | tesseract | pdf_text | hybrid",
    )

    extraction_revision: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
    )

    matched_po_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Matched purchase order (if any)",
    )

    match_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="matched | unmatched | partial | disputed | reviewed",
    )

    matched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    matched_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    verification_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="pending | verified | partially_verified | disputed | failed",
    )

    verification_notes: Mapped[str | None] = mapped_column(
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
            name="fk_purchase_invoices_organization",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_purchase_invoices_document",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_purchase_invoices_supplier",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "status IN ('pending_extraction', "
                "'extracted', 'matched', "
                "'matched_with_discrepancies', 'verified', "
                "'disputed', 'cancelled')"
            ),
            name="ck_purchase_invoices_status",
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_purchase_invoices_total_nonneg",
        ),
        Index(
            "uq_supplier_id_invoice_number_uq_purchase_invoices_org_supplier_number",
            "organization_id",
            "supplier_id",
            "invoice_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_purchase_invoices_organization_id", "organization_id"),
        Index("ix_purchase_invoices_supplier_id", "supplier_id"),
        Index("ix_purchase_invoices_invoice_number", "invoice_number"),
        Index("ix_purchase_invoices_invoice_date", "invoice_date"),
        Index("ix_purchase_invoices_status", "status"),
        Index("ix_purchase_invoices_matched_po_id", "matched_po_id"),
        Index("ix_purchase_invoices_match_status", "match_status"),
        {"comment": "Purchase invoices ingested from DocumentHub/TruthOCR"},
    )


class PurchaseInvoiceItem(Base):
    """Line items for a purchase invoice."""

    __tablename__ = "purchase_invoice_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    line_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    unit_of_measure: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    unit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    tax_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    product_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    product_category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    tax_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    product_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    product_category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    tax_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=4),
        nullable=True,
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=False,
        default=Decimal("0"),
    )

    po_line_reference: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Reference to PO line item if matched",
    )

    quantity_received: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=True,
    )

    quantity_accepted: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=True,
    )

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
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_purchase_invoice_items_invoice",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_pii_items_quantity_positive",
        ),
        CheckConstraint(
            "line_total >= 0",
            name="ck_pii_items_line_total_nonneg",
        ),
        UniqueConstraint(
            "invoice_id",
            "line_number",
            name="uq_invoice_items_invoice_line",
        ),
        Index("ix_purchase_invoice_items_invoice_id", "invoice_id"),
        {"comment": "Line items for purchase invoices"},
    )


class InvoicePOMatch(Base):
    """Linking table: invoice -> PO (user-confirmed or system-matched)."""

    __tablename__ = "invoice_po_matches"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    match_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="exact_reference | fuzzy_reference | supplier_match | manual",
    )

    match_confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("1.0"),
    )

    matched_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    matched_at: Mapped[datetime | None] = mapped_column(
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
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_invoice_po_matches_invoice",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_invoice_po_matches_po",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["matched_by_user_id"],
            ["users.id"],
            name="fk_invoice_po_matches_matcher",
            ondelete="SET NULL",
        ),
        UniqueConstraint(
            "invoice_id",
            "purchase_order_id",
            name="uq_invoice_po_matches_invoice_po",
        ),
        Index("ix_invoice_po_matches_invoice_id", "invoice_id"),
        Index("ix_invoice_po_matches_po_id", "purchase_order_id"),
        {"comment": "Links between purchase invoices and purchase orders"},
    )


class POInvoiceMatch(Base):
    """Matching engine results linking POs to invoices."""

    __tablename__ = "po_invoice_matches"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    match_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="exact | strong | partial | weak | conflict | no_match",
    )

    composite_score: Mapped[Decimal] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=False,
        default=Decimal("0"),
    )

    identifier_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=True,
    )

    name_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=True,
    )

    address_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=True,
    )

    contact_score: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=True,
    )

    identifier_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact_validated | exact_unvalidated | partial | none | conflict",
    )

    name_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact | strong | partial | weak | none",
    )

    address_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact | strong | partial | shared_building | none",
    )

    contact_match_type: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
        comment="exact | domain | partial | none",
    )

    conflicting_identifiers: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    conflicting_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    matched_fields: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    matching_rules_triggered: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="proposed",
        comment="proposed | confirmed | rejected | uncertain | superseded",
    )

    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    decision_note: Mapped[str | None] = mapped_column(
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
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_po_invoice_matches_po",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_po_invoice_matches_invoice",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_po_invoice_matches_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_po_invoice_matches_decider",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "match_category IN ('exact', 'strong', 'partial', 'weak', 'conflict', 'no_match')",
            name="ck_po_invoice_matches_category",
        ),
        CheckConstraint(
            "status IN ('proposed', 'confirmed', 'rejected', 'uncertain', 'superseded')",
            name="ck_po_invoice_matches_status",
        ),
        CheckConstraint(
            "composite_score >= 0 AND composite_score <= 1",
            name="ck_pim_composite_score_range",
        ),
        Index("ix_po_invoice_matches_po_id", "purchase_order_id"),
        Index("ix_po_invoice_matches_invoice_id", "invoice_id"),
        Index("ix_po_invoice_matches_org_id", "organization_id"),
        Index("ix_po_invoice_matches_status", "status"),
        {"comment": "Matching engine results linking POs to invoices"},
    )


class GoodsReceipt(Base):
    """Goods receipt / delivery evidence for three-way matching."""

    __tablename__ = "goods_receipts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    gr_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    gr_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    received_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    received_at_location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    delivery_note_number: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    carrier: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    tracking_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="draft",
        comment="draft | partial | complete | disputed | cancelled",
    )

    total_quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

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
            name="fk_goods_receipts_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_goods_receipts_po",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["received_by_user_id"],
            ["users.id"],
            name="fk_goods_receipts_receiver",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft', 'partial', 'complete', 'disputed', 'cancelled')",
            name="ck_goods_receipts_status",
        ),
        CheckConstraint(
            "total_quantity_received >= 0",
            name="ck_gr_total_qty_nonneg",
        ),
        Index(
            "uq_gr_number_uq_goods_receipts_org_number",
            "organization_id",
            "gr_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_goods_receipts_org_id", "organization_id"),
        Index("ix_goods_receipts_po_id", "purchase_order_id"),
        Index("ix_goods_receipts_gr_number", "gr_number"),
        Index("ix_goods_receipts_status", "status"),
        {"comment": "Goods receipts / delivery evidence for three-way matching"},
    )


class GoodsReceiptItem(Base):
    """Line items for a goods receipt."""

    __tablename__ = "goods_receipt_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    goods_receipt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    po_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    quantity_ordered: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    quantity_accepted: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    quantity_rejected: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    rejection_reason: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    condition_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    batch_number: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    serial_numbers: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="JSON array of serial numbers for serialized items",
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
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_goods_receipt_items_gr",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_goods_receipt_items_po_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "quantity_received >= 0",
            name="ck_gri_qty_received_nonneg",
        ),
        CheckConstraint(
            "quantity_accepted >= 0",
            name="ck_gri_qty_accepted_nonneg",
        ),
        CheckConstraint(
            "quantity_rejected >= 0",
            name="ck_gri_qty_rejected_nonneg",
        ),
        CheckConstraint(
            "quantity_received = quantity_accepted + quantity_rejected",
            name="ck_gri_qty_received_equals_sum",
        ),
        Index("ix_goods_receipt_items_gr_id", "goods_receipt_id"),
        Index("ix_goods_receipt_items_po_item_id", "po_item_id"),
        {"comment": "Line items for goods receipts"},
    )


class ThreeWayMatch(Base):
    """Three-way matching results: PO + Invoice + Goods Receipt."""

    __tablename__ = "three_way_matches"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    match_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "complete | partial | quantity_mismatch | "
            "price_mismatch | tax_mismatch | "
            "missing_receipt | disputed"
        ),
    )

    overall_match_score: Mapped[Decimal] = mapped_column(
        Numeric(precision=4, scale=3),
        nullable=False,
        default=Decimal("0"),
    )

    quantity_match_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="matched | partial | over | under | missing",
    )

    price_match_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="matched | variance | missing",
    )

    tax_match_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    total_match_status: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    quantity_variance: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=True,
    )

    price_variance: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    tax_variance: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    total_variance: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    matched_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    matched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    match_details: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Detailed per-line-item match results",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | matched | partial | disputed | resolved",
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
            name="fk_three_way_matches_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_three_way_matches_po",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_three_way_matches_invoice",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_three_way_matches_gr",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "match_status IN ('complete', 'partial', "
                "'quantity_mismatch', 'price_mismatch', "
                "'tax_mismatch', 'missing_receipt', "
                "'disputed')"
            ),
            name="ck_three_way_matches_match_status",
        ),
        CheckConstraint(
            "overall_match_score >= 0 AND overall_match_score <= 1",
            name="ck_three_way_matches_score_range",
        ),
        Index("ix_three_way_matches_org_id", "organization_id"),
        Index("ix_three_way_matches_po_id", "purchase_order_id"),
        Index("ix_three_way_matches_invoice_id", "invoice_id"),
        Index("ix_three_way_matches_gr_id", "goods_receipt_id"),
        Index("ix_three_way_matches_status", "status"),
        {"comment": "Three-way matching results: PO + Invoice + Goods Receipt"},
    )


class VerificationFinding(Base):
    """Deterministic validation finding from matching engine."""

    __tablename__ = "verification_findings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    finding_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "quantity_mismatch | price_mismatch | "
            "tax_mismatch | tax_rate_mismatch | "
            "currency_mismatch | missing_po_reference | "
            "duplicate_invoice | duplicate_billing | "
            "missing_po_reference | unauthorized_charge | "
            "missing_line_item | extra_line_item | "
            "tax_rate_mismatch | currency_mismatch | "
            "missing_receipt | excess_quantity | "
            "short_quantity | overbilling | underbilling "
            "| duplicate_invoice | duplicate_billing | "
            "unauthorized_charge | tax_calculation_error "
            "| rounding_error | missing_line_item | "
            "extra_line_item | duplicate_line_item"
        ),
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="warning",
        comment="info | warning | error | critical",
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    expected_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    actual_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    field_references: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="List of field_name values this finding references",
    )

    rule_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Unique rule identifier (e.g., 'invoice.total_matches_subtotal_plus_tax')",
    )

    rule_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Additional rule-specific context",
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    resolution_note: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    resolution_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="accepted | corrected | waived | escalated | deferred",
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
            name="fk_vf_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_verification_findings_po",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_verification_findings_invoice",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_verification_findings_gr",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_verification_findings_severity",
        ),
        Index("ix_verification_findings_org_id", "organization_id"),
        Index("ix_verification_findings_po_id", "purchase_order_id"),
        Index("ix_verification_findings_invoice_id", "invoice_id"),
        Index("ix_verification_findings_type", "finding_type"),
        Index("ix_verification_findings_severity", "severity"),
        {"comment": "Deterministic validation findings from matching engine"},
    )


class VerificationDecision(Base):
    """Human review decision on a verification finding."""

    __tablename__ = "verification_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    verification_finding_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="accepted | corrected | waived | escalated | deferred",
    )

    corrected_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    justification: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    correlation_id: Mapped[str | None] = mapped_column(
        String(64),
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
            name="fk_vd_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verification_finding_id"],
            ["verification_findings.id"],
            name="fk_vd_finding",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_vd_decider",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "decision IN ('accepted', 'corrected', 'waived', 'escalated', 'deferred')",
            name="ck_verification_decisions_decision",
        ),
        Index("ix_verification_decisions_org_id", "organization_id"),
        Index("ix_verification_decisions_finding_id", "verification_finding_id"),
        Index("ix_verification_decisions_decider", "reviewer_user_id"),
        {"comment": "Human review decisions on verification findings"},
    )


class Discrepancy(Base):
    """Procurement discrepancy requiring investigation and resolution."""

    __tablename__ = "discrepancies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    goods_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    finding_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="warning",
        comment="info | warning | error | critical",
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    expected_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    actual_value: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    financial_impact: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    currency: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="open",
        comment="open | investigating | resolved | waived | escalated | closed",
    )

    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    resolution_type: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="corrected | waived | accepted_as_is | escalated | deferred",
    )

    resolution_note: Mapped[str | None] = mapped_column(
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
            name="fk_discrepancies_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_discrepancies_po",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_discrepancies_invoice",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_discrepancies_gr",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_discrepancies_assignee",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_discrepancies_resolver",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_discrepancies_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'investigating', 'resolved', 'waived', 'escalated', 'closed')",
            name="ck_discrepancies_status",
        ),
        Index("ix_discrepancies_org_id", "organization_id"),
        Index("ix_discrepancies_po_id", "purchase_order_id"),
        Index("ix_discrepancies_invoice_id", "invoice_id"),
        Index("ix_discrepancies_status", "status"),
        Index("ix_discrepancies_assignee", "assigned_to_user_id"),
        {"comment": "Procurement discrepancies requiring investigation and resolution"},
    )


class DiscrepancyResolution(Base):
    """Resolution record for a discrepancy."""

    __tablename__ = "discrepancy_resolutions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    discrepancy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    resolution_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "corrected | waived | accepted_as_is | "
            "escalated | deferred | "
            "supplier_credit_issued | credit_note_issued "
            "| quantity_adjusted | price_adjusted"
        ),
    )

    resolution_details: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    resolved_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    resolved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    approval_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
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
            ["discrepancy_id"],
            ["discrepancies.id"],
            name="fk_dr_discrepancy",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_dr_resolver",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["approval_user_id"],
            ["users.id"],
            name="fk_dr_approver",
            ondelete="SET NULL",
        ),
        Index("ix_discrepancy_resolutions_discrepancy_id", "discrepancy_id"),
        {"comment": "Resolution records for discrepancies"},
    )


class ProcurementAuditEvent(Base):
    """Immutable audit trail for all procurement operations."""

    __tablename__ = "procurement_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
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
        comment=(
            "purchase_order | purchase_order_item | "
            "purchase_invoice | purchase_requisition | "
            "goods_receipt | invoice_po_match | "
            "three_way_match | discrepancy"
        ),
    )

    entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        comment="success | denied | failure",
    )

    correlation_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    previous_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    new_values: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    reason_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_pae_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_pae_actor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_pae_outcome",
        ),
        Index("ix_pae_org_time", "organization_id", "occurred_at"),
        Index("ix_pae_entity_time", "entity_type", "entity_id", "occurred_at"),
        {"comment": "Immutable audit trail for all procurement operations"},
    )


# Re-export all models
__all__ = [
    "PurchaseRequisition",
    "PurchaseRequisitionItem",
    "PurchaseOrder",
    "PurchaseOrderItem",
    "PurchaseOrderRevision",
    "SupplierQuotation",
    "SupplierQuotationItem",
    "PurchaseInvoice",
    "PurchaseInvoiceItem",
    "InvoicePOMatch",
    "POInvoiceMatch",
    "GoodsReceipt",
    "GoodsReceiptItem",
    "ThreeWayMatch",
    "VerificationFinding",
    "VerificationDecision",
    "Discrepancy",
    "DiscrepancyResolution",
    "ProcurementAuditEvent",
]
