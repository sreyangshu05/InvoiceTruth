"""DeliveryProof domain models.

P10-002 through P10-003 — Delivery Evidence Domain Model & Database Schema

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines the complete delivery verification domain with separate workflows for:
- Goods delivery & receipt (shipments, GRNs, inspection, acceptance)
- Service completion & acceptance (agreements, milestones, work records, acceptance)
- Evidence ingestion & provenance (DocumentHub/TruthOCR integration)
- Event timeline reconstruction
- Verification engine (matching, reconciliation, discrepancies, decisions)

Key design principles:
1. Carrier delivery claims ≠ buyer receipt ≠ buyer acceptance
2. Submitted service work ≠ verified completion ≠ accepted completion
3. Evidence provenance preserved from DocumentHub → TruthOCR → Evidence → Verification
4. All quantity calculations use deterministic Decimal arithmetic
5. All tables tenant-scoped via organization_id with RLS
6. Soft-delete pattern on all mutable tables
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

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
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from invoicetruth.db.base import Base
from invoicetruth.db.types import JSONBType

# =============================================================================
# SHIPMENT & DISPATCH MANAGEMENT
# =============================================================================


class Shipment(Base):
    """Shipment / dispatch record from supplier.

    Represents the supplier's dispatch of goods against a purchase order.
    One purchase order can have multiple shipments (partial deliveries).
    """

    __tablename__ = "shipments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
        comment="Stable internal shipment identifier",
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Owning organization (tenant)",
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference purchase order (FK to purchase_orders)",
    )

    supplier_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Supplier entity (FK to entities)",
    )

    carrier_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Carrier entity if known (FK to entities)",
    )

    shipment_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Supplier's shipment/dispatch reference",
    )

    shipment_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Normalized shipment reference for matching",
    )

    dispatch_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Date/time goods were dispatched",
    )

    expected_delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Expected delivery date per carrier/supplier",
    )

    origin_address_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Dispatch origin (FK to entity_addresses)",
    )

    destination_address_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Delivery destination (FK to entity_addresses)",
    )

    tracking_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Carrier tracking number",
    )

    tracking_url: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Carrier tracking URL",
    )

    shipment_method: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Shipping method (e.g., 'air', 'ground', 'sea', 'courier')",
    )

    incoterms: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="Incoterms (e.g., 'FOB', 'CIF', 'DAP', 'DDP')",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="planned",
        comment=(
            "planned | dispatched | in_transit | "
            "delivery_attempted | delivered_carrier | "
            "exception | cancelled"
        ),
    )

    total_shipped_quantity: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
        comment="Sum of line item shipped quantities",
    )

    notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Internal notes on shipment",
    )

    supplier_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Notes from supplier",
    )

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="User who created the shipment record",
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
            name="fk_shipments_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_shipments_po",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["supplier_entity_id"],
            ["entities.id"],
            name="fk_shipments_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["carrier_entity_id"],
            ["entities.id"],
            name="fk_shipments_carrier",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["origin_address_id"],
            ["entity_addresses.id"],
            name="fk_shipments_origin_addr",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["destination_address_id"],
            ["entity_addresses.id"],
            name="fk_shipments_dest_addr",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_shipments_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "status IN "
                "('planned','dispatched','in_transit','delive"
                "ry_attempted','delivered_carrier','exception"
                "','cancelled')"
            ),
            name="ck_shipments_status",
        ),
        CheckConstraint(
            "total_shipped_quantity >= 0",
            name="ck_shipments_total_qty_nonneg",
        ),
        Index(
            "uq_shipments_org_number",
            "organization_id",
            "shipment_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_shipments_org_id", "organization_id"),
        Index("ix_shipments_po_id", "purchase_order_id"),
        Index("ix_shipments_supplier_id", "supplier_entity_id"),
        Index("ix_shipments_carrier_id", "carrier_entity_id"),
        Index("ix_shipments_status", "status"),
        Index("ix_shipments_dispatch_date", "dispatch_date"),
        Index("ix_shipments_tracking", "tracking_number"),
        {"comment": "Shipment/dispatch records from suppliers"},
    )


class ShipmentItem(Base):
    """Line items within a shipment."""

    __tablename__ = "shipment_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    po_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Reference purchase order item (FK to purchase_order_items)",
    )

    line_number: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        comment="Line number within shipment",
    )

    product_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    product_description: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    quantity_shipped: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    unit_of_measure: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    batch_number: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    serial_numbers: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of serial numbers for serialized items",
    )

    packaging_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Packaging type (e.g., 'pallet', 'carton', 'drum')",
    )

    packages_count: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    weight_kg: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=12, scale=3),
        nullable=True,
    )

    dimensions_cm: Mapped[dict[str, Decimal] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Dimensions: {'length': x, 'width': y, 'height': z}",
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_shipment_items_shipment",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_shipment_items_po_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "quantity_shipped > 0",
            name="ck_shipment_items_qty_pos",
        ),
        UniqueConstraint(
            "shipment_id",
            "line_number",
            name="uq_shipment_items_shipment_line",
        ),
        Index("ix_shipment_items_shipment_id", "shipment_id"),
        Index("ix_shipment_items_po_item_id", "po_item_id"),
        Index("ix_shipment_items_batch", "batch_number"),
        {"comment": "Line items within a shipment"},
    )


class ShipmentEvent(Base):
    """Carrier tracking events for a shipment.

    External events reported by carrier or tracking integration.
    """

    __tablename__ = "shipment_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "picked_up | departed_facility | "
            "arrived_facility | out_for_delivery | "
            "delivery_attempted | delivered | exception | "
            "returned | delayed"
        ),
    )

    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="When the event occurred (carrier time)",
    )

    event_timestamp_timezone: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="IANA timezone of event_timestamp (e.g., 'America/New_York')",
    )

    location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Facility or location name",
    )

    location_address: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Full address if available",
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Carrier-provided description",
    )

    source_system: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Source of event (e.g., 'carrier_api', 'manual_entry', 'edi', 'email_parse')",
    )

    source_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="External reference ID from carrier system",
    )

    raw_payload: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Original carrier event payload",
    )

    confidence: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="high",
        comment="high | medium | low - reliability of this event",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_shipment_events_shipment",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "event_type IN "
                "('picked_up','departed_facility','arrived_fa"
                "cility','out_for_delivery','delivery_attempt"
                "ed','delivered','exception','returned','dela"
                "yed')"
            ),
            name="ck_shipment_events_type",
        ),
        CheckConstraint(
            "confidence IN ('high','medium','low')",
            name="ck_shipment_events_confidence",
        ),
        Index("ix_shipment_events_shipment_id", "shipment_id"),
        Index("ix_shipment_events_timestamp", "event_timestamp"),
        Index("ix_shipment_events_type", "event_type"),
        {"comment": "Carrier tracking events for shipments"},
    )


# =============================================================================
# DELIVERY EVENTS (Carrier-reported delivery claims)
# =============================================================================


class DeliveryEvent(Base):
    """Carrier-reported delivery event / proof of delivery claim.

    This is the CARRIER'S CLAIM of delivery — NOT the buyer's receipt.
    Must be distinguished from internal goods receipt.
    """

    __tablename__ = "delivery_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    shipment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Link to shipment if known",
    )

    purchase_order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Link to PO if shipment not yet linked",
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "delivered | delivery_attempted | refused | returned | partial_delivery | exception"
        ),
    )

    reported_delivery_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="Carrier-reported delivery timestamp",
    )

    reported_delivery_timezone: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    delivery_location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Location description per carrier",
    )

    delivery_address: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    recipient_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Name of person who received per carrier",
    )

    recipient_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Role of recipient (e.g., 'employee', 'security', 'reception', 'unknown')",
    )

    signature_present: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Carrier reports signature obtained",
    )

    signature_image_reference: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Reference to signature image if available",
    )

    electronic_acknowledgment: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Electronic acknowledgment ID (e.g., from carrier portal)",
    )

    photo_evidence_references: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="References to delivery photos",
    )

    gps_coordinates: Mapped[dict[str, Decimal] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="{'lat': x, 'lon': y, 'accuracy_m': z}",
    )

    carrier_notes: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    source_system: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="carrier_api | carrier_portal | edi | email_parse | manual_entry",
    )

    source_reference: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="External ID in carrier system",
    )

    raw_payload: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
    )

    confidence: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="high",
        comment="high | medium | low",
    )

    matched_goods_receipt_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Link to internal GRN if matched",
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
            name="fk_delivery_events_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_delivery_events_shipment",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_events_po",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["matched_goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_delivery_events_grn",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "event_type IN "
                "('delivered','delivery_attempted','refused',"
                "'returned','partial_delivery','exception')"
            ),
            name="ck_delivery_events_type",
        ),
        CheckConstraint(
            "confidence IN ('high','medium','low')",
            name="ck_delivery_events_confidence",
        ),
        Index("ix_delivery_events_org_id", "organization_id"),
        Index("ix_delivery_events_shipment_id", "shipment_id"),
        Index("ix_delivery_events_po_id", "purchase_order_id"),
        Index("ix_delivery_events_reported_ts", "reported_delivery_timestamp"),
        Index("ix_delivery_events_type", "event_type"),
        Index("ix_delivery_events_matched_grn", "matched_goods_receipt_id"),
        {"comment": "Carrier-reported delivery events (NOT buyer receipt)"},
    )


class DeliveryEventSource(Base):
    """Evidence source linking delivery events to documents/extractions."""

    __tablename__ = "delivery_event_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    delivery_event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Source document in DocumentHub",
    )

    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="TruthOCR job that extracted this event",
    )

    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    extraction_method: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="rule_based | tesseract | pdf_text | hybrid",
    )

    extracted_fields: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Fields extracted that support this event",
    )

    reviewer_confirmed: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
        comment="Human reviewer confirmed this evidence supports the event",
    )

    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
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
            ["delivery_event_id"],
            ["delivery_events.id"],
            name="fk_delivery_event_sources_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_delivery_event_sources_doc",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_delivery_event_sources_ocr",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_delivery_event_sources_reviewer",
            ondelete="SET NULL",
        ),
        Index("ix_delivery_event_sources_event_id", "delivery_event_id"),
        Index("ix_delivery_event_sources_doc_id", "document_id"),
        {"comment": "Evidence sources linking delivery events to documents/OCR"},
    )


# =============================================================================
# GOODS RECEIPT & INSPECTION (Enhanced from PurchaseVerify)
# =============================================================================

# Note: GoodsReceipt and GoodsReceiptItem exist in PurchaseVerify models.
# DeliveryProof extends them with inspection/acceptance workflow.
# We define additional models here; the base models remain in PurchaseVerify.


class InspectionRecord(Base):
    """Quality inspection record for received goods.

    Separate from receipt — a receipt records quantities received;
    inspection records condition, defects, and acceptance decisions.
    """

    __tablename__ = "inspection_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    inspection_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Internal inspection reference",
    )

    inspection_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="standard",
        comment="standard | incoming_quality | first_article | regulatory | custom",
    )

    inspection_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment="pending | in_progress | completed | skipped",
    )

    inspector_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    inspection_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    inspection_location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # Condition assessment
    overall_condition: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="acceptable | minor_defects | major_defects | damaged | destroyed",
    )

    quantity_inspected: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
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

    quantity_quarantined: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Defects
    defect_descriptions: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of defect records: [{'code': '...', "
            "'description': '...', 'severity': '...', "
            "'quantity': n}]"
        ),
    )

    # Acceptance criteria
    acceptance_criteria_ref: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        comment="Reference to quality standard or inspection checklist",
    )

    passed_acceptance_criteria: Mapped[bool | None] = mapped_column(
        Boolean(),
        nullable=True,
    )

    # Evidence
    inspection_photos: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="References to inspection photos",
    )

    inspection_documents: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="References to inspection certificates/reports",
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_inspection_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_inspection_records_grn",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_item_id"],
            ["goods_receipt_items.id"],
            name="fk_inspection_records_grn_item",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["inspector_user_id"],
            ["users.id"],
            name="fk_inspection_records_inspector",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "inspection_type IN "
                "('standard','incoming_quality','first_articl"
                "e','regulatory','custom')"
            ),
            name="ck_inspection_type",
        ),
        CheckConstraint(
            "inspection_status IN ('pending','in_progress','completed','skipped')",
            name="ck_inspection_status",
        ),
        CheckConstraint(
            (
                "overall_condition IS NULL OR "
                "overall_condition IN "
                "('acceptable','minor_defects','major_defects"
                "','damaged','destroyed')"
            ),
            name="ck_inspection_condition",
        ),
        CheckConstraint(
            (
                "quantity_inspected >= 0 AND "
                "quantity_accepted >= 0 AND quantity_rejected "
                ">= 0 AND quantity_quarantined >= 0"
            ),
            name="ck_inspection_quantities_nonneg",
        ),
        CheckConstraint(
            "quantity_accepted + quantity_rejected + quantity_quarantined <= quantity_inspected",
            name="ck_inspection_qty_sum",
        ),
        Index("ix_inspection_records_org_id", "organization_id"),
        Index("ix_inspection_records_grn_id", "goods_receipt_id"),
        Index("ix_inspection_records_grn_item_id", "goods_receipt_item_id"),
        Index("ix_inspection_records_inspector", "inspector_user_id"),
        Index("ix_inspection_records_date", "inspection_date"),
        Index("ix_inspection_records_status", "inspection_status"),
        {"comment": "Quality inspection records for received goods"},
    )


class AcceptanceRecord(Base):
    """Formal acceptance or rejection decision for received goods.

    Separate from inspection — this is the AUTHORIZATION decision
    by a reviewer with appropriate permissions.
    """

    __tablename__ = "acceptance_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    goods_receipt_item_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="NULL = acceptance decision for entire GRN",
    )

    acceptance_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "full_acceptance | partial_acceptance | "
            "conditional_acceptance | rejection | "
            "return_to_supplier"
        ),
    )

    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="accepted | rejected | conditional | on_hold",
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

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Authorized reviewer who made the decision",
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

    conditions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Conditions for conditional acceptance",
    )

    based_on_inspection_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of inspection record IDs this decision is based on",
    )

    requires_return_authorization: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    return_authorization_number: Mapped[str | None] = mapped_column(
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
            name="fk_acceptance_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_acceptance_records_grn",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["goods_receipt_item_id"],
            ["goods_receipt_items.id"],
            name="fk_acceptance_records_grn_item",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_acceptance_records_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "acceptance_type IN "
                "('full_acceptance','partial_acceptance','con"
                "ditional_acceptance','rejection','return_to_"
                "supplier')"
            ),
            name="ck_acceptance_type",
        ),
        CheckConstraint(
            "decision IN ('accepted','rejected','conditional','on_hold')",
            name="ck_acceptance_decision",
        ),
        CheckConstraint(
            "quantity_accepted >= 0 AND quantity_rejected >= 0",
            name="ck_acceptance_quantities_nonneg",
        ),
        Index("ix_acceptance_records_org_id", "organization_id"),
        Index("ix_acceptance_records_grn_id", "goods_receipt_id"),
        Index("ix_acceptance_records_grn_item_id", "goods_receipt_item_id"),
        Index("ix_acceptance_records_reviewer", "reviewer_user_id"),
        Index("ix_acceptance_records_decision", "decision"),
        {"comment": "Formal acceptance/rejection decisions for received goods"},
    )


# =============================================================================
# SERVICE COMPLETION VERIFICATION
# =============================================================================


class ServiceAgreement(Base):
    """Service agreement / contract for service delivery verification.

    Linked to a purchase order but with service-specific terms.
    """

    __tablename__ = "service_agreements"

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
        comment="Associated PO (optional for standalone service contracts)",
    )

    supplier_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    agreement_number: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Contract/agreement number",
    )

    agreement_number_normalized: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    service_category: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment=(
            "maintenance | consulting | software | cleaning | inspection | installation | other"
        ),
    )

    service_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="Where service is performed (FK to entity_addresses)",
    )

    # Contract period
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Recurring service
    is_recurring: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    recurrence_pattern: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="daily | weekly | monthly | quarterly | annually | custom",
    )

    recurrence_config: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Custom recurrence configuration",
    )

    # Financial
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )

    total_contract_value: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
    )

    billing_frequency: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="per_milestone | monthly | quarterly | upon_completion",
    )

    # Acceptance
    requires_formal_acceptance: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    acceptance_criteria: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="General acceptance criteria for the service",
    )

    auto_accept_after_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Auto-accept if no review within N days",
    )

    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment="draft | active | suspended | completed | terminated | expired",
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
            name="fk_service_agreements_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_service_agreements_po",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["supplier_entity_id"],
            ["entities.id"],
            name="fk_service_agreements_supplier",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["service_location_id"],
            ["entity_addresses.id"],
            name="fk_service_agreements_location",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_service_agreements_creator",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('draft','active','suspended','completed','terminated','expired')",
            name="ck_service_agreements_status",
        ),
        CheckConstraint(
            (
                "service_category IS NULL OR service_category "
                "IN "
                "('maintenance','consulting','software','clea"
                "ning','inspection','installation','other')"
            ),
            name="ck_service_category",
        ),
        Index(
            "uq_service_agreements_org_number",
            "organization_id",
            "agreement_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_service_agreements_org_id", "organization_id"),
        Index("ix_service_agreements_po_id", "purchase_order_id"),
        Index("ix_service_agreements_supplier_id", "supplier_entity_id"),
        Index("ix_service_agreements_status", "status"),
        {"comment": "Service agreements for service completion verification"},
    )


class ServiceMilestone(Base):
    """Contractual milestone within a service agreement."""

    __tablename__ = "service_milestones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    service_agreement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    milestone_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="Sequential or custom milestone identifier",
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )

    # Deliverables
    expected_deliverables: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of expected deliverables: [{'name': "
            "'...', 'type': 'document|artifact|report', "
            "'description': '...', 'acceptance_criteria': "
            "'...'}]"
        ),
    )

    completion_criteria: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Criteria that define milestone completion",
    )

    # Schedule
    planned_start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    planned_end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    actual_start_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    actual_end_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # For recurring services
    period_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Service period start (for recurring services)",
    )

    period_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Service period end (for recurring services)",
    )

    period_sequence: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        comment="Sequence number for recurring periods (1, 2, 3...)",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment=(
            "pending | in_progress | submitted | "
            "under_review | accepted | rejected | on_hold "
            "| cancelled"
        ),
    )

    # Acceptance
    requires_acceptance: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )

    acceptance_criteria: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Milestone-specific acceptance criteria (overrides agreement default)",
    )

    auto_accept_after_days: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
    )

    # Financial
    milestone_value: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Value associated with this milestone",
    )

    billing_trigger: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        comment="Whether milestone completion triggers billing",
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
            name="fk_service_milestones_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["service_agreement_id"],
            ["service_agreements.id"],
            name="fk_service_milestones_agreement",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "status IN "
                "('pending','in_progress','submitted','under_"
                "review','accepted','rejected','on_hold','can"
                "celled')"
            ),
            name="ck_service_milestones_status",
        ),
        UniqueConstraint(
            "service_agreement_id",
            "milestone_number",
            name="uq_service_milestones_agreement_number",
        ),
        Index("ix_service_milestones_org_id", "organization_id"),
        Index("ix_service_milestones_agreement_id", "service_agreement_id"),
        Index("ix_service_milestones_status", "status"),
        Index("ix_service_milestones_period", "period_start", "period_end"),
        Index("ix_service_milestones_sequence", "period_sequence"),
        {"comment": "Contractual milestones within service agreements"},
    )


class ServiceWorkRecord(Base):
    """Service provider's submitted work record / completion claim.

    This is the PROVIDER'S CLAIM of work performed — NOT verified completion.
    """

    __tablename__ = "service_work_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    service_milestone_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    service_provider_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Entity that performed the work",
    )

    work_reference: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        comment="Provider's work order/ticket/reference number",
    )

    work_reference_normalized: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
    )

    # Work details
    work_start_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    work_end_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    personnel: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of personnel: [{'name': '...', 'role': '...', 'hours': n, 'employee_id': '...'}]"
        ),
    )

    total_hours: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=10, scale=2),
        nullable=True,
    )

    work_description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
        comment="Description of work performed",
    )

    deliverables_produced: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of deliverables: [{'name': '...', "
            "'type': '...', 'reference': '...', "
            "'location': '...'}]"
        ),
    )

    # Completion claim
    completion_statement: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Provider's statement of completion",
    )

    claimed_completion_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Provider's claimed completion percentage (0-100)",
    )

    # Evidence
    supporting_documents: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="References to supporting documents in DocumentHub",
    )

    evidence_ocr_job_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="TruthOCR job IDs for evidence extraction",
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="draft",
        comment=(
            "draft | submitted | under_review | additional_info_requested | accepted | rejected"
        ),
    )

    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="User who submitted on behalf of provider",
    )

    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    reviewer_notes: Mapped[str | None] = mapped_column(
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
            name="fk_service_work_records_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["service_milestone_id"],
            ["service_milestones.id"],
            name="fk_service_work_records_milestone",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["service_provider_entity_id"],
            ["entities.id"],
            name="fk_service_work_records_provider",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["submitted_by_user_id"],
            ["users.id"],
            name="fk_service_work_records_submitter",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "status IN "
                "('draft','submitted','under_review','additio"
                "nal_info_requested','accepted','rejected')"
            ),
            name="ck_service_work_status",
        ),
        CheckConstraint(
            (
                "claimed_completion_pct IS NULL OR "
                "(claimed_completion_pct >= 0 AND "
                "claimed_completion_pct <= 100)"
            ),
            name="ck_service_work_completion_pct",
        ),
        Index(
            "uq_svcwork_org_ms_ref",
            "organization_id",
            "service_milestone_id",
            "work_reference_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_service_work_org_id", "organization_id"),
        Index("ix_service_work_milestone_id", "service_milestone_id"),
        Index("ix_service_work_provider_id", "service_provider_entity_id"),
        Index("ix_service_work_status", "status"),
        Index("ix_service_work_submitted_at", "submitted_at"),
        {"comment": "Service provider work submissions / completion claims"},
    )


class ServiceAcceptance(Base):
    """Reviewer's acceptance or rejection of service work.

    This is the INDEPENDENT ACCEPTANCE DECISION — separate from provider's claim.
    """

    __tablename__ = "service_acceptances"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    service_work_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    service_milestone_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    acceptance_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment=(
            "full_acceptance | partial_acceptance | "
            "conditional_acceptance | rejection | "
            "revision_required"
        ),
    )

    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="accepted | rejected | conditional | revision_required",
    )

    accepted_completion_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=True,
        comment="Reviewer's accepted completion percentage",
    )

    # Financial
    accepted_value: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=19, scale=4),
        nullable=True,
        comment="Accepted value for billing",
    )

    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Authorized reviewer",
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

    conditions: Mapped[list[str] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Conditions for conditional acceptance",
    )

    revision_requirements: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
        comment="Required revisions if revision_required",
    )

    based_on_evidence_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Array of evidence/inspection record IDs this decision is based on",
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
            name="fk_service_acceptances_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["service_work_record_id"],
            ["service_work_records.id"],
            name="fk_service_acceptances_work",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["service_milestone_id"],
            ["service_milestones.id"],
            name="fk_service_acceptances_milestone",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_service_acceptances_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "acceptance_type IN "
                "('full_acceptance','partial_acceptance','con"
                "ditional_acceptance','rejection','revision_r"
                "equired')"
            ),
            name="ck_service_acceptance_type",
        ),
        CheckConstraint(
            "decision IN ('accepted','rejected','conditional','revision_required')",
            name="ck_service_acceptance_decision",
        ),
        CheckConstraint(
            (
                "accepted_completion_pct IS NULL OR "
                "(accepted_completion_pct >= 0 AND "
                "accepted_completion_pct <= 100)"
            ),
            name="ck_service_acceptance_pct",
        ),
        Index("ix_service_acceptances_org_id", "organization_id"),
        Index("ix_service_acceptances_work_id", "service_work_record_id"),
        Index("ix_service_acceptances_milestone_id", "service_milestone_id"),
        Index("ix_service_acceptances_reviewer", "reviewer_user_id"),
        Index("ix_service_acceptances_decision", "decision"),
        {"comment": "Independent acceptance/rejection decisions for service work"},
    )


# =============================================================================
# DELIVERY EVIDENCE INGESTION & PROVENANCE
# =============================================================================


class DeliveryEvidence(Base):
    """Evidence record extracted from delivery-related documents.

    Links DocumentHub documents and TruthOCR extractions to delivery records.
    """

    __tablename__ = "delivery_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="Source document in DocumentHub",
    )

    ocr_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        comment="TruthOCR job that processed this document",
    )

    evidence_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "delivery_challan | goods_receipt_note | "
            "proof_of_delivery | carrier_confirmation | "
            "dispatch_record | packing_list | "
            "inspection_report | signed_acknowledgment | "
            "service_completion_certificate | work_report "
            "| timesheet | acceptance_certificate | other"
        ),
    )

    evidence_type_confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0"),
        comment="Classification confidence 0.0-1.0",
    )

    # Extracted key fields
    supplier_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    supplier_tax_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    buyer_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    shipment_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    shipment_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    purchase_order_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    purchase_order_reference_normalized: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    delivery_reference: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )

    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    delivery_location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    recipient_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    recipient_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    signature_detected: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
    )

    signature_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
    )

    # Line items extracted
    extracted_items: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Array of extracted line items: "
            "[{'description': '...', 'quantity': n, "
            "'uom': '...', 'product_code': '...'}]"
        ),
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
        comment="rule_based | tesseract | pdf_text | hybrid",
    )

    extraction_confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=True,
        comment="Overall extraction confidence",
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
            name="fk_delivery_evidence_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_delivery_evidence_doc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_delivery_evidence_ocr",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "evidence_type IN "
                "('delivery_challan','goods_receipt_note','pr"
                "oof_of_delivery','carrier_confirmation','dis"
                "patch_record','packing_list','inspection_rep"
                "ort','signed_acknowledgment','service_comple"
                "tion_certificate','work_report','timesheet',"
                "'acceptance_certificate','other')"
            ),
            name="ck_delivery_evidence_type",
        ),
        CheckConstraint(
            "status IN ('extracted','classified','mapped','verified','disputed','rejected')",
            name="ck_delivery_evidence_status",
        ),
        CheckConstraint(
            "evidence_type_confidence >= 0 AND evidence_type_confidence <= 1",
            name="ck_delivery_evidence_type_conf",
        ),
        Index("ix_delivery_evidence_org_id", "organization_id"),
        Index("ix_delivery_evidence_doc_id", "document_id"),
        Index("ix_delivery_evidence_ocr_id", "ocr_job_id"),
        Index("ix_delivery_evidence_type", "evidence_type"),
        Index("ix_delivery_evidence_shipment_ref", "shipment_reference_normalized"),
        Index("ix_delivery_evidence_po_ref", "purchase_order_reference_normalized"),
        Index("ix_delivery_evidence_delivery_date", "delivery_date"),
        Index("ix_delivery_evidence_status", "status"),
        {"comment": "Delivery evidence extracted from documents via TruthOCR"},
    )


class EvidenceMapping(Base):
    """Mapping between extracted evidence and delivery records.

    Links DeliveryEvidence to specific shipment, GRN, service work, etc.
    """

    __tablename__ = "deliveryproof_evidence_mappings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    delivery_evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Target entity (polymorphic)
    target_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "shipment | shipment_item | goods_receipt | "
            "goods_receipt_item | inspection_record | "
            "acceptance_record | service_agreement | "
            "service_milestone | service_work_record | "
            "service_acceptance | delivery_event"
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
            ["delivery_evidence_id"],
            ["delivery_evidence.id"],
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
                "('shipment','shipment_item','goods_receipt',"
                "'goods_receipt_item','inspection_record','ac"
                "ceptance_record','service_agreement','servic"
                "e_milestone','service_work_record','service_"
                "acceptance','delivery_event')"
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
        Index("ix_deliveryproof_evidence_mappings_org_id", "organization_id"),
        Index("ix_deliveryproof_evidence_mappings_evidence_id", "delivery_evidence_id"),
        Index(
            "ix_deliveryproof_evidence_mappings_target", "target_entity_type", "target_entity_id"
        ),
        Index("ix_deliveryproof_evidence_mappings_method", "mapping_method"),
        {"comment": "Mappings between extracted evidence and delivery records"},
    )


class EvidenceProvenance(Base):
    """Provenance and authenticity metadata for delivery evidence.

    Tracks the chain of custody and integrity indicators.
    """

    __tablename__ = "deliveryproof_evidence_provenance"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    delivery_evidence_id: Mapped[uuid.UUID] = mapped_column(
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
            ["delivery_evidence_id"],
            ["delivery_evidence.id"],
            name="fk_evidence_provenance_evidence",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["original_document_id"],
            ["documents.id"],
            name="fk_evidence_provenance_doc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_evidence_provenance_ocr",
            ondelete="SET NULL",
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
        {"comment": "Provenance and authenticity metadata for delivery evidence"},
    )


# =============================================================================
# DELIVERY TIMELINE & EVENT RECONSTRUCTION
# =============================================================================


class DeliveryTimelineEvent(Base):
    """Reconstructed delivery timeline event.

    Aggregates events from multiple sources (shipment tracking, carrier delivery,
    internal receipt, inspection, acceptance) into a single timeline.
    """

    __tablename__ = "delivery_timeline_events"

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

    shipment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Event classification
    event_category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "dispatch | transit | carrier_delivery | "
            "receipt | inspection | acceptance | "
            "service_start | service_milestone | "
            "service_acceptance"
        ),
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Specific event type within category",
    )

    # Timestamp
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        comment="When the event occurred",
    )

    event_timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
        comment="IANA timezone of event_timestamp",
    )

    # Source
    source_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "shipment_event | delivery_event | "
            "goods_receipt | inspection_record | "
            "acceptance_record | service_work_record | "
            "service_acceptance | manual_entry"
        ),
    )

    source_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        comment="ID of the source record",
    )

    source_reliability: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
        comment="high | medium | low - assessed reliability of this source",
    )

    # Event details
    description: Mapped[str] = mapped_column(
        Text(),
        nullable=False,
    )

    location: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    actor: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="Who performed or reported the event",
    )

    actor_role: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    # Confidence
    confidence: Mapped[Decimal] = mapped_column(
        Numeric(precision=3, scale=2),
        nullable=False,
        default=Decimal("0.5"),
        comment="0.0-1.0 confidence in this event's accuracy",
    )

    # Metadata
    event_metadata: Mapped[dict | None] = mapped_column(
        JSONBType(),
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
            name="fk_delivery_timeline_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_timeline_po",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_delivery_timeline_shipment",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "event_category IN "
                "('dispatch','transit','carrier_delivery','re"
                "ceipt','inspection','acceptance','service_st"
                "art','service_milestone','service_acceptance"
                "')"
            ),
            name="ck_timeline_event_category",
        ),
        CheckConstraint(
            "source_reliability IN ('high','medium','low')",
            name="ck_timeline_source_reliability",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_timeline_confidence",
        ),
        Index("ix_delivery_timeline_org_id", "organization_id"),
        Index("ix_delivery_timeline_po_id", "purchase_order_id"),
        Index("ix_delivery_timeline_shipment_id", "shipment_id"),
        Index("ix_delivery_timeline_timestamp", "event_timestamp"),
        Index("ix_delivery_timeline_category", "event_category"),
        Index("ix_delivery_timeline_source", "source_type", "source_entity_id"),
        {"comment": "Reconstructed delivery timeline events from multiple sources"},
    )


class EventSourceReliability(Base):
    """Reliability assessment for event sources."""

    __tablename__ = "event_source_reliability"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    source_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "e.g., 'carrier_api', 'edi', 'email_parse', "
            "'manual_entry', 'internal_grn', "
            "'inspection', 'acceptance'"
        ),
    )

    source_system: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        comment="Specific system (e.g., 'fedex', 'ups', 'dhl', 'supplier_portal')",
    )

    default_reliability: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="medium",
        comment="high | medium | low",
    )

    reliability_factors: Mapped[dict | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment=(
            "Factors affecting reliability: "
            "{'digital_signature': true, 'gps_verified': "
            "false, 'known_template': true, "
            "'historical_accuracy': 0.95}"
        ),
    )

    last_assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    assessed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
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

    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_event_source_reliability_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["assessed_by_user_id"],
            ["users.id"],
            name="fk_event_source_reliability_assessor",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "default_reliability IN ('high','medium','low')",
            name="ck_event_source_reliability_default",
        ),
        UniqueConstraint(
            "organization_id",
            "source_type",
            "source_system",
            name="uq_event_source_reliability_org_type_system",
        ),
        Index("ix_event_source_reliability_org", "organization_id"),
        {"comment": "Reliability assessments for event sources"},
    )


# =============================================================================
# DELIVERY VERIFICATION ENGINE
# =============================================================================


class DeliveryVerificationJob(Base):
    """Orchestration job for delivery verification.

    Runs the matching, reconciliation, and discrepancy detection engines.
    """

    __tablename__ = "delivery_verification_jobs"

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
        comment="Specific PO to verify, NULL for batch",
    )

    verification_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="goods_receipt | service_completion | full_delivery | scheduled_batch",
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
        comment="Verification config used for this run",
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

    critical_discrepancies: Mapped[int] = mapped_column(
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
            name="fk_delivery_verification_jobs_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_verification_jobs_po",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_delivery_verification_jobs_initiator",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "verification_type IN "
                "('goods_receipt','service_completion','full_"
                "delivery','scheduled_batch')"
            ),
            name="ck_verification_type",
        ),
        CheckConstraint(
            "status IN ('queued','running','completed','failed','partial')",
            name="ck_verification_status",
        ),
        Index("ix_delivery_verification_org_id", "organization_id"),
        Index("ix_delivery_verification_po_id", "purchase_order_id"),
        Index("ix_delivery_verification_status", "status"),
        Index("ix_delivery_verification_created_at", "created_at"),
        {"comment": "Delivery verification orchestration jobs"},
    )


class DeliveryMatchResult(Base):
    """PO-to-receipt/service match result."""

    __tablename__ = "delivery_match_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    verification_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Matched entity
    matched_entity_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="goods_receipt | service_acceptance | shipment",
    )

    matched_entity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Match quality
    match_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="exact | fuzzy | manual | system_suggested",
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

    # Status
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="proposed",
        comment="proposed | confirmed | rejected | superseded",
    )

    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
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
            name="fk_delivery_match_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verification_job_id"],
            ["delivery_verification_jobs.id"],
            name="fk_delivery_match_job",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_match_po",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_delivery_match_confirmer",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "matched_entity_type IN ('goods_receipt','service_acceptance','shipment')",
            name="ck_delivery_match_entity_type",
        ),
        CheckConstraint(
            "match_type IN ('exact','fuzzy','manual','system_suggested')",
            name="ck_delivery_match_type",
        ),
        CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 1",
            name="ck_delivery_match_confidence",
        ),
        CheckConstraint(
            "status IN ('proposed','confirmed','rejected','superseded')",
            name="ck_delivery_match_status",
        ),
        Index("ix_delivery_match_org_id", "organization_id"),
        Index("ix_delivery_match_job_id", "verification_job_id"),
        Index("ix_delivery_match_po_id", "purchase_order_id"),
        Index("ix_delivery_match_entity", "matched_entity_type", "matched_entity_id"),
        {"comment": "PO-to-receipt/service match results from verification engine"},
    )


class FulfilmentReconciliation(Base):
    """Cumulative quantity reconciliation for a purchase order.

    Deterministic calculation of ordered vs shipped vs received vs accepted.
    """

    __tablename__ = "fulfilment_reconciliation"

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
        unique=True,
    )

    po_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    # Ordered
    quantity_ordered: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
    )

    # Shipped (sum across all shipments)
    quantity_shipped: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Received (sum across all GRNs)
    quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Inspected
    quantity_inspected: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Accepted
    quantity_accepted: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Rejected
    quantity_rejected: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
    )

    # Derived
    quantity_outstanding: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
        comment="Ordered - accepted (what remains to be fulfilled)",
    )

    quantity_excess: Mapped[Decimal] = mapped_column(
        Numeric(precision=18, scale=6),
        nullable=False,
        default=Decimal("0"),
        comment="Received - ordered (if positive)",
    )

    # Fulfilment percentages
    shipped_pct: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    received_pct: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    accepted_pct: Mapped[Decimal] = mapped_column(
        Numeric(precision=5, scale=2),
        nullable=False,
        default=Decimal("0"),
    )

    # Status
    fulfilment_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending",
        comment=(
            "pending | partially_shipped | shipped | "
            "partially_received | received | "
            "partially_accepted | fully_accepted | "
            "over_delivered | disputed"
        ),
    )

    last_calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=sa.text("now()"),
    )

    calculation_version: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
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
            name="fk_fulfilment_reconciliation_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_fulfilment_reconciliation_po",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_fulfilment_reconciliation_po_item",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            (
                "fulfilment_status IN "
                "('pending','partially_shipped','shipped','pa"
                "rtially_received','received','partially_acce"
                "pted','fully_accepted','over_delivered','dis"
                "puted')"
            ),
            name="ck_fulfilment_status",
        ),
        CheckConstraint(
            (
                "quantity_ordered >= 0 AND quantity_shipped "
                ">= 0 AND quantity_received >= 0 AND "
                "quantity_inspected >= 0 AND "
                "quantity_accepted >= 0 AND quantity_rejected "
                ">= 0"
            ),
            name="ck_fulfilment_quantities_nonneg",
        ),
        Index("ix_fulfilment_org_id", "organization_id"),
        Index("ix_fulfilment_po_id", "purchase_order_id"),
        Index("ix_fulfilment_status", "fulfilment_status"),
        {"comment": "Cumulative fulfilment reconciliation per PO line item"},
    )


class DeliveryDiscrepancy(Base):
    """Discrepancy detected by the verification engine."""

    __tablename__ = "delivery_discrepancies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    verification_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    # Discrepancy classification
    discrepancy_code: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "Standardized code: SHIP-001, RECV-001, "
            "INSP-001, ACCEPT-001, SRVC-001, EVID-001, "
            "TIME-001"
        ),
    )

    discrepancy_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        comment="shipment | receipt | inspection | acceptance | service | evidence | timeline",
    )

    severity: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default="warning",
        comment="info | warning | error | critical",
    )

    # Affected entities
    purchase_order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    affected_entity_type: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    affected_entity_id: Mapped[uuid.UUID | None] = mapped_column(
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

    # Source of discrepancy
    source_records: Mapped[list[dict] | None] = mapped_column(
        JSONBType(),
        nullable=True,
        comment="Source records that triggered this discrepancy",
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
            name="fk_delivery_discrepancies_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["verification_job_id"],
            ["delivery_verification_jobs.id"],
            name="fk_delivery_discrepancies_job",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_discrepancies_po",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            (
                "discrepancy_category IN "
                "('shipment','receipt','inspection','acceptan"
                "ce','service','evidence','timeline')"
            ),
            name="ck_delivery_discrepancy_category",
        ),
        CheckConstraint(
            "severity IN ('info','warning','error','critical')",
            name="ck_delivery_discrepancy_severity",
        ),
        CheckConstraint(
            (
                "status IN "
                "('open','acknowledged','investigating','reso"
                "lved','waived','escalated','false_positive')"
            ),
            name="ck_delivery_discrepancy_status",
        ),
        Index("ix_delivery_discrepancies_org_id", "organization_id"),
        Index("ix_delivery_discrepancies_job_id", "verification_job_id"),
        Index("ix_delivery_discrepancies_po_id", "purchase_order_id"),
        Index("ix_delivery_discrepancies_category", "discrepancy_category"),
        Index("ix_delivery_discrepancies_severity", "severity"),
        Index("ix_delivery_discrepancies_status", "status"),
        Index("ix_delivery_discrepancies_code", "discrepancy_code"),
        {"comment": "Discrepancies detected by delivery verification engine"},
    )


class DeliveryVerificationDecision(Base):
    """Human review decision on a delivery discrepancy."""

    __tablename__ = "delivery_verification_decisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    discrepancy_id: Mapped[uuid.UUID] = mapped_column(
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
            name="fk_delivery_verification_decisions_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["discrepancy_id"],
            ["delivery_discrepancies.id"],
            name="fk_delivery_verification_decisions_discrepancy",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_delivery_verification_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            (
                "decision IN "
                "('accepted','corrected','waived','escalated'"
                ",'deferred','false_positive','requires_addit"
                "ional_evidence')"
            ),
            name="ck_delivery_verification_decision",
        ),
        Index("ix_delivery_verification_decisions_org_id", "organization_id"),
        Index("ix_delivery_verification_decisions_discrepancy_id", "discrepancy_id"),
        Index("ix_delivery_verification_decisions_reviewer", "reviewer_user_id"),
        {"comment": "Human review decisions on delivery discrepancies"},
    )


# =============================================================================
# AUDIT & LIFECYCLE
# =============================================================================


class DeliveryAuditEvent(Base):
    """Immutable audit trail for all delivery operations."""

    __tablename__ = "delivery_audit_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=sa.text("gen_random_uuid()"),
    )

    event_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment=(
            "shipment_created | shipment_dispatched | "
            "carrier_event_recorded | "
            "delivery_event_recorded | grn_created | "
            "receipt_recorded | inspection_performed | "
            "acceptance_decided | service_work_submitted "
            "| service_accepted | evidence_ingested | "
            "evidence_mapped | verification_run | "
            "discrepancy_created | decision_made | "
            "timeline_reconstructed"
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
            name="fk_delivery_audit_actor",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_delivery_audit_org",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_delivery_audit_outcome",
        ),
        Index("ix_delivery_audit_org_time", "organization_id", "occurred_at"),
        Index("ix_delivery_audit_entity_time", "entity_type", "entity_id", "occurred_at"),
        Index("ix_delivery_audit_correlation", "correlation_id"),
        Index("ix_delivery_audit_event_type", "event_type"),
        {"comment": "Immutable audit trail for all delivery operations"},
    )


class DeliveryStatusHistory(Base):
    """State transition history for delivery entities."""

    __tablename__ = "delivery_status_history"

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
            name="fk_delivery_status_history_org",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["transitioned_by_user_id"],
            ["users.id"],
            name="fk_delivery_status_history_actor",
            ondelete="SET NULL",
        ),
        Index("ix_delivery_status_history_org_id", "organization_id"),
        Index("ix_delivery_status_history_entity", "entity_type", "entity_id"),
        Index("ix_delivery_status_history_time", "transitioned_at"),
        {"comment": "State transition history for delivery entities"},
    )


# =============================================================================
# EXPORTS
# =============================================================================

__all__ = [
    # Shipment & Dispatch
    "Shipment",
    "ShipmentItem",
    "ShipmentEvent",
    # Delivery Events
    "DeliveryEvent",
    "DeliveryEventSource",
    # Inspection & Acceptance
    "InspectionRecord",
    "AcceptanceRecord",
    # Service Completion
    "ServiceAgreement",
    "ServiceMilestone",
    "ServiceWorkRecord",
    "ServiceAcceptance",
    # Evidence
    "DeliveryEvidence",
    "EvidenceMapping",
    "EvidenceProvenance",
    # Timeline
    "DeliveryTimelineEvent",
    "EventSourceReliability",
    # Verification Engine
    "DeliveryVerificationJob",
    "DeliveryMatchResult",
    "FulfilmentReconciliation",
    "DeliveryDiscrepancy",
    "DeliveryVerificationDecision",
    # Audit
    "DeliveryAuditEvent",
    "DeliveryStatusHistory",
]
