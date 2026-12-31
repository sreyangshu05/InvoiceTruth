# Shipment Management

## Overview

Shipment management tracks the supplier's dispatch of goods against purchase orders. It is distinct from carrier delivery events and buyer receipt records.

**Key Principle**: A shipment record represents the SUPPLIER'S ACTION of dispatching goods — not proof of delivery or receipt.

---

## Shipment Entity

### Core Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Primary key |
| `organization_id` | UUID | Yes | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | Yes | Reference PO (FK → purchase_orders) |
| `supplier_entity_id` | UUID | Yes | Supplier (FK → entities) |
| `carrier_entity_id` | UUID | No | Carrier if known (FK → entities) |
| `shipment_number` | String(64) | Yes | Supplier's dispatch reference |
| `shipment_number_normalized` | String(64) | Yes | Normalized for matching |
| `dispatch_date` | DateTime | Yes | When goods dispatched |
| `expected_delivery_date` | DateTime | No | Expected delivery per carrier |
| `origin_address_id` | UUID | No | Dispatch origin (FK → entity_addresses) |
| `destination_address_id` | UUID | No | Delivery destination (FK → entity_addresses) |
| `tracking_number` | String(128) | No | Carrier tracking number |
| `tracking_url` | String(512) | No | Carrier tracking URL |
| `shipment_method` | String(64) | No | air \| ground \| sea \| courier |
| `incoterms` | String(32) | No | FOB \| CIF \| DAP \| DDP |
| `status` | String(32) | Yes | planned \| dispatched \| in_transit \| delivery_attempted \| delivered_carrier \| exception \| cancelled |
| `total_shipped_quantity` | Numeric(18,6) | Yes | Sum of line quantities |
| `notes` | Text | No | Internal notes |
| `supplier_notes` | Text | No | Supplier notes |
| `created_by_user_id` | UUID | Yes | Creator (FK → users) |

### Normalization

```python
def normalize_shipment_number(raw: str) -> str:
    """Normalize shipment number for matching."""
    return re.sub(r'[^A-Z0-9]', '', raw.upper())
```

### Unique Constraints

- `(organization_id, shipment_number_normalized)` where `is_deleted = FALSE`

---

## Shipment Items

### Core Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Primary key |
| `shipment_id` | UUID | Yes | Parent shipment (FK → shipments) |
| `po_item_id` | UUID | Yes | Reference PO item (FK → purchase_order_items) |
| `line_number` | Integer | Yes | Line number in shipment |
| `product_code` | String(64) | No | Product/SKU |
| `product_description` | String(512) | Yes | Description |
| `quantity_shipped` | Numeric(18,6) | Yes | Shipped quantity |
| `unit_of_measure` | String(32) | No | UOM |
| `batch_number` | String(64) | No | Batch/lot |
| `serial_numbers` | JSONB | No | Array of serial numbers |
| `packaging_type` | String(64) | No | pallet \| carton \| drum |
| `packages_count` | Integer | No | Number of packages |
| `weight_kg` | Numeric(12,3) | No | Weight |
| `dimensions_cm` | JSONB | No | {length, width, height} |

### Validation

- `quantity_shipped > 0`
- `line_number` unique per shipment
- `po_item_id` must belong to the shipment's `purchase_order_id`

---

## Shipment Events (Carrier Tracking)

### Event Types

| Type | Description | Typical Source |
|------|-------------|----------------|
| `picked_up` | Carrier collected from supplier | carrier_api, edi |
| `departed_facility` | Left origin facility | carrier_api |
| `arrived_facility` | Arrived at transit facility | carrier_api |
| `out_for_delivery` | On vehicle for final delivery | carrier_api |
| `delivery_attempted` | Attempted, no recipient | carrier_api |
| `delivered` | Carrier reports delivery | carrier_api, carrier_portal |
| `exception` | Damage, loss, delay, customs | carrier_api |
| `returned` | Returned to sender | carrier_api |
| `delayed` | Delayed beyond expected | carrier_api |

### Core Attributes

| Attribute | Type | Required | Description |
|-----------|------|----------|-------------|
| `id` | UUID | Yes | Primary key |
| `shipment_id` | UUID | Yes | Parent shipment (FK → shipments) |
| `event_type` | String(64) | Yes | Event type from list above |
| `event_timestamp` | DateTime | Yes | When occurred (carrier time) |
| `event_timestamp_timezone` | String(64) | No | IANA timezone |
| `location` | String(255) | No | Facility name |
| `location_address` | Text | No | Full address |
| `description` | Text | No | Carrier description |
| `source_system` | String(64) | Yes | carrier_api \| manual_entry \| edi \| email_parse |
| `source_reference` | String(128) | No | Carrier's external ID |
| `raw_payload` | JSONB | No | Original carrier payload |
| `confidence` | String(16) | Yes | high \| medium \| low |

### Source Reliability

```python
EVENT_SOURCE_RELIABILITY = {
    "carrier_api": "high",
    "carrier_portal": "high",
    "edi": "high",
    "email_parse": "medium",
    "manual_entry": "low",
}
```

---

## Business Rules

### Shipment Creation

1. **PO Reference Required**: Every shipment must link to a valid `purchase_order_id`
2. **Supplier Match**: `supplier_entity_id` must match PO's `supplier_entity_id`
3. **Status Default**: New shipments start in `planned` state
3. **Quantity Consistency**: `total_shipped_quantity` = sum of `shipment_items.quantity_shipped`

### Dispatch (planned → dispatched)

**Requirements:**
- `carrier_entity_id` provided
- `dispatch_date` set
- At least one `shipment_item` exists
- `origin_address_id` recommended

**Actions:**
- Create `DeliveryStatusHistory` record
- Create `DeliveryAuditEvent` (shipment_dispatched)
- Trigger carrier API integration if configured

### In Transit (dispatched → in_transit)

**Requirements:**
- `tracking_number` provided OR carrier API confirmation
- First `shipment_event` of type `picked_up` or `departed_facility` recorded

### Delivery Attempted / Delivered

Carrier-reported events create `DeliveryEvent` records, NOT automatic shipment status changes.

**Shipment status only changes to `delivered_carrier` when:**
- Carrier API reports `delivered` event
- OR manual confirmation by procurement team

### Exception Handling

| Exception Type | Shipment Status | Action |
|----------------|-----------------|--------|
| Delayed | `in_transit` (unchanged) | Update `expected_delivery_date` |
| Damage | `exception` | Create discrepancy, notify buyer |
| Loss | `exception` | Create discrepancy, initiate claim |
| Customs hold | `exception` | Monitor, update expected date |
| Refused | `exception` | Notify supplier, await instructions |

### Cancellation

**Allowed from:** `planned`, `dispatched`, `in_transit`, `exception`

**Requirements:**
- `supplier_notes` explaining reason
- If `dispatched`+, notify carrier
- Reverse `total_shipped_quantity` from fulfilment reconciliation

---

## Multi-Shipment Support

### Partial Deliveries

One PO can have multiple shipments:

```
PO-100 (qty: 100)
├── Shipment A (qty: 40) - dispatched
├── Shipment B (qty: 35) - in_transit
└── Shipment C (qty: 25) - planned
```

### Fulfilment Reconciliation

`FulfilmentReconciliation` tracks cumulative quantities per PO line:

| Metric | Calculation |
|--------|-------------|
| `quantity_ordered` | From PO line |
| `quantity_shipped` | SUM(shipment_items.quantity_shipped) |
| `quantity_received` | SUM(goods_receipt_items.quantity_received) |
| `quantity_accepted` | SUM(acceptance_records.quantity_accepted) |

### Shipment-to-PO Matching

Automatic matching uses:
1. **Exact**: `shipment_number_normalized` = PO reference on shipment
2. **Supplier + Date + Items**: Supplier match + dispatch date near PO date + item overlap
3. **Manual**: User confirms match

---

## API Contracts

### Create Shipment

```http
POST /api/v1/delivery/shipments
Content-Type: application/json

{
  "purchase_order_id": "uuid",
  "supplier_entity_id": "uuid",
  "carrier_entity_id": "uuid",
  "shipment_number": "SHP-2026-001",
  "dispatch_date": "2026-01-15T10:00:00Z",
  "expected_delivery_date": "2026-01-18T17:00:00Z",
  "origin_address_id": "uuid",
  "destination_address_id": "uuid",
  "tracking_number": "1Z999AA10123456784",
  "tracking_url": "https://www.ups.com/track?loc=en_US&tracknum=1Z999AA10123456784",
  "shipment_method": "ground",
  "incoterms": "FOB",
  "notes": "Urgent delivery",
  "items": [
    {
      "po_item_id": "uuid",
      "line_number": 1,
      "product_code": "WIDGET-001",
      "product_description": "Widget Type A",
      "quantity_shipped": "50",
      "unit_of_measure": "EA",
      "batch_number": "BATCH-2026-001",
      "packaging_type": "carton",
      "packages_count": 5
    }
  ]
}
```

### Get Shipment

```http
GET /api/v1/delivery/shipments/{id}
```

**Response:**
```json
{
  "data": {
    "id": "uuid",
    "purchase_order_id": "uuid",
    "supplier_entity_id": "uuid",
    "carrier_entity_id": "uuid",
    "shipment_number": "SHP-2026-001",
    "shipment_number_normalized": "SHP2026001",
    "dispatch_date": "2026-01-15T10:00:00Z",
    "expected_delivery_date": "2026-01-18T17:00:00Z",
    "status": "in_transit",
    "total_shipped_quantity": "50.000000",
    "tracking_number": "1Z999AA10123456784",
    "items": [...],
    "events": [...],
    "created_at": "2026-01-14T09:00:00Z",
    "updated_at": "2026-01-15T10:00:00Z"
  }
}
```

### Record Carrier Event

```http
POST /api/v1/delivery/shipments/{id}/events
Content-Type: application/json

{
  "event_type": "delivered",
  "event_timestamp": "2026-01-18T14:30:00-05:00",
  "event_timestamp_timezone": "America/New_York",
  "location": "Buyer Warehouse",
  "location_address": "123 Industrial Blvd, City, State",
  "description": "Delivered to receiving dock",
  "source_system": "carrier_api",
  "source_reference": "EVT-123456789",
  "raw_payload": {"signed_by": "J. Smith", "gps": {"lat": 40.7128, "lon": -74.0060}},
  "confidence": "high"
}
```

### Update Shipment Status

```http
PATCH /api/v1/delivery/shipments/{id}
Content-Type: application/json

{
  "status": "dispatched",
  "carrier_entity_id": "uuid",
  "tracking_number": "1Z999AA10123456784",
  "dispatch_date": "2026-01-15T10:00:00Z"
}
```

### List Shipments

```http
GET /api/v1/delivery/shipments?purchase_order_id=uuid&status=in_transit,dispatched&page=1&page_size=20
```

---

## Integration Points

### DocumentHub
- Shipment documents (dispatch notes, packing lists) stored as `Document` records
- `Document` linked via `delivery_evidence` when OCR processed

### TruthOCR
- Dispatch documents processed for structured extraction
- Extracted data populates `DeliveryEvidence` and maps to `Shipment`

### EntityLink
- `supplier_entity_id` and `carrier_entity_id` resolve to `Entity` records
- Supplier/carrier identity verification before shipment creation

### PurchaseVerify
- `purchase_order_id` links to `PurchaseOrder`
- `po_item_id` links to `PurchaseOrderItem`
- Shipment quantities feed `FulfilmentReconciliation`

---

## UI Workspace: Shipment Management

### Shipment List View
- Filter: PO, supplier, carrier, status, date range
- Columns: Shipment #, PO #, Supplier, Carrier, Status, Dispatch Date, Expected Delivery, Tracking
- Actions: View, Edit, Record Event, Cancel

### Shipment Detail View
- Header: Shipment #, Status, PO Link, Supplier, Carrier, Dates
- Tabs:
  - **Items**: Line items with quantities, batches, serials
  - **Tracking**: Carrier events timeline with map
  - **Documents**: Related documents (dispatch notes, packing lists)
  - **Receipts**: Linked GRNs and receipt status
  - **Audit**: Status history and audit events

### Create Shipment Wizard
1. Select PO (shows open POs for supplier)
2. Enter shipment details (number, dates, carrier, addresses)
3. Add items (auto-populated from PO, editable quantities)
4. Review and create

---

## Error Handling

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `SHIPMENT_PO_MISMATCH` | 400 | Supplier doesn't match PO supplier |
| `SHIPMENT_INVALID_STATUS_TRANSITION` | 409 | Invalid status change |
| `SHIPMENT_DUPLICATE_NUMBER` | 409 | Shipment number already exists for org |
| `SHIPMENT_QUANTITY_EXCEEDS_PO` | 400 | Shipped qty > ordered qty (unless excess allowed) |
| `SHIPMENT_NO_ITEMS` | 400 | Cannot dispatch without items |
| `SHIPMENT_CARRIER_REQUIRED` | 400 | Carrier required for dispatch |

---

## Testing Scenarios

1. **Full shipment flow**: Create → Dispatch → Track → Delivered
2. **Partial shipment**: PO qty 100, ship 40, then 35, then 25
3. **Shipment cancellation**: Cancel at each status, verify reversal
4. **Carrier exception**: Delay, damage, loss handling
5. **Multi-carrier**: Different carriers per shipment
6. **Tracking integration**: carrier_api, edi, manual entry
7. **Excess delivery**: Ship 110 for PO of 100
8. **Missing carrier**: Dispatch without carrier (manual tracking)