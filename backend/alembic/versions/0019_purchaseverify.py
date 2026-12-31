"""Create PurchaseVerify procurement tables.

Revision ID: 0019_purchaseverify
Revises: 0018_entitylink
Create Date: 2026-12-08

P09-003 — Procurement Database Schema & Migration Implementation

Creates core procurement tables:
- purchase_requisitions, purchase_requisition_items
- purchase_orders, purchase_order_items, purchase_order_revisions
- supplier_quotations, supplier_quotation_items
- purchase_invoices, purchase_invoice_items
- invoice_po_matches, po_invoice_matches
- goods_receipts, goods_receipt_items, three_way_matches
- verification_findings, verification_decisions
- discrepancies, discrepancy_resolutions
- procurement_audit_events

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Index
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0019_purchaseverify"
down_revision: str | None = "0018_entitylink"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
# --- purchase_requisitions ---
    op.create_table(
        "purchase_requisitions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal requisition identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "requester_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who requested the purchase",
        ),
        sa.Column(
            "department",
            sa.String(length=128),
            nullable=True,
            comment="Requesting department or business unit",
        ),
        sa.Column(
            "requested_supplier_name",
            sa.String(length=255),
            nullable=True,
            comment="Supplier name if known at request time",
        ),
        sa.Column(
            "requested_supplier_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Supplier entity ID if known (FK to entities)",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="draft",
            comment="draft | submitted | approved | rejected | converted_to_po | cancelled",
        ),
        sa.Column(
            "requested_date",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
            comment="When the purchase is needed by",
        ),
        sa.Column(
            "business_justification",
            sa.Text(),
            nullable=True,
            comment="Business justification for the purchase",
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
            "rejection_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "converted_to_po_id",
            sa.UUID(as_uuid=True),
            nullable=True,
            comment="PO created from this requisition",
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_requisitions"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_purchase_requisitions_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["requester_user_id"],
            ["users.id"],
            name="fk_purchase_requisitions_requester",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_supplier_id"],
            ["entities.id"],
            name="fk_purchase_requisitions_requested_supplier",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_purchase_requisitions_approver",
            ondelete="SET NULL",
        ),
        # FK to purchase_orders added after purchase_orders table is created
        # sa.ForeignKeyConstraint(
        #     ["converted_to_po_id"],
        #     ["purchase_orders.id"],
        #     name="fk_purchase_requisitions_converted_po",
        #     ondelete="SET NULL",
        # ),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted', 'approved', 'rejected', 'converted_to_po', 'cancelled')",
            name="ck_purchase_requisitions_status",
        ),
        sa.CheckConstraint(
            "requested_date >= created_at",
            name="ck_purchase_requisitions_requested_date",
        ),
        Index("ix_purchase_requisitions_organization_id", "organization_id"),
        Index("ix_purchase_requisitions_requester_user_id", "requester_user_id"),
        Index("ix_purchase_requisitions_status", "status"),
        Index("ix_purchase_requisitions_requested_supplier_id", "requested_supplier_id"),
        Index("ix_purchase_requisitions_created_at", "created_at"),
        comment="Purchase requisitions - pre-PO requests for procurement",
    )

    # purchase_requisition_items
    op.create_table(
        "purchase_requisition_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "requisition_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "line_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "item_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.String(length=512),
            nullable=False,
        ),
        sa.Column(
            "quantity",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "unit_of_measure",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "estimated_unit_price",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "estimated_total",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="quantity * estimated_unit_price (computed)",
        ),
        sa.Column(
            "item_category",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "delivery_date",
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_requisition_items"),
        sa.ForeignKeyConstraint(
            ["requisition_id"],
            ["purchase_requisitions.id"],
            name="fk_purchase_requisition_items_requisition",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_purchase_requisition_items_quantity_positive",
        ),
        sa.CheckConstraint(
            "estimated_unit_price IS NULL OR estimated_unit_price >= 0",
            name="ck_purchase_requisition_items_price_nonneg",
        ),
        Index("ix_purchase_requisition_items_requisition_id", "requisition_id"),
        comment="Line items for purchase requisitions",
    )

    # purchase_orders
    op.create_table(
        "purchase_orders",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal PO identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "requisition_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Source requisition if created from one",
        ),
        sa.Column(
            "po_number",
            sa.String(length=64),
            nullable=False,
            comment="Human-readable PO number",
        ),
        sa.Column(
            "revision_number",
            sa.Integer(),
            nullable=False,
            default=1,
            comment="Revision number (1 = original)",
        ),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Supplier entity (FK to entities)",
        ),
        sa.Column(
            "buyer_organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Buying organization (tenant)",
        ),
        sa.Column(
            "issued_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who issued the PO",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="draft",
            comment="draft | submitted | approved | issued | acknowledged | partially_invoiced | fully_invoiced | partially_received | fully_received | closed | cancelled",
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            default="USD",
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "issue_date",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "delivery_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "delivery_address",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "billing_address",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "payment_terms",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "incoterms",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "currency_exchange_rate",
            sa.Numeric(precision=19, scale=8),
            nullable=True,
            comment="Exchange rate to base currency (if multi-currency)",
        ),
        sa.Column(
            "subtotal",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "total_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "currency_code",
            sa.String(length=3),
            nullable=False,
            default="USD",
            comment="ISO 4217 currency code",
        ),
        sa.Column(
            "supplier_contact_name",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "supplier_contact_email",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "supplier_contact_phone",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "buyer_contact_name",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "buyer_contact_email",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "internal_notes",
            sa.Text(),
            nullable=True,
            comment="Internal notes not visible to supplier",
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
            "issued_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "acknowledged_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "cancelled_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "cancelled_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "cancellation_reason",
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_orders"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_purchase_orders_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_purchase_orders_supplier",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["buyer_organization_id"],
            ["organizations.id"],
            name="fk_purchase_orders_buyer_org",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["issued_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_issuer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_approver",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_user_id"],
            ["users.id"],
            name="fk_purchase_orders_canceller",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted', 'pending_approval', 'approved', 'issued', 'acknowledged', 'partially_invoiced', 'fully_invoiced', 'partially_received', 'fully_received', 'closed', 'cancelled')",
            name="ck_purchase_orders_status",
        ),
        sa.CheckConstraint(
            "total_amount >= 0",
            name="ck_purchase_orders_total_nonneg",
        ),
        sa.CheckConstraint(
            "subtotal >= 0",
            name="ck_purchase_orders_subtotal_nonneg",
        ),
        sa.CheckConstraint(
            "discount_amount >= 0",
            name="ck_purchase_orders_discount_nonneg",
        ),
        sa.CheckConstraint(
            "tax_amount >= 0",
            name="ck_purchase_orders_tax_nonneg",
        ),
        sa.CheckConstraint(
            "revision_number >= 1",
            name="ck_purchase_orders_revision_positive",
        ),
        Index(
            "uq_organization_id_po_number_revision_number",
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
        comment="Purchase orders - core procurement document",
    )

    # Add FK from purchase_requisitions to purchase_orders after both tables exist
    op.create_foreign_key(
        "fk_purchase_requisitions_converted_po",
        "purchase_requisitions",
        "purchase_orders",
        ["converted_to_po_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # purchase_order_items
    op.create_table(
        "purchase_order_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "line_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "item_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.String(length=512),
            nullable=False,
        ),
        sa.Column(
            "quantity",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "unit_of_measure",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "unit_price",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "discount_percent",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_rate",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "line_total",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "product_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "product_category",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "delivery_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "quantity_received",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "quantity_invoiced",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            default="0",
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_order_items"),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_purchase_order_items_po",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_po_items_quantity_positive",
        ),
        sa.CheckConstraint(
            "unit_price >= 0",
            name="ck_po_items_unit_price_nonneg",
        ),
        sa.CheckConstraint(
            "discount_percent >= 0 AND discount_percent <= 100",
            name="ck_po_items_discount_pct_range",
        ),
        sa.CheckConstraint(
            "tax_rate >= 0 AND tax_rate <= 100",
            name="ck_po_items_tax_rate_range",
        ),
        sa.CheckConstraint(
            "quantity_received >= 0",
            name="ck_po_items_qty_received_nonneg",
        ),
        sa.CheckConstraint(
            "quantity_invoiced >= 0",
            name="ck_po_items_qty_invoiced_nonneg",
        ),
        sa.CheckConstraint(
            "line_total >= 0",
            name="ck_po_items_line_total_nonneg",
        ),
        sa.UniqueConstraint(
            "purchase_order_id",
            "line_number",
            name="uq_po_items_po_line",
        ),
        Index("ix_purchase_order_items_po_id", "purchase_order_id"),
        Index("ix_purchase_order_items_product_code", "product_code"),
        comment="Line items for purchase orders",
    )

    # purchase_order_revisions
    op.create_table(
        "purchase_order_revisions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "revision_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "changed_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "change_summary",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "previous_data",
            sa.JSON(),
            nullable=False,
            comment="JSON snapshot of PO before changes",
        ),
        sa.Column(
            "new_data",
            sa.JSON(),
            nullable=False,
            comment="JSON snapshot of PO after changes",
        ),
        sa.Column(
            "changed_fields",
            postgresql.JSONB,
            nullable=True,
            comment="List of field names that changed",
        ),
        sa.Column(
            "revision_reason",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_purchase_order_revisions"),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_po_revisions_po",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_po_revisions_changed_by",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "purchase_order_id",
            "revision_number",
            name="uq_po_revisions_po_revision",
        ),
        Index("ix_purchase_order_revisions_po_id", "purchase_order_id"),
        comment="Revision history for purchase orders",
    )

    # supplier_quotations
    op.create_table(
        "supplier_quotations",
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
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "requested_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "quotation_number",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "revision_number",
            sa.Integer(),
            nullable=False,
            default=1,
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
            comment="pending | submitted | accepted | rejected | expired | withdrawn",
        ),
        sa.Column(
            "valid_until",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            default="USD",
        ),
        sa.Column(
            "subtotal",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "total_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "terms_and_conditions",
            sa.Text(),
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
        sa.PrimaryKeyConstraint("id", name="pk_supplier_quotations"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_supplier_quotations_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_supplier_quotations_supplier",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name="fk_supplier_quotations_requester",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'submitted', 'accepted', 'rejected', 'expired', 'withdrawn')",
            name="ck_supplier_quotations_status",
        ),
        Index(
            "uq_organization_id_quotation_number_revision_number",
            "organization_id",
            "quotation_number",
            "revision_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_supplier_quotations_org_id", "organization_id"),
        Index("ix_supplier_quotations_supplier_id", "supplier_id"),
        Index("ix_supplier_quotations_status", "status"),
        comment="Supplier quotations received during procurement",
    )

    # supplier_quotation_items
    op.create_table(
        "supplier_quotation_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "quotation_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "line_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "item_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "description",
            sa.String(length=512),
            nullable=False,
        ),
        sa.Column(
            "quantity",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "unit_of_measure",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "unit_price",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
        ),
        sa.Column(
            "discount_percent",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_rate",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "line_total",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "delivery_date",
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
        sa.PrimaryKeyConstraint("id", name="pk_supplier_quotation_items"),
        sa.ForeignKeyConstraint(
            ["quotation_id"],
            ["supplier_quotations.id"],
            name="fk_supplier_quotation_items_quotation",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_sq_items_quantity_positive",
        ),
        sa.CheckConstraint(
            "unit_price >= 0",
            name="ck_sq_items_unit_price_nonneg",
        ),
        sa.UniqueConstraint(
            "quotation_id",
            "line_number",
            name="uq_sq_items_quotation_line",
        ),
        Index("ix_supplier_quotation_items_quotation_id", "quotation_id"),
        comment="Line items for supplier quotations",
    )

    # purchase_invoices
    op.create_table(
        "purchase_invoices",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal invoice identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source document in DocumentHub",
        ),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Supplier entity (FK to entities)",
        ),
        sa.Column(
            "supplier_name",
            sa.String(length=255),
            nullable=False,
            comment="Supplier name as extracted from invoice",
        ),
        sa.Column(
            "supplier_tax_id",
            sa.String(length=128),
            nullable=True,
            comment="Supplier tax identifier from invoice",
        ),
        sa.Column(
            "invoice_number",
            sa.String(length=64),
            nullable=False,
            comment="Invoice number as shown on document",
        ),
        sa.Column(
            "invoice_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "due_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            default="USD",
        ),
        sa.Column(
            "invoice_number_raw",
            sa.String(length=64),
            nullable=True,
            comment="Raw invoice number as extracted (before normalization)",
        ),
        sa.Column(
            "invoice_date_raw",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "due_date_raw",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "supplier_name_raw",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "supplier_tax_id_raw",
            sa.String(length=128),
            nullable=True,
        ),
        sa.Column(
            "currency_raw",
            sa.String(length=3),
            nullable=True,
        ),
        sa.Column(
            "subtotal",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "total_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "amount_paid",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "balance_due",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "payment_terms",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "po_reference_raw",
            sa.String(length=64),
            nullable=True,
            comment="PO reference as extracted from invoice",
        ),
        sa.Column(
            "po_reference_normalized",
            sa.String(length=64),
            nullable=True,
            comment="Normalized PO reference for matching",
        ),
        sa.Column(
            "extraction_revision",
            sa.Integer(),
            nullable=False,
            default=1,
            comment="TruthOCR extraction revision used",
        ),
        sa.Column(
            "extraction_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
            comment="Overall extraction confidence (0.0-1.0)",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending_extraction",
            comment="pending_extraction | extracted | matched | matched_with_discrepancies | verified | disputed | cancelled",
        ),
        sa.Column(
            "extraction_method",
            sa.String(length=32),
            nullable=True,
            comment="rule_based | tesseract | pdf_text | hybrid",
        ),
        sa.Column(
            "matched_po_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Matched purchase order (if any)",
        ),
        sa.Column(
            "match_status",
            sa.String(length=32),
            nullable=True,
            comment="matched | unmatched | partial | disputed | reviewed",
        ),
        sa.Column(
            "matched_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "matched_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            nullable=True,
            comment="pending | verified | partially_verified | disputed | failed",
        ),
        sa.Column(
            "verification_notes",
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_invoices"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_purchase_invoices_organization",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_purchase_invoices_document",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["entities.id"],
            name="fk_purchase_invoices_supplier",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('pending_extraction', 'extracted', 'matched', 'matched_with_discrepancies', 'verified', 'disputed', 'cancelled')",
            name="ck_purchase_invoices_status",
        ),
        sa.CheckConstraint(
            "total_amount >= 0",
            name="ck_purchase_invoices_total_nonneg",
        ),
        Index("ix_purchase_invoices_organization_id", "organization_id"),
        Index("ix_purchase_invoices_supplier_id", "supplier_id"),
        Index("ix_purchase_invoices_invoice_number", "invoice_number"),
        Index("ix_purchase_invoices_invoice_date", "invoice_date"),
        Index("ix_purchase_invoices_status", "status"),
        Index("ix_purchase_invoices_matched_po_id", "matched_po_id"),
        Index("ix_purchase_invoices_match_status", "match_status"),
        Index(
            "uq_organization_id_supplier_id_invoice_number",
            "organization_id",
            "supplier_id",
            "invoice_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        comment="Purchase invoices ingested from DocumentHub/TruthOCR",
    )

    # purchase_invoice_items
    op.create_table(
        "purchase_invoice_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "line_number",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.String(length=512),
            nullable=False,
        ),
        sa.Column(
            "quantity",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "unit_of_measure",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "unit_price",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "discount_percent",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "tax_rate",
            sa.Numeric(precision=5, scale=4),
            nullable=True,
        ),
        sa.Column(
            "tax_amount",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "line_total",
            sa.Numeric(precision=19, scale=4),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "product_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "product_category",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "po_line_reference",
            sa.String(length=64),
            nullable=True,
            comment="Reference to PO line item if matched",
        ),
        sa.Column(
            "quantity_received",
            sa.Numeric(precision=18, scale=6),
            nullable=True,
        ),
        sa.Column(
            "quantity_accepted",
            sa.Numeric(precision=18, scale=6),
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
        sa.PrimaryKeyConstraint("id", name="pk_purchase_invoice_items"),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_purchase_invoice_items_invoice",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_pii_items_quantity_positive",
        ),
        sa.CheckConstraint(
            "line_total >= 0",
            name="ck_pii_items_line_total_nonneg",
        ),
        sa.UniqueConstraint(
            "invoice_id",
            "line_number",
            name="uq_invoice_items_invoice_line",
        ),
        Index("ix_purchase_invoice_items_invoice_id", "invoice_id"),
        comment="Line items for purchase invoices",
    )

    # invoice_po_matches (linking table: invoice -> PO)
    op.create_table(
        "invoice_po_matches",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "match_type",
            sa.String(length=32),
            nullable=False,
            comment="exact_reference | fuzzy_reference | supplier_match | manual",
        ),
        sa.Column(
            "match_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            default="1.0",
        ),
        sa.Column(
            "matched_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "matched_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "confidence_factors",
            sa.JSON(),
            nullable=True,
            comment="JSON breakdown of match factors (reference, supplier, amount, etc.)",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_invoice_po_matches"),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_invoice_po_matches_invoice",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_invoice_po_matches_po",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["matched_by_user_id"],
            ["users.id"],
            name="fk_invoice_po_matches_matcher",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "invoice_id",
            "purchase_order_id",
            name="uq_invoice_po_matches_invoice_po",
        ),
        Index("ix_invoice_po_matches_invoice_id", "invoice_id"),
        Index("ix_invoice_po_matches_po_id", "purchase_order_id"),
        comment="Links between purchase invoices and purchase orders",
    )

    # po_invoice_matches (matching engine results)
    op.create_table(
        "po_invoice_matches",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "match_category",
            sa.String(length=32),
            nullable=False,
            comment="exact | strong | partial | weak | conflict | no_match",
        ),
        sa.Column(
            "composite_score",
            sa.Numeric(precision=4, scale=3),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "identifier_score",
            sa.Numeric(precision=4, scale=3),
            nullable=True,
        ),
        sa.Column(
            "name_score",
            sa.Numeric(precision=4, scale=3),
            nullable=True,
        ),
        sa.Column(
            "address_score",
            sa.Numeric(precision=4, scale=3),
            nullable=True,
        ),
        sa.Column(
            "contact_score",
            sa.Numeric(precision=4, scale=3),
            nullable=True,
        ),
        sa.Column(
            "identifier_match_type",
            sa.String(length=32),
            nullable=True,
            comment="exact_validated | exact_unvalidated | partial | none | conflict",
        ),
        sa.Column(
            "name_match_type",
            sa.String(length=32),
            nullable=True,
            comment="exact | strong | partial | weak | none",
        ),
        sa.Column(
            "address_match_type",
            sa.String(length=32),
            nullable=True,
            comment="exact | strong | partial | shared_building | none",
        ),
        sa.Column(
            "contact_match_type",
            sa.String(length=32),
            nullable=True,
            comment="exact | domain | partial | none",
        ),
        sa.Column(
            "conflicting_identifiers",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "conflicting_fields",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "matched_fields",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "matching_rules_triggered",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            default="proposed",
            comment="proposed | confirmed | rejected | uncertain | superseded",
        ),
        sa.Column(
            "decided_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "decision_note",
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
        sa.PrimaryKeyConstraint("id", name="pk_po_invoice_matches"),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_po_invoice_matches_po",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_po_invoice_matches_invoice",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_po_invoice_matches_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_po_invoice_matches_decider",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "match_category IN ('exact', 'strong', 'partial', 'weak', 'conflict', 'no_match')",
            name="ck_po_invoice_matches_category",
        ),
        sa.CheckConstraint(
            "status IN ('proposed', 'confirmed', 'rejected', 'uncertain', 'superseded')",
            name="ck_po_invoice_matches_status",
        ),
        sa.CheckConstraint(
            "composite_score >= 0 AND composite_score <= 1",
            name="ck_pim_composite_score_range",
        ),
        Index("ix_po_invoice_matches_po_id", "purchase_order_id"),
        Index("ix_po_invoice_matches_invoice_id", "invoice_id"),
        Index("ix_po_invoice_matches_org_id", "organization_id"),
        Index("ix_po_invoice_matches_status", "status"),
        comment="Matching engine results linking POs to invoices",
    )

    # goods_receipts
    op.create_table(
        "goods_receipts",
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
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "gr_number",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "gr_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "received_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "received_at_location",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column(
            "delivery_note_number",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "carrier",
            sa.String(length=128),
            nullable=True,
        ),
        sa.Column(
            "tracking_number",
            sa.String(length=128),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="draft",
            comment="draft | partial | complete | disputed | cancelled",
        ),
        sa.Column(
            "total_quantity_received",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            default="0",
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
        sa.PrimaryKeyConstraint("id", name="pk_goods_receipts"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_goods_receipts_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_goods_receipts_po",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["received_by_user_id"],
            ["users.id"],
            name="fk_goods_receipts_receiver",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'partial', 'complete', 'disputed', 'cancelled')",
            name="ck_goods_receipts_status",
        ),
        sa.CheckConstraint(
            "total_quantity_received >= 0",
            name="ck_gr_total_qty_nonneg",
        ),
        Index(
            "uq_organization_id_gr_number",
            "organization_id",
            "gr_number",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_goods_receipts_org_id", "organization_id"),
        Index("ix_goods_receipts_po_id", "purchase_order_id"),
        Index("ix_goods_receipts_gr_number", "gr_number"),
        Index("ix_goods_receipts_status", "status"),
        comment="Goods receipts / delivery evidence for three-way matching",
    )

    # goods_receipt_items
    op.create_table(
        "goods_receipt_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "po_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "quantity_ordered",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "quantity_received",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "quantity_accepted",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "quantity_rejected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "rejection_reason",
            sa.String(length=128),
            nullable=True,
        ),
        sa.Column(
            "condition_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "batch_number",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "serial_numbers",
            sa.JSON(),
            nullable=True,
            comment="JSON array of serial numbers for serialized items",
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
        sa.PrimaryKeyConstraint("id", name="pk_goods_receipt_items"),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_gri_gr",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_gri_po_item",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity_received >= 0",
            name="ck_gri_qty_received_nonneg",
        ),
        sa.CheckConstraint(
            "quantity_accepted >= 0",
            name="ck_gri_qty_accepted_nonneg",
        ),
        sa.CheckConstraint(
            "quantity_rejected >= 0",
            name="ck_gri_qty_rejected_nonneg",
        ),
        sa.CheckConstraint(
            "quantity_received = quantity_accepted + quantity_rejected",
            name="ck_gri_qty_received_equals_sum",
        ),
        Index("ix_goods_receipt_items_gr_id", "goods_receipt_id"),
        Index("ix_goods_receipt_items_po_item_id", "po_item_id"),
        comment="Line items for goods receipts",
    )

    # three_way_matches
    op.create_table(
        "three_way_matches",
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
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "match_status",
            sa.String(length=32),
            nullable=False,
            comment="complete | partial | quantity_mismatch | price_mismatch | tax_mismatch | missing_receipt | disputed",
        ),
        sa.Column(
            "overall_match_score",
            sa.Numeric(precision=4, scale=3),
            nullable=False,
            default="0",
        ),
        sa.Column(
            "quantity_match_status",
            sa.String(length=32),
            nullable=True,
            comment="matched | partial | over | under | missing",
        ),
        sa.Column(
            "price_match_status",
            sa.String(length=32),
            nullable=True,
            comment="matched | variance | missing",
        ),
        sa.Column(
            "tax_match_status",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "total_match_status",
            sa.String(length=32),
            nullable=True,
        ),
        sa.Column(
            "quantity_variance",
            sa.Numeric(precision=18, scale=6),
            nullable=True,
        ),
        sa.Column(
            "price_variance",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "tax_variance",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "total_variance",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "matched_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "matched_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "match_details",
            sa.JSON(),
            nullable=True,
            comment="Detailed per-line-item match results",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            default="pending",
            comment="pending | matched | partial | disputed | resolved",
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
        sa.PrimaryKeyConstraint("id", name="pk_three_way_matches"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_three_way_matches_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_twm_po",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_twm_invoice",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_twm_gr",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "match_status IN ('complete', 'partial', 'quantity_mismatch', 'price_mismatch', 'tax_mismatch', 'missing_receipt', 'disputed')",
            name="ck_twm_match_status",
        ),
        sa.CheckConstraint(
            "overall_match_score >= 0 AND overall_match_score <= 1",
            name="ck_twm_score_range",
        ),
        Index("ix_three_way_matches_org_id", "organization_id"),
        Index("ix_three_way_matches_po_id", "purchase_order_id"),
        Index("ix_three_way_matches_invoice_id", "invoice_id"),
        Index("ix_three_way_matches_gr_id", "goods_receipt_id"),
        Index("ix_three_way_matches_status", "status"),
        comment="Three-way matching results: PO + Invoice + Goods Receipt",
    )

    # verification_findings
    op.create_table(
        "verification_findings",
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
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "finding_type",
            sa.String(length=64),
            nullable=False,
            comment="quantity_mismatch | price_mismatch | tax_mismatch | tax_rate_mismatch | currency_mismatch | currency_mismatch | missing_po_reference | duplicate_invoice | duplicate_billing | missing_po_reference | unauthorized_charge | missing_line_item | extra_line_item | tax_rate_mismatch | currency_mismatch | missing_receipt | excess_quantity | short_quantity | overbilling | underbilling | duplicate_invoice | duplicate_billing | unauthorized_charge | tax_calculation_error | rounding_error | missing_line_item | extra_line_item | duplicate_line_item",
        ),
        sa.Column(
            "severity",
            sa.String(length=16),
            nullable=False,
            default="warning",
            comment="info | warning | error | critical",
        ),
        sa.Column(
            "title",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "expected_value",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "actual_value",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "field_references",
            sa.JSON(),
            nullable=True,
            comment="JSON array of field paths related to this finding",
        ),
        sa.Column(
            "rule_code",
            sa.String(length=64),
            nullable=True,
            comment="Internal rule identifier",
        ),
        sa.Column(
            "rule_metadata",
            sa.JSON(),
            nullable=True,
            comment="Additional rule parameters",
        ),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "resolved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "resolved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "resolution_note",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "resolution_type",
            sa.String(length=32),
            nullable=True,
            comment="accepted | corrected | waived | escalated | deferred",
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
        sa.PrimaryKeyConstraint("id", name="pk_verification_findings"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_vf_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_vf_po",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_vf_invoice",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_vf_gr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_vf_resolver",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_vf_severity",
        ),
        sa.CheckConstraint(
            "resolution_type IS NULL OR resolution_type IN ('accepted', 'corrected', 'waived', 'escalated', 'deferred')",
            name="ck_vf_resolution_type",
        ),
        Index("ix_verification_findings_org_id", "organization_id"),
        Index("ix_verification_findings_po_id", "purchase_order_id"),
        Index("ix_verification_findings_invoice_id", "invoice_id"),
        Index("ix_verification_findings_type", "finding_type"),
        Index("ix_verification_findings_severity", "severity"),
        Index("ix_verification_findings_resolved", "resolved_at"),
        comment="Deterministic validation findings from matching engine",
    )

    # verification_decisions
    op.create_table(
        "verification_decisions",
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
            "verification_finding_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "decision",
            sa.String(length=32),
            nullable=False,
            comment="accepted | corrected | waived | escalated | deferred | rejected",
        ),
        sa.Column(
            "corrected_value",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "justification",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "decided_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "correlation_id",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_verification_decisions"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_vd_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verification_finding_id"],
            ["verification_findings.id"],
            name="fk_vd_finding",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by_user_id"],
            ["users.id"],
            name="fk_vd_decider",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('accepted', 'corrected', 'waived', 'escalated', 'deferred', 'rejected')",
            name="ck_verification_decisions_decision",
        ),
        Index("ix_verification_decisions_org_id", "organization_id"),
        Index("ix_verification_decisions_finding_id", "verification_finding_id"),
        Index("ix_verification_decisions_decider", "decided_by_user_id"),
        comment="Human review decisions on verification findings",
    )

    # discrepancies
    op.create_table(
        "discrepancies",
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
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "finding_type",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "severity",
            sa.String(length=16),
            nullable=False,
            default="warning",
        ),
        sa.Column(
            "title",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "expected_value",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "actual_value",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "financial_impact",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="open",
            comment="open | investigating | resolved | waived | escalated | closed",
        ),
        sa.Column(
            "assigned_to_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "resolved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "resolved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "resolution_type",
            sa.String(length=32),
            nullable=True,
            comment="corrected | waived | accepted_as_is | escalated | deferred",
        ),
        sa.Column(
            "resolution_note",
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
        sa.PrimaryKeyConstraint("id", name="pk_discrepancies"),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_discrepancies_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_discrepancies_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["invoice_id"],
            ["purchase_invoices.id"],
            name="fk_discrepancies_invoice",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_discrepancies_gr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to_user_id"],
            ["users.id"],
            name="fk_discrepancies_assignee",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_discrepancies_resolver",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_discrepancies_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'investigating', 'resolved', 'waived', 'escalated', 'closed')",
            name="ck_discrepancies_status",
        ),
        Index("ix_discrepancies_org_id", "organization_id"),
        Index("ix_discrepancies_po_id", "purchase_order_id"),
        Index("ix_discrepancies_invoice_id", "invoice_id"),
        Index("ix_discrepancies_status", "status"),
        Index("ix_discrepancies_assignee", "assigned_to_user_id"),
        comment="Procurement discrepancies requiring investigation and resolution",
    )

    # discrepancy_resolutions
    op.create_table(
        "discrepancy_resolutions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "discrepancy_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "resolution_type",
            sa.String(length=32),
            nullable=False,
            comment="corrected | waived | accepted_as_is | escalated | deferred | supplier_credit_issued | credit_note_issued | quantity_adjusted | price_adjusted",
        ),
        sa.Column(
            "resolution_details",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "resolved_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "resolved_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "approval_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_discrepancy_resolutions"),
        sa.ForeignKeyConstraint(
            ["discrepancy_id"],
            ["discrepancies.id"],
            name="fk_dr_discrepancy",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"],
            ["users.id"],
            name="fk_dr_resolver",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["approval_user_id"],
            ["users.id"],
            name="fk_dr_approver",
            ondelete="SET NULL",
        ),
        Index("ix_discrepancy_resolutions_discrepancy_id", "discrepancy_id"),
        comment="Resolution records for discrepancies",
    )

    # procurement_audit_events
    op.create_table(
        "procurement_audit_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "event_type",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "outcome",
            sa.String(length=16),
            nullable=False,
            comment="success | denied | failure",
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
            sa.String(length=64),
            nullable=False,
            comment="purchase_order | purchase_order_item | purchase_invoice | purchase_requisition | goods_receipt | invoice_po_match | three_way_match | discrepancy",
        ),
        sa.Column(
            "entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "correlation_id",
            sa.String(length=64),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "reason_code",
            sa.String(length=64),
            nullable=True,
        ),
        sa.Column(
            "previous_values",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "new_values",
            sa.JSON(),
            nullable=True,
        ),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_procurement_audit_events"),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name="fk_pae_actor",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_pae_org",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'denied', 'failure')",
            name="ck_pae_outcome",
        ),
        Index("ix_pae_org_time", "organization_id", "occurred_at"),
        Index("ix_pae_entity_time", "entity_type", "entity_id", "occurred_at"),
        Index("ix_pae_correlation", "correlation_id"),
        comment="Immutable audit trail for all procurement operations",
    )


def downgrade() -> None:
    """Drop all PurchaseVerify tables in reverse dependency order."""
    tables = [
        "procurement_audit_events",
        "discrepancy_resolutions",
        "discrepancies",
        "verification_decisions",
        "verification_findings",
        "three_way_matches",
        "goods_receipt_items",
        "goods_receipts",
        "po_invoice_matches",
        "invoice_po_matches",
        "purchase_invoice_items",
        "purchase_invoices",
        "supplier_quotation_items",
        "supplier_quotations",
        "purchase_order_revisions",
        "purchase_order_items",
        "purchase_orders",
        "purchase_requisition_items",
        "purchase_requisitions",
    ]
    for table in tables:
        op.drop_table(table)

def downgrade() -> None:
    """Drop all PurchaseVerify tables in reverse dependency order."""
    tables = [
        "procurement_audit_events",
        "discrepancy_resolutions",
        "discrepancies",
        "verification_decisions",
        "verification_findings",
        "three_way_matches",
        "goods_receipt_items",
        "goods_receipts",
        "po_invoice_matches",
        "invoice_po_matches",
        "purchase_invoice_items",
        "purchase_invoices",
        "supplier_quotation_items",
        "supplier_quotations",
        "purchase_order_revisions",
        "purchase_order_items",
        "purchase_orders",
        "purchase_requisition_items",
        "purchase_requisitions",
    ]
    for table in tables:
        op.drop_table(table)