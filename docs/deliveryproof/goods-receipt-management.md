# Goods Receipt Note (GRN) Management

## Overview

Goods Receipt Note (GRN) management records the buyer's physical receipt of goods. This is the BUYER'S RECORD of what was actually received — distinct from the supplier's shipment and the carrier's delivery claim.

**Key Principle**: A GRN records what was PHYSICALLY RECEIVED at the buyer's location — not what was shipped, not what the carrier claims was delivered.

---

## GRN Entity (Extended from PurchaseVerify)

### Core Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Primary key |
| `organization_id` | UUID | Yes | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | Yes | Reference PO (FK → purchase_orders) |
| `gr_number` | String(64) | Yes | GRN number |
| `gr_number_normalized` | String(64) | Yes | Normalized for matching |
| `gr_date` | DateTime | Yes | Receipt date/time |
| `received_by_user_id` | UUID | Yes | Receiver (FK → users) |
| `received_at_location` | String(255) | No | Receiving location name |
| `destination_address_id` | UUID | No | Receiving address (FK → entity_addresses) |
| `delivery_note_number` | String(64) | No | Supplier's delivery note number |
| `carrier` | String(128) | No | Carrier name |
| `tracking_number` | String(128) | No | Carrier tracking number |
| `status` | String(32) | Yes | draft \| partial \| complete \| disputed \| cancelled |
| `total_quantity_received` | Numeric(18,6) | Yes | Sum of line quantities |
| `notes` | Text | No | Internal notes |

### Extended Attributes (DeliveryProof)

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `shipment_id` | UUID | No | Link to shipment if known (FK → shipments) |
| `delivery_event_id` | UUID | No | Link to carrier delivery event (FK → delivery_events) |
| `receiving_location_id` | UUID | No | Receiving location (FK → entity_addresses) |
| `receipt_method` | String(32) | No | dock_receipt \| hand_carry \| drop_off \| courier |
| `temperature_celsius` | Numeric(5,2) | No | For cold chain |
| `seal_intact` | Boolean | No | Security seal status |
| `seal_number` | String(64) | No | Seal number if applicable |

---

## GRN Line Items (Extended from PurchaseVerify)

### Core Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Primary key |
| `goods_receipt_id` | UUID | Yes | Parent GRN (FK → goods_receipts) |
| `po_item_id` | UUID | Yes | PO line item (FK → purchase_order_items) |
| `quantity_ordered` | Numeric(18,6) | Yes | From PO |
| `quantity_received` | Numeric(18,6) | Yes | Actually received |
| `quantity_accepted` | Numeric(18,6) | Yes | Accepted after inspection |
| `quantity_rejected` | Numeric(18,6) | Yes | Rejected |
| `rejection_reason` | String(128) | No | Reason for rejection |
| `condition_notes` | Text | No | Condition observations |
| `batch_number` | String(64) | No | Batch/lot |
| `serial_numbers` | JSONB | No | Array of serial numbers |

### Extended Attributes (DeliveryProof)

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `shipment_item_id` | UUID | No | Link to shipment item (FK → shipment_items) |
| `quantity_inspected` | Numeric(18,6) | No | Inspected quantity |
| `quantity_quarantined` | Numeric(18,6) | No | Quarantined |
| `damage_notes` | Text | No | Damage details |
| `packaging_condition` | String(32) | No | good \| damaged \| opened \| missing |
| `temperature_at_receipt` | Numeric(5,2) | No | Temperature at receipt |

---

## GRN Status Flow

### States

| State | Description | Valid Next States |
|-------|-------------|-------------------|
| `draft` | GRN created, not yet recorded | `partial`, `complete`, `cancelled` |
| `partial` | Some items received | `partial`, `complete`, `cancelled` |
| `complete` | All expected items received | `disputed`, `cancelled` |
| `disputed` | Discrepancy found | `partial`, `complete`, `cancelled` |
| `cancelled` | GRN cancelled | (terminal) |

### Transitions

```python
GRN_TRANSITIONS = {
    "draft": ["partial", "complete", "cancelled"],
    "partial": ["partial", "complete", "cancelled"],
    "complete": ["disputed", "cancelled"],
    "disputed": ["partial", "complete", "cancelled"],
    "cancelled": [],
}
```

---

## Business Rules

### GRN Creation

1. **PO Reference Required**: Every GRN must link to a valid `purchase_order_id`
2. **Receiver Authorization**: `received_by_user_id` must have `delivery.receipt.record` capability
3. **Status Default**: New GRNs start in `draft` state
4. **Unique Number**: `gr_number` unique per organization (normalized)
5. **Date Validation**: `gr_date` cannot be in future

### Recording Receipt (draft → partial/complete)

**Requirements:**
- At least one line item with `quantity_received > 0`
- `received_by_user_id` set
- `gr_date` set
- If `complete`: All PO line items must have receipt records (or be cancelled)

### Partial Receipts

Multiple GRNs per PO supported:

```
PO-100 (qty: 100)
├── GRN-001 (qty: 40) - partial
├── GRN-002 (qty: 35) - partial
└── GRN-003 (qty: 25) - complete
```

### Quantity Validation

| Rule | Enforcement |
|------|-------------|
| Received ≤ Ordered + Tolerance | Warning if exceeded |
| Received ≤ Shipped + Tolerance | Warning if exceeded (excess delivery) |
| Accepted ≤ Received | Hard constraint |
| Rejected ≤ Received | Hard constraint |
| Serial numbers unique | Per item, per GRN |

### Excess Delivery

If `quantity_received > quantity_ordered`:
- Allowed if `allow_excess_delivery` config = true
- Creates `DeliveryDiscrepancy` (code: RECV-002, category: receipt)
- Requires approval if `excess_tolerance_pct` exceeded

### Missing/Damaged Items

If `quantity_received < quantity_shipped`:
- Creates `DeliveryDiscrepancy` (code: RECV-001, category: receipt)
- Records `rejection_reason` and `damage_notes`
- Photos/documents attached as evidence

---

## Linking to Shipment & Delivery Events

### Automatic Linking

1. **Shipment Match**: `shipment_id` set if:
   - GRN references same PO
   - `tracking_number` matches
   - Items match shipment items

2. **Delivery Event Match**: `delivery_event_id` set if:
   - Carrier reported delivery for same PO/shipment
   - Date/location matches GRN
   - `matched_goods_receipt_id` on delivery event updated

### Manual Linking

Users can manually link:
- GRN → Shipment (select from PO's shipments)
- GRN → Delivery Event (select from carrier events)
- GRN Item → Shipment Item (for traceability)

---

## Multi-GRN Support

### Cumulative Tracking

`FulfilmentReconciliation` automatically aggregates:

```python
# Per PO line item
quantity_received = SUM(goods_receipt_items.quantity_received)  # All GRNs
quantity_accepted = SUM(acceptance_records.quantity_accepted)   # All acceptances
quantity_rejected = SUM(acceptance_records.quantity_rejected)   # All rejections
```

### GRN History

Each GRN is immutable once posted. Corrections create new GRN or use `acceptance_records` for adjustments.

---

## API Contracts

### Create GRN

```http
POST /api/v1/delivery/grns
Content-Type: application/json

{
  "purchase_order_id": "uuid",
  "shipment_id": "uuid",
  "delivery_event_id": "uuid",
  "gr_number": "GRN-2026-001",
  "gr_date": "2026-01-18T14:30:00Z",
  "received_by_user_id": "uuid",
  "received_at_location": "Main Warehouse - Dock 3",
  "destination_address_id": "uuid",
  "delivery_note_number": "DN-12345",
  "carrier": "UPS",
  "tracking_number": "1Z999AA10123456784",
  "receipt_method": "dock_receipt",
  "notes": "Received in good condition",
  "items": [
    {
      "po_item_id": "uuid",
      "quantity_received": "48",
      "quantity_accepted": "48",
      "batch_number": "BATCH-2026-001",
      "serial_numbers": ["SN001", "SN002", "..."],
      "condition_notes": "Good condition, seals intact"
    }
  ]
}
```

### Get GRN

```http
GET /api/v1/delivery/grns/{id}
```

**Response:**
```json
{
  "data": {
    "id": "uuid",
    "purchase_order_id": "uuid",
    "shipment_id": "uuid",
    "gr_number": "GRN-2026-001",
    "gr_date": "2026-01-18T14:30:00Z",
    "status": "partial",
    "total_quantity_received": "48.000000",
    "received_by_user_id": "uuid",
    "items": [
      {
        "id": "uuid",
        "po_item_id": "uuid",
        "quantity_ordered": "50.000000",
        "quantity_received": "48.000000",
        "quantity_accepted": "48.000000",
        "batch_number": "BATCH-2026-001",
        "inspections": [...],
        "acceptances": [...]
      }
    ],
    "linked_shipment": {...},
    "linked_delivery_event": {...},
    "created_at": "2026-01-18T14:30:00Z"
  }
}
```

### Update GRN Status

```http
PATCH /api/v1/delivery/grns/{id}
Content-Type: application/json

{
  "status": "complete",
  "notes": "All items received"
}
```

### List GRNs

```http
GET /api/v1/delivery/grns?purchase_order_id=uuid&status=partial,complete&page=1&page_size=20
```

---

## UI Workspace: Goods Receipt

### GRN List View
- Filter: PO, supplier, status, date range, receiver
- Columns: GRN #, PO #, Supplier, Status, Receipt Date, Receiver, Total Qty, Linked Shipment
- Actions: View, Edit, Add Items, Record Inspection, Record Acceptance, Cancel

### GRN Detail View
- Header: GRN #, Status, PO Link, Shipment Link, Delivery Event Link, Receipt Date, Receiver, Location
- Tabs:
  - **Items**: Line items with ordered/received/accepted/rejected
  - **Inspections**: Inspection records per item
  - **Acceptances**: Acceptance decisions per item
  - **Evidence**: Linked documents, photos, delivery events
  - **Audit**: Status history, audit events

### Create GRN Wizard
1. Select PO (shows POs with outstanding quantities)
2. Auto-suggest shipment (if PO has shipments in_transit/delivered)
3. Enter receipt details (date, location, receiver, carrier)
4. Add items (auto-populated from PO outstanding, editable quantities)
5. Record condition, batches, serials
6. Review and create

---

## Integration Points

### With Shipment Management
- GRN links to `Shipment` via `shipment_id`
- GRN items link to `ShipmentItem` via `shipment_item_id`
- Quantities feed `FulfilmentReconciliation`

### With Carrier Delivery Events
- GRN links to `DeliveryEvent` via `delivery_event_id`
- Carrier `delivered` event can auto-suggest GRN creation
- Discrepancy between carrier claim and GRN creates `DeliveryDiscrepancy`

### With Inspection & Acceptance
- GRN items have `InspectionRecord` children
- GRN items have `AcceptanceRecord` children
- Status flows: receipt → inspection → acceptance

### With DocumentHub/TruthOCR
- Delivery challans, packing lists processed as `DeliveryEvidence`
- Mapped to GRN via `EvidenceMapping`
- Provenance tracked via `EvidenceProvenance`

### With PurchaseVerify
- Reuses `GoodsReceipt` and `GoodsReceiptItem` models
- Extends with DeliveryProof-specific fields
- Feeds three-way matching (`ThreeWayMatch`)

---

## Error Handling

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `GRN_PO_MISMATCH` | 400 | PO doesn't match expected supplier |
| `GRN_INVALID_STATUS_TRANSITION` | 409 | Invalid status change |
| `GRN_DUPLICATE_NUMBER` | 409 | GRN number already exists for org |
| `GRN_QUANTITY_EXCEEDS_SHIPPED` | 400 | Received > shipped (excess not allowed) |
| `GRN_NO_ITEMS` | 400 | Cannot complete without items |
| `GRN_RECEIVER_UNAUTHORIZED` | 403 | User lacks receipt capability |
| `GRN_FUTURE_DATE` | 400 | GRN date cannot be in future |

---

## Testing Scenarios

1. **Full receipt flow**: Create draft → Add items → Complete
2. **Partial receipts**: Multiple GRNs for one PO
3. **Excess delivery**: Receive 110 for PO of 100
4. **Short delivery**: Receive 90 for shipment of 100
5. **Damaged goods**: Record rejection with photos
6. **Missing items**: Record discrepancy, link to shipment
7. **Batch/serial tracking**: Record batch numbers and serials
8. **Temperature monitoring**: Cold chain receipt
9. **GRN cancellation**: Cancel at each status
10. **Multi-location**: Receive at different warehouses