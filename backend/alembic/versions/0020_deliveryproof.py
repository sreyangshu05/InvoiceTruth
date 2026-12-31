"""Create DeliveryProof delivery verification tables.

Revision ID: 0020_deliveryproof
Revises: 0019_purchaseverify
Create Date: 2026-12-08

P10-003 — DeliveryProof Database Schema & Migration Implementation

Creates core delivery verification tables:
- Shipment & dispatch management
- Delivery events (carrier-reported)
- Goods receipt inspection & acceptance
- Service completion verification
- Evidence ingestion & provenance
- Timeline reconstruction
- Verification engine (matching, reconciliation, discrepancies)
- Audit & status history

All tables are tenant-scoped via organization_id FK to organizations.id.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy import Index
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0020_deliveryproof"
down_revision: str | None = "0019_purchaseverify"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ============================================================
    # SHIPMENTS
    # ============================================================
    op.create_table(
        "shipments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
            comment="Stable internal shipment identifier",
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Owning organization (tenant)",
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference purchase order (FK to purchase_orders)",
        ),
        sa.Column(
            "supplier_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Supplier entity (FK to entities)",
        ),
        sa.Column(
            "carrier_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Carrier entity if known (FK to entities)",
        ),
        sa.Column(
            "shipment_number",
            sa.String(64),
            nullable=False,
            comment="Supplier's shipment/dispatch reference",
        ),
        sa.Column(
            "shipment_number_normalized",
            sa.String(64),
            nullable=False,
            comment="Normalized shipment reference for matching",
        ),
        sa.Column(
            "dispatch_date",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Date/time goods were dispatched",
        ),
        sa.Column(
            "expected_delivery_date",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Expected delivery date per carrier/supplier",
        ),
        sa.Column(
            "origin_address_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Dispatch origin (FK to entity_addresses)",
        ),
        sa.Column(
            "destination_address_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Delivery destination (FK to entity_addresses)",
        ),
        sa.Column(
            "tracking_number",
            sa.String(128),
            nullable=True,
            comment="Carrier tracking number",
        ),
        sa.Column(
            "tracking_url",
            sa.String(512),
            nullable=True,
            comment="Carrier tracking URL",
        ),
        sa.Column(
            "shipment_method",
            sa.String(64),
            nullable=True,
            comment="Shipping method (e.g., 'air', 'ground', 'sea', 'courier')",
        ),
        sa.Column(
            "incoterms",
            sa.String(32),
            nullable=True,
            comment="Incoterms (e.g., 'FOB', 'CIF', 'DAP', 'DDP')",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="planned",
            comment="planned | dispatched | in_transit | delivery_attempted | delivered_carrier | exception | cancelled",
        ),
        sa.Column(
            "total_shipped_quantity",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
            comment="Sum of line item shipped quantities",
        ),
        sa.Column(
            "notes",
            sa.Text(),
            nullable=True,
            comment="Internal notes on shipment",
        ),
        sa.Column(
            "supplier_notes",
            sa.Text(),
            nullable=True,
            comment="Notes from supplier",
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="User who created the shipment record",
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
            name="fk_shipments_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_shipments_po",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_entity_id"],
            ["entities.id"],
            name="fk_shipments_supplier",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["carrier_entity_id"],
            ["entities.id"],
            name="fk_shipments_carrier",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["origin_address_id"],
            ["entity_addresses.id"],
            name="fk_shipments_origin_addr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["destination_address_id"],
            ["entity_addresses.id"],
            name="fk_shipments_dest_addr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_shipments_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('planned','dispatched','in_transit','delivery_attempted','delivered_carrier','exception','cancelled')",
            name="ck_shipments_status",
        ),
        sa.CheckConstraint(
            "total_shipped_quantity >= 0",
            name="ck_shipments_total_qty_nonneg",
        ),
        Index(
            "uq_ship_org_num",
            "organization_id",
            "shipment_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_ship_org", "organization_id"),
        Index("ix_ship_po", "purchase_order_id"),
        Index("ix_ship_sup", "supplier_entity_id"),
        Index("ix_ship_car", "carrier_entity_id"),
        Index("ix_ship_status", "status"),
        Index("ix_ship_disp_dt", "dispatch_date"),
        Index("ix_ship_trk", "tracking_number"),
        comment="Shipment/dispatch records from suppliers",
    )

    # ============================================================
    # SHIPMENT ITEMS
    # ============================================================
    op.create_table(
        "shipment_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "shipment_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "po_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Reference purchase order item (FK to purchase_order_items)",
        ),
        sa.Column(
            "line_number",
            sa.Integer(),
            nullable=False,
            comment="Line number within shipment",
        ),
        sa.Column(
            "product_code",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "product_description",
            sa.String(512),
            nullable=False,
        ),
        sa.Column(
            "quantity_shipped",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
        ),
        sa.Column(
            "unit_of_measure",
            sa.String(32),
            nullable=True,
        ),
        sa.Column(
            "batch_number",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "serial_numbers",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of serial numbers for serialized items",
        ),
        sa.Column(
            "packaging_type",
            sa.String(64),
            nullable=True,
            comment="Packaging type (e.g., 'pallet', 'carton', 'drum')",
        ),
        sa.Column(
            "packages_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "weight_kg",
            sa.Numeric(precision=12, scale=3),
            nullable=True,
        ),
        sa.Column(
            "dimensions_cm",
            postgresql.JSONB(),
            nullable=True,
            comment="Dimensions: {'length': x, 'width': y, 'height': z}",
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
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_shipment_items_shipment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_shipment_items_po_item",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "quantity_shipped > 0",
            name="ck_shipment_items_qty_pos",
        ),
        sa.UniqueConstraint(
            "shipment_id",
            "line_number",
            name="uq_shpitem_shp_line",
        ),
        Index("ix_shpit_shp", "shipment_id"),
        Index("ix_shpit_poit", "po_item_id"),
        Index("ix_shpit_batch", "batch_number"),
        comment="Line items within a shipment",
    )

    # ============================================================
    # SHIPMENT EVENTS (Carrier tracking)
    # ============================================================
    op.create_table(
        "shipment_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "shipment_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
            comment="picked_up | departed_facility | arrived_facility | out_for_delivery | delivery_attempted | delivered | exception | returned | delayed",
        ),
        sa.Column(
            "event_timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When the event occurred (carrier time)",
        ),
        sa.Column(
            "event_timestamp_timezone",
            sa.String(64),
            nullable=True,
            comment="IANA timezone of event_timestamp (e.g., 'America/New_York')",
        ),
        sa.Column(
            "location",
            sa.String(255),
            nullable=True,
            comment="Facility or location name",
        ),
        sa.Column(
            "location_address",
            sa.Text(),
            nullable=True,
            comment="Full address if available",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
            comment="Carrier-provided description",
        ),
        sa.Column(
            "source_system",
            sa.String(64),
            nullable=False,
            comment="Source of event (e.g., 'carrier_api', 'manual_entry', 'edi', 'email_parse')",
        ),
        sa.Column(
            "source_reference",
            sa.String(128),
            nullable=True,
            comment="External reference ID from carrier system",
        ),
        sa.Column(
            "raw_payload",
            postgresql.JSONB(),
            nullable=True,
            comment="Original carrier event payload",
        ),
        sa.Column(
            "confidence",
            sa.String(16),
            nullable=False,
            server_default="high",
            comment="high | medium | low - reliability of this event",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_shipment_events_shipment",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "event_type IN ('picked_up','departed_facility','arrived_facility','out_for_delivery','delivery_attempted','delivered','exception','returned','delayed')",
            name="ck_shipment_events_type",
        ),
        sa.CheckConstraint(
            "confidence IN ('high','medium','low')",
            name="ck_shipment_events_confidence",
        ),
        Index("ix_shpevt_shp", "shipment_id"),
        Index("ix_shpevt_ts", "event_timestamp"),
        Index("ix_shpevt_type", "event_type"),
        comment="Carrier tracking events for shipments",
    )

    # ============================================================
    # DELIVERY EVENTS (Carrier-reported delivery claims)
    # ============================================================
    op.create_table(
        "delivery_events",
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
            "shipment_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Link to shipment if known",
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Link to PO if shipment not yet linked",
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
            comment="delivered | delivery_attempted | refused | returned | partial_delivery | exception",
        ),
        sa.Column(
            "reported_delivery_timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Carrier-reported delivery timestamp",
        ),
        sa.Column(
            "reported_delivery_timezone",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "delivery_location",
            sa.String(255),
            nullable=True,
            comment="Location description per carrier",
        ),
        sa.Column(
            "delivery_address",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "recipient_name",
            sa.String(255),
            nullable=True,
            comment="Name of person who received per carrier",
        ),
        sa.Column(
            "recipient_role",
            sa.String(64),
            nullable=True,
            comment="Role of recipient (e.g., 'employee', 'security', 'reception', 'unknown')",
        ),
        sa.Column(
            "signature_present",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Carrier reports signature obtained",
        ),
        sa.Column(
            "signature_image_reference",
            sa.String(512),
            nullable=True,
            comment="Reference to signature image if available",
        ),
        sa.Column(
            "electronic_acknowledgment",
            sa.String(128),
            nullable=True,
            comment="Electronic acknowledgment ID (e.g., from carrier portal)",
        ),
        sa.Column(
            "photo_evidence_references",
            postgresql.JSONB(),
            nullable=True,
            comment="References to delivery photos",
        ),
        sa.Column(
            "gps_coordinates",
            postgresql.JSONB(),
            nullable=True,
            comment="{'lat': x, 'lon': y, 'accuracy_m': z}",
        ),
        sa.Column(
            "carrier_notes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "source_system",
            sa.String(64),
            nullable=False,
            comment="carrier_api | carrier_portal | edi | email_parse | manual_entry",
        ),
        sa.Column(
            "source_reference",
            sa.String(128),
            nullable=False,
            comment="External ID in carrier system",
        ),
        sa.Column(
            "raw_payload",
            postgresql.JSONB(),
            nullable=True,
        ),
        sa.Column(
            "confidence",
            sa.String(16),
            nullable=False,
            server_default="high",
            comment="high | medium | low",
        ),
        sa.Column(
            "matched_goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Link to internal GRN if matched",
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
            name="fk_delivery_events_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_delivery_events_shipment",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_events_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["matched_goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_delivery_events_grn",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "event_type IN ('delivered','delivery_attempted','refused','returned','partial_delivery','exception')",
            name="ck_delivery_events_type",
        ),
        sa.CheckConstraint(
            "confidence IN ('high','medium','low')",
            name="ck_delivery_events_confidence",
        ),
        Index("ix_devt_org", "organization_id"),
        Index("ix_devt_ship", "shipment_id"),
        Index("ix_devt_po", "purchase_order_id"),
        Index("ix_devt_rep_ts", "reported_delivery_timestamp"),
        Index("ix_devt_type", "event_type"),
        Index("ix_devt_grn", "matched_goods_receipt_id"),
        comment="Carrier-reported delivery events (NOT buyer receipt)",
    )

    # ============================================================
    # DELIVERY EVENT SOURCES
    # ============================================================
    op.create_table(
        "delivery_event_sources",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "delivery_event_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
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
            comment="TruthOCR job that extracted this event",
        ),
        sa.Column(
            "extraction_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
        ),
        sa.Column(
            "extraction_method",
            sa.String(32),
            nullable=True,
            comment="rule_based | tesseract | pdf_text | hybrid",
        ),
        sa.Column(
            "extracted_fields",
            postgresql.JSONB(),
            nullable=True,
            comment="Fields extracted that support this event",
        ),
        sa.Column(
            "reviewer_confirmed",
            sa.Boolean(),
            nullable=True,
            comment="Human reviewer confirmed this evidence supports the event",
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
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["delivery_event_id"],
            ["delivery_events.id"],
            name="fk_delivery_event_sources_event",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_delivery_event_sources_doc",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_delivery_event_sources_ocr",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_delivery_event_sources_reviewer",
            ondelete="SET NULL",
        ),
        Index("ix_deevt_src_evt", "delivery_event_id"),
        Index("ix_deevt_src_doc", "document_id"),
        comment="Evidence sources linking delivery events to documents/OCR",
    )

    # ============================================================
    # INSPECTION RECORDS
    # ============================================================
    op.create_table(
        "inspection_records",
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
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "goods_receipt_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "inspection_number",
            sa.String(64),
            nullable=False,
            comment="Internal inspection reference",
        ),
        sa.Column(
            "inspection_type",
            sa.String(32),
            nullable=False,
            server_default="standard",
            comment="standard | incoming_quality | first_article | regulatory | custom",
        ),
        sa.Column(
            "inspection_status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | in_progress | completed | skipped",
        ),
        sa.Column(
            "inspector_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "inspection_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "inspection_location",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "overall_condition",
            sa.String(32),
            nullable=True,
            comment="acceptable | minor_defects | major_defects | damaged | destroyed",
        ),
        sa.Column(
            "quantity_inspected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_accepted",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_rejected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_quarantined",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "defect_descriptions",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of defect records: [{'code': '...', 'description': '...', 'severity': '...', 'quantity': n}]",
        ),
        sa.Column(
            "acceptance_criteria_ref",
            sa.String(128),
            nullable=True,
            comment="Reference to quality standard or inspection checklist",
        ),
        sa.Column(
            "passed_acceptance_criteria",
            sa.Boolean(),
            nullable=True,
        ),
        sa.Column(
            "inspection_photos",
            postgresql.JSONB(),
            nullable=True,
            comment="References to inspection photos",
        ),
        sa.Column(
            "inspection_documents",
            postgresql.JSONB(),
            nullable=True,
            comment="References to inspection certificates/reports",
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
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_inspection_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_inspection_records_grn",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_item_id"],
            ["goods_receipt_items.id"],
            name="fk_inspection_records_grn_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["inspector_user_id"],
            ["users.id"],
            name="fk_inspection_records_inspector",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "inspection_type IN ('standard','incoming_quality','first_article','regulatory','custom')",
            name="ck_inspection_type",
        ),
        sa.CheckConstraint(
            "inspection_status IN ('pending','in_progress','completed','skipped')",
            name="ck_inspection_status",
        ),
        sa.CheckConstraint(
            "overall_condition IS NULL OR overall_condition IN ('acceptable','minor_defects','major_defects','damaged','destroyed')",
            name="ck_inspection_condition",
        ),
        sa.CheckConstraint(
            "quantity_inspected >= 0 AND quantity_accepted >= 0 AND quantity_rejected >= 0 AND quantity_quarantined >= 0",
            name="ck_inspection_quantities_nonneg",
        ),
        sa.CheckConstraint(
            "quantity_accepted + quantity_rejected + quantity_quarantined <= quantity_inspected",
            name="ck_inspection_qty_sum",
        ),
        Index("ix_insp_org", "organization_id"),
        Index("ix_insp_grn", "goods_receipt_id"),
        Index("ix_insp_grnit", "goods_receipt_item_id"),
        Index("ix_insp_insp", "inspector_user_id"),
        Index("ix_insp_dt", "inspection_date"),
        Index("ix_insp_status", "inspection_status"),
        comment="Quality inspection records for received goods",
    )

    # ============================================================
    # ACCEPTANCE RECORDS
    # ============================================================
    op.create_table(
        "acceptance_records",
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
            "goods_receipt_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "goods_receipt_item_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="NULL = acceptance decision for entire GRN",
        ),
        sa.Column(
            "acceptance_type",
            sa.String(32),
            nullable=False,
            comment="full_acceptance | partial_acceptance | conditional_acceptance | rejection | return_to_supplier",
        ),
        sa.Column(
            "decision",
            sa.String(32),
            nullable=False,
            comment="accepted | rejected | conditional | on_hold",
        ),
        sa.Column(
            "quantity_accepted",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_rejected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Authorized reviewer who made the decision",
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
            "conditions",
            postgresql.JSONB(),
            nullable=True,
            comment="Conditions for conditional acceptance",
        ),
        sa.Column(
            "based_on_inspection_ids",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of inspection record IDs this decision is based on",
        ),
        sa.Column(
            "requires_return_authorization",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "return_authorization_number",
            sa.String(64),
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
            name="fk_acceptance_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_id"],
            ["goods_receipts.id"],
            name="fk_acceptance_records_grn",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["goods_receipt_item_id"],
            ["goods_receipt_items.id"],
            name="fk_acceptance_records_grn_item",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_acceptance_records_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "acceptance_type IN ('full_acceptance','partial_acceptance','conditional_acceptance','rejection','return_to_supplier')",
            name="ck_acceptance_type",
        ),
        sa.CheckConstraint(
            "decision IN ('accepted','rejected','conditional','on_hold')",
            name="ck_acceptance_decision",
        ),
        sa.CheckConstraint(
            "quantity_accepted >= 0 AND quantity_rejected >= 0",
            name="ck_acceptance_quantities_nonneg",
        ),
        Index("ix_acpt_org", "organization_id"),
        Index("ix_acpt_grn", "goods_receipt_id"),
        Index("ix_acpt_grnit", "goods_receipt_item_id"),
        Index("ix_acpt_rev", "reviewer_user_id"),
        Index("ix_acpt_dec", "decision"),
        comment="Formal acceptance/rejection decisions for received goods",
    )

    # ============================================================
    # SERVICE AGREEMENTS
    # ============================================================
    op.create_table(
        "service_agreements",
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
            comment="Associated PO (optional for standalone service contracts)",
        ),
        sa.Column(
            "supplier_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "agreement_number",
            sa.String(64),
            nullable=False,
            comment="Contract/agreement number",
        ),
        sa.Column(
            "agreement_number_normalized",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "title",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "service_category",
            sa.String(64),
            nullable=True,
            comment="maintenance | consulting | software | cleaning | inspection | installation | other",
        ),
        sa.Column(
            "service_location_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="Where service is performed (FK to entity_addresses)",
        ),
        sa.Column(
            "start_date",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "end_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "is_recurring",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "recurrence_pattern",
            sa.String(64),
            nullable=True,
            comment="daily | weekly | monthly | quarterly | annually | custom",
        ),
        sa.Column(
            "recurrence_config",
            postgresql.JSONB(),
            nullable=True,
            comment="Custom recurrence configuration",
        ),
        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
            server_default="USD",
        ),
        sa.Column(
            "total_contract_value",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
        ),
        sa.Column(
            "billing_frequency",
            sa.String(32),
            nullable=True,
            comment="per_milestone | monthly | quarterly | upon_completion",
        ),
        sa.Column(
            "requires_formal_acceptance",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
        sa.Column(
            "acceptance_criteria",
            sa.Text(),
            nullable=True,
            comment="General acceptance criteria for the service",
        ),
        sa.Column(
            "auto_accept_after_days",
            sa.Integer(),
            nullable=True,
            comment="Auto-accept if no review within N days",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="draft",
            comment="draft | active | suspended | completed | terminated | expired",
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
            name="fk_service_agreements_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_service_agreements_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_entity_id"],
            ["entities.id"],
            name="fk_service_agreements_supplier",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["service_location_id"],
            ["entity_addresses.id"],
            name="fk_service_agreements_location",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name="fk_service_agreements_creator",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('draft','active','suspended','completed','terminated','expired')",
            name="ck_service_agreements_status",
        ),
        sa.CheckConstraint(
            "service_category IS NULL OR service_category IN ('maintenance','consulting','software','cleaning','inspection','installation','other')",
            name="ck_service_category",
        ),
        Index(
            "uq_svcagr_org_num",
            "organization_id",
            "agreement_number_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_svagr_org", "organization_id"),
        Index("ix_svagr_po", "purchase_order_id"),
        Index("ix_svagr_sup", "supplier_entity_id"),
        Index("ix_svagr_status", "status"),
        comment="Service agreements for service completion verification",
    )

    # ============================================================
    # SERVICE MILESTONES
    # ============================================================
    op.create_table(
        "service_milestones",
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
            "service_agreement_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "milestone_number",
            sa.String(32),
            nullable=False,
            comment="Sequential or custom milestone identifier",
        ),
        sa.Column(
            "name",
            sa.String(255),
            nullable=False,
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "expected_deliverables",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of expected deliverables: [{'name': '...', 'type': 'document|artifact|report', 'description': '...', 'acceptance_criteria': '...'}]",
        ),
        sa.Column(
            "completion_criteria",
            sa.Text(),
            nullable=True,
            comment="Criteria that define milestone completion",
        ),
        sa.Column(
            "planned_start_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "planned_end_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "actual_start_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "actual_end_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "period_start",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Service period start (for recurring services)",
        ),
        sa.Column(
            "period_end",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Service period end (for recurring services)",
        ),
        sa.Column(
            "period_sequence",
            sa.Integer(),
            nullable=True,
            comment="Sequence number for recurring periods (1, 2, 3...)",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | in_progress | submitted | under_review | accepted | rejected | on_hold | cancelled",
        ),
        sa.Column(
            "requires_acceptance",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
        sa.Column(
            "acceptance_criteria",
            sa.Text(),
            nullable=True,
            comment="Milestone-specific acceptance criteria (overrides agreement default)",
        ),
        sa.Column(
            "auto_accept_after_days",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "milestone_value",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Value associated with this milestone",
        ),
        sa.Column(
            "billing_trigger",
            sa.Boolean(),
            nullable=False,
            server_default="false",
            comment="Whether milestone completion triggers billing",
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
            name="fk_service_milestones_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_agreement_id"],
            ["service_agreements.id"],
            name="fk_service_milestones_agreement",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "status IN ('pending','in_progress','submitted','under_review','accepted','rejected','on_hold','cancelled')",
            name="ck_service_milestones_status",
        ),
        sa.UniqueConstraint(
            "service_agreement_id",
            "milestone_number",
            name="uq_service_milestones_agreement_number",
        ),
        Index("ix_svms_org", "organization_id"),
        Index("ix_svms_agr", "service_agreement_id"),
        Index("ix_svms_status", "status"),
        Index("ix_svms_per", "period_start", "period_end"),
        Index("ix_svms_seq", "period_sequence"),
        comment="Contractual milestones within service agreements",
    )

    # ============================================================
    # SERVICE WORK RECORDS
    # ============================================================
    op.create_table(
        "service_work_records",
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
            "service_milestone_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "service_provider_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Entity that performed the work",
        ),
        sa.Column(
            "work_reference",
            sa.String(128),
            nullable=False,
            comment="Provider's work order/ticket/reference number",
        ),
        sa.Column(
            "work_reference_normalized",
            sa.String(128),
            nullable=False,
        ),
        sa.Column(
            "work_start_timestamp",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "work_end_timestamp",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "personnel",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of personnel: [{'name': '...', 'role': '...', 'hours': n, 'employee_id': '...'}]",
        ),
        sa.Column(
            "total_hours",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
        ),
        sa.Column(
            "work_description",
            sa.Text(),
            nullable=False,
            comment="Description of work performed",
        ),
        sa.Column(
            "deliverables_produced",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of deliverables: [{'name': '...', 'type': '...', 'reference': '...', 'location': '...'}]",
        ),
        sa.Column(
            "completion_statement",
            sa.Text(),
            nullable=True,
            comment="Provider's statement of completion",
        ),
        sa.Column(
            "claimed_completion_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Provider's claimed completion percentage (0-100)",
        ),
        sa.Column(
            "supporting_documents",
            postgresql.JSONB(),
            nullable=True,
            comment="References to supporting documents in DocumentHub",
        ),
        sa.Column(
            "evidence_ocr_job_ids",
            postgresql.JSONB(),
            nullable=True,
            comment="TruthOCR job IDs for evidence extraction",
        ),
        sa.Column(
            "status",
            sa.String(32),
            nullable=False,
            server_default="draft",
            comment="draft | submitted | under_review | additional_info_requested | accepted | rejected",
        ),
        sa.Column(
            "submitted_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="User who submitted on behalf of provider",
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "reviewer_notes",
            sa.Text(),
            nullable=True,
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
            name="fk_service_work_records_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_milestone_id"],
            ["service_milestones.id"],
            name="fk_service_work_records_milestone",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_provider_entity_id"],
            ["entities.id"],
            name="fk_service_work_records_provider",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"],
            ["users.id"],
            name="fk_service_work_records_submitter",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "status IN ('draft','submitted','under_review','additional_info_requested','accepted','rejected')",
            name="ck_service_work_status",
        ),
        sa.CheckConstraint(
            "claimed_completion_pct IS NULL OR (claimed_completion_pct >= 0 AND claimed_completion_pct <= 100)",
            name="ck_service_work_completion_pct",
        ),
        sa.Index(
            "uq_svcwork_org_ms_ref",
            "organization_id",
            "service_milestone_id",
            "work_reference_normalized",
            unique=True,
            postgresql_where=sa.text("is_deleted = FALSE"),
        ),
        Index("ix_svwk_org", "organization_id"),
        Index("ix_svwk_ms", "service_milestone_id"),
        Index("ix_svwk_prov", "service_provider_entity_id"),
        Index("ix_svwk_status", "status"),
        Index("ix_svwk_subdt", "submitted_at"),
        comment="Service provider work submissions / completion claims",
    )

    # ============================================================
    # SERVICE ACCEPTANCES
    # ============================================================
    op.create_table(
        "service_acceptances",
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
            "service_work_record_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "service_milestone_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "acceptance_type",
            sa.String(32),
            nullable=False,
            comment="full_acceptance | partial_acceptance | conditional_acceptance | rejection | revision_required",
        ),
        sa.Column(
            "decision",
            sa.String(32),
            nullable=False,
            comment="accepted | rejected | conditional | revision_required",
        ),
        sa.Column(
            "accepted_completion_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Reviewer's accepted completion percentage",
        ),
        sa.Column(
            "accepted_value",
            sa.Numeric(precision=19, scale=4),
            nullable=True,
            comment="Accepted value for billing",
        ),
        sa.Column(
            "reviewer_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Authorized reviewer",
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
            "conditions",
            postgresql.JSONB(),
            nullable=True,
            comment="Conditions for conditional acceptance",
        ),
        sa.Column(
            "revision_requirements",
            sa.Text(),
            nullable=True,
            comment="Required revisions if revision_required",
        ),
        sa.Column(
            "based_on_evidence_ids",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of evidence/inspection record IDs this decision is based on",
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
            name="fk_service_acceptances_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_work_record_id"],
            ["service_work_records.id"],
            name="fk_service_acceptances_work",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_milestone_id"],
            ["service_milestones.id"],
            name="fk_service_acceptances_milestone",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_service_acceptances_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "acceptance_type IN ('full_acceptance','partial_acceptance','conditional_acceptance','rejection','revision_required')",
            name="ck_service_acceptance_type",
        ),
        sa.CheckConstraint(
            "decision IN ('accepted','rejected','conditional','revision_required')",
            name="ck_service_acceptance_decision",
        ),
        sa.CheckConstraint(
            "accepted_completion_pct IS NULL OR (accepted_completion_pct >= 0 AND accepted_completion_pct <= 100)",
            name="ck_service_acceptance_pct",
        ),
        Index("ix_svacp_org", "organization_id"),
        Index("ix_svacp_wk", "service_work_record_id"),
        Index("ix_svacp_ms", "service_milestone_id"),
        Index("ix_svacp_rev", "reviewer_user_id"),
        Index("ix_svacp_dec", "decision"),
        comment="Independent acceptance/rejection decisions for service work",
    )

    # ============================================================
    # DELIVERY EVIDENCE
    # ============================================================
    op.create_table(
        "delivery_evidence",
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
            "document_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="Source document in DocumentHub",
        ),
        sa.Column(
            "ocr_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
            comment="TruthOCR job that processed this document",
        ),
        sa.Column(
            "evidence_type",
            sa.String(64),
            nullable=False,
            comment="delivery_challan | goods_receipt_note | proof_of_delivery | carrier_confirmation | dispatch_record | packing_list | inspection_report | signed_acknowledgment | service_completion_certificate | work_report | timesheet | acceptance_certificate | other",
        ),
        sa.Column(
            "evidence_type_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            server_default="0",
            comment="Classification confidence 0.0-1.0",
        ),
        sa.Column(
            "supplier_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "supplier_tax_id",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "buyer_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "shipment_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "shipment_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "purchase_order_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "purchase_order_reference_normalized",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "delivery_reference",
            sa.String(128),
            nullable=True,
        ),
        sa.Column(
            "delivery_date",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "delivery_location",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "recipient_name",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "recipient_role",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "signature_detected",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        sa.Column(
            "signature_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
        ),
        sa.Column(
            "extracted_items",
            postgresql.JSONB(),
            nullable=True,
            comment="Array of extracted line items: [{'description': '...', 'quantity': n, 'uom': '...', 'product_code': '...'}]",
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
            comment="rule_based | tesseract | pdf_text | hybrid",
        ),
        sa.Column(
            "extraction_confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=True,
            comment="Overall extraction confidence",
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
            name="fk_delivery_evidence_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name="fk_delivery_evidence_doc",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_job_id"],
            ["ocr_jobs.id"],
            name="fk_delivery_evidence_ocr",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "evidence_type IN ('delivery_challan','goods_receipt_note','proof_of_delivery','carrier_confirmation','dispatch_record','packing_list','inspection_report','signed_acknowledgment','service_completion_certificate','work_report','timesheet','acceptance_certificate','other')",
            name="ck_delivery_evidence_type",
        ),
        sa.CheckConstraint(
            "status IN ('extracted','classified','mapped','verified','disputed','rejected')",
            name="ck_delivery_evidence_status",
        ),
        sa.CheckConstraint(
            "evidence_type_confidence >= 0 AND evidence_type_confidence <= 1",
            name="ck_delivery_evidence_type_conf",
        ),
        Index("ix_devid_org", "organization_id"),
        Index("ix_devid_doc", "document_id"),
        Index("ix_devid_ocr", "ocr_job_id"),
        Index("ix_devid_type", "evidence_type"),
        Index("ix_devid_shipref", "shipment_reference_normalized"),
        Index("ix_devid_poref", "purchase_order_reference_normalized"),
        Index("ix_devid_deldt", "delivery_date"),
        Index("ix_devid_status", "status"),
        comment="Delivery evidence extracted from documents via TruthOCR",
    )

    # ============================================================
    # EVIDENCE MAPPINGS
    # ============================================================
    op.create_table(
        "deliveryproof_evidence_mappings",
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
            "delivery_evidence_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "target_entity_type",
            sa.String(64),
            nullable=False,
            comment="shipment | shipment_item | goods_receipt | goods_receipt_item | inspection_record | acceptance_record | service_agreement | service_milestone | service_work_record | service_acceptance | delivery_event",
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
            ["delivery_evidence_id"],
            ["delivery_evidence.id"],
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
            "target_entity_type IN ('shipment','shipment_item','goods_receipt','goods_receipt_item','inspection_record','acceptance_record','service_agreement','service_milestone','service_work_record','service_acceptance','delivery_event')",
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
        Index("ix_evmap_org", "organization_id"),
        Index("ix_evmap_evid", "delivery_evidence_id"),
        Index("ix_evmap_tgt", "target_entity_type", "target_entity_id"),
        Index("ix_evmap_meth", "mapping_method"),
        comment="Mappings between extracted evidence and delivery records",
    )

    # ============================================================
    # EVIDENCE PROVENANCE
    # ============================================================
    op.create_table(
        "deliveryproof_evidence_provenance",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "delivery_evidence_id",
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
            ["delivery_evidence_id"],
            ["delivery_evidence.id"],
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
        comment="Provenance and authenticity metadata for delivery evidence",
    )

    # ============================================================
    # DELIVERY TIMELINE EVENTS
    # ============================================================
    op.create_table(
        "delivery_timeline_events",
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
            "shipment_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "event_category",
            sa.String(64),
            nullable=False,
            comment="dispatch | transit | carrier_delivery | receipt | inspection | acceptance | service_start | service_milestone | service_acceptance",
        ),
        sa.Column(
            "event_type",
            sa.String(64),
            nullable=False,
            comment="Specific event type within category",
        ),
        sa.Column(
            "event_timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When the event occurred",
        ),
        sa.Column(
            "event_timezone",
            sa.String(64),
            nullable=False,
            server_default="UTC",
            comment="IANA timezone of event_timestamp",
        ),
        sa.Column(
            "source_type",
            sa.String(64),
            nullable=False,
            comment="shipment_event | delivery_event | goods_receipt | inspection_record | acceptance_record | service_work_record | service_acceptance | manual_entry",
        ),
        sa.Column(
            "source_entity_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            comment="ID of the source record",
        ),
        sa.Column(
            "source_reliability",
            sa.String(16),
            nullable=False,
            server_default="medium",
            comment="high | medium | low - assessed reliability of this source",
        ),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "location",
            sa.String(255),
            nullable=True,
        ),
        sa.Column(
            "actor",
            sa.String(255),
            nullable=True,
            comment="Who performed or reported the event",
        ),
        sa.Column(
            "actor_role",
            sa.String(64),
            nullable=True,
        ),
        sa.Column(
            "confidence",
            sa.Numeric(precision=3, scale=2),
            nullable=False,
            server_default="0.5",
            comment="0.0-1.0 confidence in this event's accuracy",
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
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
            name="fk_delivery_timeline_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_timeline_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["shipment_id"],
            ["shipments.id"],
            name="fk_delivery_timeline_shipment",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "event_category IN ('dispatch','transit','carrier_delivery','receipt','inspection','acceptance','service_start','service_milestone','service_acceptance')",
            name="ck_timeline_event_category",
        ),
        sa.CheckConstraint(
            "source_reliability IN ('high','medium','low')",
            name="ck_timeline_source_reliability",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_timeline_confidence",
        ),
        Index("ix_deltl_org", "organization_id"),
        Index("ix_deltl_po", "purchase_order_id"),
        Index("ix_deltl_ship", "shipment_id"),
        Index("ix_deltl_ts", "event_timestamp"),
        Index("ix_deltl_cat", "event_category"),
        Index("ix_deltl_src", "source_type", "source_entity_id"),
        comment="Reconstructed delivery timeline events from multiple sources",
    )

    # ============================================================
    # EVENT SOURCE RELIABILITY
    # ============================================================
    op.create_table(
        "event_source_reliability",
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
            sa.String(64),
            nullable=False,
            comment="e.g., 'carrier_api', 'edi', 'email_parse', 'manual_entry', 'internal_grn', 'inspection', 'acceptance'",
        ),
        sa.Column(
            "source_system",
            sa.String(64),
            nullable=True,
            comment="Specific system (e.g., 'fedex', 'ups', 'dhl', 'supplier_portal')",
        ),
        sa.Column(
            "default_reliability",
            sa.String(16),
            nullable=False,
            server_default="medium",
            comment="high | medium | low",
        ),
        sa.Column(
            "reliability_factors",
            postgresql.JSONB(),
            nullable=True,
            comment="Factors affecting reliability: {'digital_signature': true, 'gps_verified': false, 'known_template': true, 'historical_accuracy': 0.95}",
        ),
        sa.Column(
            "last_assessed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "assessed_by_user_id",
            postgresql.UUID(as_uuid=True),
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
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_event_source_reliability_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["assessed_by_user_id"],
            ["users.id"],
            name="fk_event_source_reliability_assessor",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "default_reliability IN ('high','medium','low')",
            name="ck_event_source_reliability_default",
        ),
        sa.UniqueConstraint(
            "organization_id",
            "source_type",
            "source_system",
            name="uq_evtsrc_org_type_sys",
        ),
        Index("ix_esr_org", "organization_id"),
        comment="Reliability assessments for event sources",
    )

    # ============================================================
    # DELIVERY VERIFICATION JOBS
    # ============================================================
    op.create_table(
        "delivery_verification_jobs",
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
            comment="Specific PO to verify, NULL for batch",
        ),
        sa.Column(
            "verification_type",
            sa.String(32),
            nullable=False,
            comment="goods_receipt | service_completion | full_delivery | scheduled_batch",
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
            comment="Verification config used for this run",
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
            "critical_discrepancies",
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
            name="fk_delivery_verification_jobs_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_verification_jobs_po",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            name="fk_delivery_verification_jobs_initiator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "verification_type IN ('goods_receipt','service_completion','full_delivery','scheduled_batch')",
            name="ck_verification_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','completed','failed','partial')",
            name="ck_verification_status",
        ),
        Index("ix_dvjob_org", "organization_id"),
        Index("ix_dvjob_po", "purchase_order_id"),
        Index("ix_dvjob_status", "status"),
        Index("ix_dvjob_created", "created_at"),
        comment="Delivery verification orchestration jobs",
    )

    # ============================================================
    # DELIVERY MATCH RESULTS
    # ============================================================
    op.create_table(
        "delivery_match_results",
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
            "verification_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "matched_entity_type",
            sa.String(64),
            nullable=False,
            comment="goods_receipt | service_acceptance | shipment",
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
            comment="exact | fuzzy | manual | system_suggested",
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
            "status",
            sa.String(32),
            nullable=False,
            server_default="proposed",
            comment="proposed | confirmed | rejected | superseded",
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
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_delivery_match_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verification_job_id"],
            ["delivery_verification_jobs.id"],
            name="fk_delivery_match_job",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_match_po",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_user_id"],
            ["users.id"],
            name="fk_delivery_match_confirmer",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "matched_entity_type IN ('goods_receipt','service_acceptance','shipment')",
            name="ck_delivery_match_entity_type",
        ),
        sa.CheckConstraint(
            "match_type IN ('exact','fuzzy','manual','system_suggested')",
            name="ck_delivery_match_type",
        ),
        sa.CheckConstraint(
            "match_confidence >= 0 AND match_confidence <= 1",
            name="ck_delivery_match_confidence",
        ),
        sa.CheckConstraint(
            "status IN ('proposed','confirmed','rejected','superseded')",
            name="ck_delivery_match_status",
        ),
        Index("ix_dmatch_org", "organization_id"),
        Index("ix_dmatch_job", "verification_job_id"),
        Index("ix_dmatch_po", "purchase_order_id"),
        Index("ix_dmatch_ent", "matched_entity_type", "matched_entity_id"),
        comment="PO-to-receipt/service match results from verification engine",
    )

    # ============================================================
    # FULFILMENT RECONCILIATION
    # ============================================================
    op.create_table(
        "fulfilment_reconciliation",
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
            "quantity_shipped",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_received",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_inspected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_accepted",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_rejected",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "quantity_outstanding",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
            comment="Ordered - accepted (what remains to be fulfilled)",
        ),
        sa.Column(
            "quantity_excess",
            sa.Numeric(precision=18, scale=6),
            nullable=False,
            server_default="0",
            comment="Received - ordered (if positive)",
        ),
        sa.Column(
            "shipped_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "received_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "accepted_pct",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "fulfilment_status",
            sa.String(32),
            nullable=False,
            server_default="pending",
            comment="pending | partially_shipped | shipped | partially_received | received | partially_accepted | fully_accepted | over_delivered | disputed",
        ),
        sa.Column(
            "last_calculated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "calculation_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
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
            name="fk_fulfilment_reconciliation_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_fulfilment_reconciliation_po",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["po_item_id"],
            ["purchase_order_items.id"],
            name="fk_fulfilment_reconciliation_po_item",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "fulfilment_status IN ('pending','partially_shipped','shipped','partially_received','received','partially_accepted','fully_accepted','over_delivered','disputed')",
            name="ck_fulfilment_status",
        ),
        sa.CheckConstraint(
            "quantity_ordered >= 0 AND quantity_shipped >= 0 AND quantity_received >= 0 AND quantity_inspected >= 0 AND quantity_accepted >= 0 AND quantity_rejected >= 0",
            name="ck_fulfilment_quantities_nonneg",
        ),
        sa.UniqueConstraint(
            "purchase_order_id",
            "po_item_id",
            name="uq_fulfil_po_item",
        ),
        Index("ix_fulfil_org", "organization_id"),
        Index("ix_fulfil_po", "purchase_order_id"),
        Index("ix_fulfil_status", "fulfilment_status"),
        comment="Cumulative fulfilment reconciliation per PO line item",
    )

    # ============================================================
    # DELIVERY DISCREPANCIES
    # ============================================================
    op.create_table(
        "delivery_discrepancies",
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
            "verification_job_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "discrepancy_code",
            sa.String(64),
            nullable=False,
            comment="Standardized code: SHIP-001, RECV-001, INSP-001, ACCEPT-001, SRVC-001, EVID-001, TIME-001",
        ),
        sa.Column(
            "discrepancy_category",
            sa.String(32),
            nullable=False,
            comment="shipment | receipt | inspection | acceptance | service | evidence | timeline",
        ),
        sa.Column(
            "severity",
            sa.String(16),
            nullable=False,
            server_default="warning",
            comment="info | warning | error | critical",
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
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
            comment="Source records that triggered this discrepancy",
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
            name="fk_delivery_discrepancies_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["verification_job_id"],
            ["delivery_verification_jobs.id"],
            name="fk_delivery_discrepancies_job",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["purchase_order_id"],
            ["purchase_orders.id"],
            name="fk_delivery_discrepancies_po",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "discrepancy_category IN ('shipment','receipt','inspection','acceptance','service','evidence','timeline')",
            name="ck_delivery_discrepancy_category",
        ),
        sa.CheckConstraint(
            "severity IN ('info','warning','error','critical')",
            name="ck_delivery_discrepancy_severity",
        ),
        sa.CheckConstraint(
            "status IN ('open','acknowledged','investigating','resolved','waived','escalated','false_positive')",
            name="ck_delivery_discrepancy_status",
        ),
        Index("ix_ddisc_org", "organization_id"),
        Index("ix_ddisc_job", "verification_job_id"),
        Index("ix_ddisc_po", "purchase_order_id"),
        Index("ix_ddisc_cat", "discrepancy_category"),
        Index("ix_ddisc_sev", "severity"),
        Index("ix_ddisc_status", "status"),
        Index("ix_ddisc_code", "discrepancy_code"),
        comment="Discrepancies detected by delivery verification engine",
    )

    # ============================================================
    # DELIVERY VERIFICATION DECISIONS
    # ============================================================
    op.create_table(
        "delivery_verification_decisions",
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
            "discrepancy_id",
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
            name="fk_delivery_verification_decisions_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["discrepancy_id"],
            ["delivery_discrepancies.id"],
            name="fk_delivery_verification_decisions_discrepancy",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name="fk_delivery_verification_decisions_reviewer",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('accepted','corrected','waived','escalated','deferred','false_positive','requires_additional_evidence')",
            name="ck_delivery_verification_decision",
        ),
        Index("ix_dvdec_org", "organization_id"),
        Index("ix_dvdec_disc", "discrepancy_id"),
        Index("ix_dvdec_rev", "reviewer_user_id"),
        comment="Human review decisions on delivery discrepancies",
    )

    # ============================================================
    # DELIVERY AUDIT EVENTS
    # ============================================================
    op.create_table(
        "delivery_audit_events",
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
            comment="shipment_created | shipment_dispatched | carrier_event_recorded | delivery_event_recorded | grn_created | receipt_recorded | inspection_performed | acceptance_decided | service_work_submitted | service_accepted | evidence_ingested | evidence_mapped | verification_run | discrepancy_created | decision_made | timeline_reconstructed",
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
            name="fk_delivery_audit_actor",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name="fk_delivery_audit_org",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "outcome IN ('success','denied','failure')",
            name="ck_delivery_audit_outcome",
        ),
        Index("ix_daud_org_tm", "organization_id", "occurred_at"),
        Index("ix_daud_ent_tm", "entity_type", "entity_id", "occurred_at"),
        Index("ix_daud_corr", "correlation_id"),
        Index("ix_daud_type", "event_type"),
        comment="Immutable audit trail for all delivery operations",
    )

    # ============================================================
    # DELIVERY STATUS HISTORY
    # ============================================================
    op.create_table(
        "delivery_status_history",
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
            name="fk_delivery_status_history_org",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transitioned_by_user_id"],
            ["users.id"],
            name="fk_delivery_status_history_actor",
            ondelete="SET NULL",
        ),
        Index("ix_dst_org", "organization_id"),
        Index("ix_dst_ent", "entity_type", "entity_id"),
        Index("ix_dst_time", "transitioned_at"),
        comment="State transition history for delivery entities",
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table("delivery_status_history")
    op.drop_table("delivery_audit_events")
    op.drop_table("delivery_verification_decisions")
    op.drop_table("delivery_discrepancies")
    op.drop_table("fulfilment_reconciliation")
    op.drop_table("delivery_match_results")
    op.drop_table("delivery_verification_jobs")
    op.drop_table("event_source_reliability")
    op.drop_table("delivery_timeline_events")
    op.drop_table("deliveryproof_evidence_provenance")
    op.drop_table("deliveryproof_evidence_mappings")
    op.drop_table("delivery_evidence")
    op.drop_table("service_acceptances")
    op.drop_table("service_work_records")
    op.drop_table("service_milestones")
    op.drop_table("service_agreements")
    op.drop_table("acceptance_records")
    op.drop_table("inspection_records")
    op.drop_table("delivery_event_sources")
    op.drop_table("delivery_events")
    op.drop_table("shipment_events")
    op.drop_table("shipment_items")
    op.drop_table("shipments")
