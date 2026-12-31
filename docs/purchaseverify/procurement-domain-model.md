# PurchaseVerify Domain Model

## Overview

This document describes the core domain model for the PurchaseVerify module (Phase 09) of InvoiceTruth. The domain model implements a complete procurement verification system integrating with DocumentHub, TruthOCR, and EntityLink.

---

## Core Entities

### Purchase Requisition

Represents a pre-PO request for goods/services. Optional step in procurement flow.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `document_number` | String(64) | Human-readable requisition number |
| `title` | String(255) | Brief description |
| `description` | Text | Detailed justification |
| `status` | String(32) | `draft \| submitted \| approved \| rejected \| converted \| cancelled` |
| `requested_by_user_id` | UUID | Requester (FK → users) |
| `approved_by_user_id` | UUID | Approver (FK → users) |
| `approved_at` | DateTime | Approval timestamp |
| `converted_to_po_id` | UUID | Linked PO if converted (FK → purchase_orders) |
| `requested_delivery_date` | Date | Needed-by date |
| `currency` | String(3) | ISO 4217 currency code |
| `total_estimated_amount` | Numeric(19,4) | Estimated total |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |
| `is_deleted` | Boolean | Soft delete flag |
| `deleted_at` | DateTime | Deletion timestamp |

### Purchase Requisition Item

Line items within a requisition.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `requisition_id` | UUID | Parent requisition (FK → purchase_requisitions) |
| `line_number` | Integer | Display order |
| `description` | String(512) | Item description |
| `quantity` | Numeric(18,6) | Requested quantity |
| `unit_of_measure` | String(32) | UOM (e.g., EA, KG, M) |
| `unit_price_estimate` | Numeric(19,4) | Estimated unit price |
| `product_code` | String(64) | Internal product/SKU code |
| `product_category` | String(64) | Category for budgeting |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

### Purchase Order

Core procurement document representing a commitment to purchase.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `document_number` | String(64) | Human-readable PO number (unique per org) |
| `revision_number` | Integer | Current revision (default: 1) |
| `supplier_entity_id` | UUID | Supplier (FK → entities) |
| `bill_to_entity_id` | UUID | Billing entity (FK → entities) |
| `ship_to_entity_id` | UUID | Shipping entity (FK → entities) |
| `status` | String(32) | `draft \| pending_approval \| approved \| sent \| acknowledged \| partially_received \| received \| invoiced \| closed \| cancelled` |
| `currency` | String(3) | ISO 4217 currency code |
| `subtotal` | Numeric(19,4) | Sum of line totals before discounts/tax |
| `discount_amount` | Numeric(19,4) | Header-level discount |
| `tax_amount` | Numeric(19,4) | Header-level tax |
| `total_amount` | Numeric(19,4) | Grand total |
| `payment_terms` | String(128) | e.g., "Net 30", "2/10 Net 30" |
| `delivery_terms` | String(128) | Incoterms or delivery instructions |
| `requested_delivery_date` | Date | Requested delivery |
| `promised_delivery_date` | Date | Supplier commitment |
| `notes` | Text | Internal notes |
| `supplier_notes` | Text | Notes for supplier |
| `created_by_user_id` | UUID | Creator (FK → users) |
| `approved_by_user_id` | UUID | Approver (FK → users) |
| `approved_at` | DateTime | Approval timestamp |
| `sent_at` | DateTime | Sent to supplier timestamp |
| `acknowledged_at` | DateTime | Supplier acknowledgment |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |
| `is_deleted` | Boolean | Soft delete flag |
| `deleted_at` | DateTime | Deletion timestamp |

### Purchase Order Item

Line items within a purchase order.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `purchase_order_id` | UUID | Parent PO (FK → purchase_orders) |
| `line_number` | Integer | Display order |
| `description` | String(512) | Item description |
| `quantity` | Numeric(18,6) | Ordered quantity |
| `unit_of_measure` | String(32) | UOM |
| `unit_price` | Numeric(19,4) | Unit price |
| `discount_percent` | Numeric(5,2) | Line discount % |
| `discount_amount` | Numeric(19,4) | Calculated discount amount |
| `tax_rate` | Numeric(5,4) | Tax rate (e.g., 0.085 for 8.5%) |
| `tax_amount` | Numeric(19,4) | Calculated tax amount |
| `line_total` | Numeric(19,4) | `quantity * unit_price - discount_amount + tax_amount` |
| `product_code` | String(64) | Product/SKU |
| `product_category` | String(64) | Category |
| `quantity_received` | Numeric(18,6) | Cumulative received qty |
| `quantity_invoiced` | Numeric(18,6) | Cumulative invoiced qty |
| `notes` | Text | Line-specific notes |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

### Purchase Order Revision

Tracks changes to purchase orders for audit/compliance.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `purchase_order_id` | UUID | Parent PO (FK → purchase_orders) |
| `revision_number` | Integer | Sequential revision number |
| `revision_type` | String(32) | `amendment \| cancellation \| reinstatement \| modification` |
| `changed_fields` | JSONB | Field-level changes |
| `previous_values` | JSONB | Previous state snapshot |
| `new_values` | JSONB | New state snapshot |
| `reason` | Text | Business justification |
| `requested_by_user_id` | UUID | Requester (FK → users) |
| `approved_by_user_id` | UUID | Approver (FK → users) |
| `approved_at` | DateTime | Approval timestamp |
| `effective_date` | Date | When change takes effect |
| `created_at` | DateTime | Creation timestamp |

### Supplier Quotation

Quotation received from supplier in response to RFQ.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `document_number` | String(64) | Quote number (unique per org) |
| `supplier_entity_id` | UUID | Supplier (FK → entities) |
| `requested_by_user_id` | UUID | Requester (FK → users) |
| `status` | String(32) | `pending \| submitted \| accepted \| rejected \| expired \| withdrawn` |
| `currency` | String(3) | ISO 4217 currency code |
| `subtotal` | Numeric(19,4) | Sum of line totals |
| `discount_amount` | Numeric(19,4) | Discount |
| `tax_amount` | Numeric(19,4) | Tax |
| `total_amount` | Numeric(19,4) | Grand total |
| `valid_until` | DateTime | Quote expiration |
| `notes` | Text | Internal notes |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |
| `is_deleted` | Boolean | Soft delete flag |
| `deleted_at` | DateTime | Deletion timestamp |

### Purchase Invoice

Invoice received from supplier, linked to DocumentHub document and TruthOCR extraction.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `document_id` | UUID | Source document (FK → documents) |
| `supplier_entity_id` | UUID | Invoice supplier (FK → entities) |
| `supplier_alias_id` | UUID | Supplier trading name used (FK → entity_aliases) |
| `invoice_number` | String(128) | Supplier's invoice number |
| `invoice_number_normalized` | String(128) | Normalized for matching |
| `invoice_date` | Date | Invoice date |
| `due_date` | Date | Payment due date |
| `po_reference` | String(64) | PO reference from invoice |
| `po_reference_normalized` | String(64) | Normalized PO reference |
| `extraction_method` | String(32) | `rule_based \| tesseract \| pdf_text \| hybrid` |
| `extraction_confidence` | Numeric(3,2) | OCR confidence 0.0-1.0 |
| `extraction_revision` | Integer | TruthOCR extraction revision |
| `status` | String(32) | `pending_extraction \| extracted \| matched \| matched_with_discrepancies \| verified \| disputed \| cancelled` |
| `currency` | String(3) | ISO 4217 currency code |
| `subtotal` | Numeric(19,4) | Sum of line totals |
| `discount_amount` | Numeric(19,4) | Invoice-level discount |
| `tax_amount` | Numeric(19,4) | Invoice-level tax |
| `total_amount` | Numeric(19,4) | Grand total |
| `matched_po_id` | UUID | Matched PO if any (FK → purchase_orders) |
| `match_status` | String(32) | `no_match \| matched \| partial_match \| multiple_matches` |
| `match_confidence` | Numeric(3,2) | Matching confidence 0.0-1.0 |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |
| `is_deleted` | Boolean | Soft delete flag |
| `deleted_at` | DateTime | Deletion timestamp |

### Purchase Invoice Item

Line items within a purchase invoice.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `invoice_id` | UUID | Parent invoice (FK → purchase_invoices) |
| `line_number` | Integer | Display order |
| `description` | String(512) | Item description |
| `quantity` | Numeric(18,6) | Invoiced quantity |
| `unit_of_measure` | String(32) | UOM |
| `unit_price` | Numeric(19,4) | Unit price |
| `discount_percent` | Numeric(5,2) | Line discount % |
| `discount_amount` | Numeric(19,4) | Discount amount |
| `tax_rate` | Numeric(5,4) | Tax rate |
| `tax_amount` | Numeric(19,4) | Tax amount |
| `line_total` | Numeric(19,4) | Line total |
| `product_code` | String(64) | Product/SKU |
| `product_category` | String(64) | Category |
| `po_line_reference` | String(64) | Reference to PO line if matched |
| `quantity_received` | Numeric(18,6) | Qty per goods receipt |
| `quantity_accepted` | Numeric(18,6) | Qty accepted after inspection |
| `notes` | Text | Line notes |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

---

## Matching & Verification Entities

### Invoice PO Match

Links an invoice to a purchase order (many-to-many, as invoices can span multiple POs).

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `invoice_id` | UUID | Invoice (FK → purchase_invoices) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `match_type` | String(32) | `exact \| fuzzy \| manual \| system_suggested` |
| `match_confidence` | Numeric(3,2) | 0.0-1.0 |
| `matched_by_user_id` | UUID | User who confirmed (FK → users) |
| `matched_at` | DateTime | Match timestamp |
| `status` | String(32) | `proposed \| confirmed \| rejected` |

### PO Invoice Match

Result of the matching engine comparing PO to invoice.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `purchase_invoice_id` | UUID | Invoice (FK → purchase_invoices) |
| `overall_status` | String(32) | `perfect_match \| quantity_mismatch \| price_mismatch \| tax_mismatch \| quantity_and_price_mismatch \| missing_lines \| extra_lines \| not_matched` |
| `overall_confidence` | Numeric(3,2) | 0.0-1.0 |
| `match_method` | String(32) | `automatic \| semi_automatic \| manual` |
| `matched_by_user_id` | UUID | User who reviewed (FK → users) |
| `matched_at` | DateTime | Match timestamp |
| `notes` | Text | Matching notes |

### Goods Receipt

Record of goods received against a PO (for three-way matching).

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `document_number` | String(64) | Receipt number |
| `received_date` | Date | Actual receipt date |
| `received_by_user_id` | UUID | Receiver (FK → users) |
| `carrier` | String(128) | Shipping carrier |
| `tracking_number` | String(128) | Tracking reference |
| `delivery_note_number` | String(128) | Supplier delivery note |
| `status` | String(32) | `draft \| posted \| inspected \| accepted \| rejected \| partially_accepted` |
| `notes` | Text | Receiving notes |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

### Goods Receipt Item

Line items within a goods receipt.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `goods_receipt_id` | UUID | Parent receipt (FK → goods_receipts) |
| `purchase_order_item_id` | UUID | PO line item (FK → purchase_order_items) |
| `line_number` | Integer | Display order |
| `quantity_received` | Numeric(18,6) | Quantity received |
| `quantity_accepted` | Numeric(18,6) | Quantity accepted after inspection |
| `quantity_rejected` | Numeric(18,6) | Quantity rejected |
| `rejection_reason` | String(255) | Reason for rejection |
| `batch_number` | String(64) | Lot/batch tracking |
| `serial_numbers` | JSONB | Array of serial numbers |
| `notes` | Text | Line notes |

### Three Way Match

Complete three-way match: PO + Invoice + Goods Receipt.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `purchase_invoice_id` | UUID | Invoice (FK → purchase_invoices) |
| `goods_receipt_id` | UUID | Receipt (FK → goods_receipts) |
| `overall_status` | String(32) | `verified \| partial_match \| discrepancy_found \| failed` |
| `quantity_match` | Boolean | Qty: PO = Invoice = Receipt |
| `price_match` | Boolean | Price: PO = Invoice |
| `tax_match` | Boolean | Tax calculations match |
| `total_match` | Boolean | Totals reconcile |
| `matched_at` | DateTime | Match completion timestamp |
| `matched_by_user_id` | UUID | Reviewer (FK → users) |
| `notes` | Text | Match notes |

---

## Verification & Discrepancy Entities

### Verification Finding

Individual discrepancy detected by the verification engine.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `po_invoice_match_id` | UUID | Link to match (FK → po_invoice_matches) |
| `three_way_match_id` | UUID | Link to 3-way match (FK → three_way_matches) |
| `finding_type` | String(64) | `quantity_mismatch \| price_mismatch \| tax_mismatch \| tax_rate_mismatch \| currency_mismatch \| missing_po_reference \| duplicate_invoice \| duplicate_billing \| unauthorized_charge \| missing_line_item \| extra_line_item \| duplicate_line_item \| tax_calculation_error \| rounding_error \| missing_receipt \| excess_quantity \| short_quantity \| overbilling \| underbilling` |
| `severity` | String(16) | `info \| warning \| error \| critical` |
| `title` | String(255) | Brief finding title |
| `description` | Text | Detailed description |
| `expected_value` | Text | Expected value |
| `actual_value` | Text | Actual value |
| `field_references` | JSONB | JSON array of field paths |
| `rule_code` | String(64) | Internal rule identifier |
| `rule_metadata` | JSONB | Additional rule parameters |
| `detected_at` | DateTime | Detection timestamp |
| `resolved_at` | DateTime | Resolution timestamp |
| `resolved_by_user_id` | UUID | Resolver (FK → users) |
| `resolution_note` | Text | Resolution explanation |
| `status` | String(32) | `open \| acknowledged \| resolved \| waived \| escalated` |

### Verification Decision

Human review decision on a verification finding.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `verification_finding_id` | UUID | Finding (FK → verification_findings) |
| `decision` | String(32) | `accepted \| corrected \| waived \| escalated \| deferred` |
| `corrected_value` | Text | Corrected value if `corrected` |
| `reviewer_user_id` | UUID | Reviewer (FK → users) |
| `reviewed_at` | DateTime | Review timestamp |
| `review_note` | Text | Reviewer comments |

### Discrepancy

Catalog of discrepancies for tracking and reporting.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant isolation (FK → organizations) |
| `discrepancy_code` | String(64) | Standardized code (e.g., "QTY-001") |
| `title` | String(255) | Brief title |
| `description` | Text | Full description |
| `category` | String(32) | `quantity \| price \| tax \| currency \| documentation \| delivery \| other` |
| `severity` | String(16) | `info \| warning \| error \| critical` |
| `default_resolution` | String(32) | `accept \| reject \| negotiate \| escalate` |
| `is_active` | Boolean | Active in catalog |
| `created_at` | DateTime | Creation timestamp |

### Discrepancy Resolution

Tracks resolution of a specific discrepancy instance.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `discrepancy_id` | UUID | Catalog entry (FK → discrepancies) |
| `verification_finding_id` | UUID | Related finding (FK → verification_findings) |
| `resolution_type` | String(32) | `accepted \| corrected \| supplier_credit \| supplier_debit \| price_adjustment \| quantity_adjustment \| waived \| escalated \| write_off` |
| `resolution_amount` | Numeric(19,4) | Financial impact |
| `resolution_currency` | String(3) | Currency |
| `supplier_entity_id` | UUID | Supplier involved (FK → entities) |
| `resolved_by_user_id` | UUID | Resolver (FK → users) |
| `approved_by_user_id` | UUID | Approver (FK → users) |
| `approved_at` | DateTime | Approval timestamp |
| `resolution_note` | Text | Resolution details |
| `supplier_response` | Text | Supplier communication |
| `resolved_at` | DateTime | Resolution timestamp |
| `created_at` | DateTime | Creation timestamp |

---

## Audit & Lifecycle

### Procurement Audit Event

Immutable audit trail for all procurement operations.

| Field | Type | Description |
|-------|------|-------------|
| `id` | UUID | Primary key |
| `event_type` | String(64) | `po_created \| po_approved \| po_revised \| invoice_uploaded \| invoice_matched \| invoice_verified \| discrepancy_created \| discrepancy_resolved \| receipt_posted \| three_way_matched` |
| `actor_user_id` | UUID | User who performed action (FK → users) |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `entity_type` | String(64) | Table/entity affected |
| `entity_id` | UUID | Record ID affected |
| `correlation_id` | String(64) | Cross-system correlation |
| `reason_code` | String(64) | Business reason |
| `previous_values` | JSONB | Before state |
| `new_values` | JSONB | After state |
| `outcome` | String(16) | `success \| denied \| failure` |
| `occurred_at` | DateTime | Event timestamp |

---

## EntityLink Integration

The following EntityLink entities are referenced (not owned by PurchaseVerify):

| Entity | Purpose |
|--------|---------|
| `entities` | Master supplier/customer records |
| `entity_roles` | Supplier/customer role assignments |
| `entity_aliases` | Trading names for matching |
| `entity_identifiers` | Tax IDs, registration numbers |
| `entity_addresses` | Billing/shipping addresses |
| `entity_contacts` | Contact information |

---

## State Machines

### Purchase Order Status Flow

```
draft → pending_approval → approved → sent → acknowledged
                                    ↓
                              partially_received → received
                                    ↓
                               invoiced → closed
                                    ↓
                                cancelled (from any state)
```

### Invoice Status Flow

```
pending_extraction → extracted → matched → verified
                    → matched_with_discrepancies → disputed → resolved → verified
                    → cancelled (from any state)
```

### Verification Finding Status Flow

```
open → acknowledged → resolved
    → waived
    → escalated
```

---

## Key Relationships

```
Organization (1) ──────< (Many) PurchaseRequisition
Organization (1) ──────< (Many) PurchaseOrder
Organization (1) ──────< (Many) SupplierQuotation
Organization (1) ──────< (Many) PurchaseInvoice
Organization (1) ──────< (Many) GoodsReceipt
Organization (1) ──────< (Many) VerificationFinding
Organization (1) ──────< (Many) DiscrepancyResolution
Organization (1) ──────< (Many) ProcurementAuditEvent

PurchaseRequisition (1) ──────< (Many) PurchaseRequisitionItem
PurchaseRequisition (1) ──────< (0..1) PurchaseOrder (converted_to_po_id)

PurchaseOrder (1) ──────< (Many) PurchaseOrderItem
PurchaseOrder (1) ──────< (Many) PurchaseOrderRevision
PurchaseOrder (1) ──────< (Many) GoodsReceipt
PurchaseOrder (1) ──────< (Many) InvoicePOMatch
PurchaseOrder (1) ──────< (Many) POInvoiceMatch
PurchaseOrder (1) ──────< (Many) ThreeWayMatch

PurchaseInvoice (1) ──────< (Many) PurchaseInvoiceItem
PurchaseInvoice (1) ──────< (Many) InvoicePOMatch
PurchaseInvoice (1) ──────< (Many) POInvoiceMatch
PurchaseInvoice (1) ──────< (Many) ThreeWayMatch

GoodsReceipt (1) ──────< (Many) GoodsReceiptItem
GoodsReceipt (1) ──────< (Many) ThreeWayMatch

POInvoiceMatch (1) ──────< (Many) VerificationFinding
ThreeWayMatch (1) ──────< (Many) VerificationFinding

VerificationFinding (1) ──────< (0..1) VerificationDecision
VerificationFinding (1) ──────< (0..1) DiscrepancyResolution

Discrepancy (1) ──────< (Many) DiscrepancyResolution
```

---

## Implementation Notes

1. **Tenant Isolation**: All tables include `organization_id` with RLS policies
2. **Soft Delete**: All tables use `is_deleted` + `deleted_at` pattern
3. **Audit Trail**: `procurement_audit_events` captures all state changes
4. **Decimal Precision**: Financial fields use `Numeric(19,4)` for currency, `Numeric(18,6)` for quantities
5. **EntityLink Integration**: Supplier/customer references use `entity_id` FK to EntityLink's `entities` table
6. **DocumentHub Integration**: `purchase_invoices.document_id` links to DocumentHub's `documents` table
7. **TruthOCR Integration**: Invoice extraction metadata stored directly on `purchase_invoices`