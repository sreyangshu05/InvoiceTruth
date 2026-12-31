# Partial Delivery & Fulfilment Reconciliation

## Overview

Partial delivery reconciliation provides deterministic, cumulative tracking of ordered, shipped, received, inspected, and accepted quantities across multiple shipments, GRNs, and acceptances.

**Key Principle**: Every quantity is tracked at the PO line item level with full audit trail. No duplicate counting. No silent adjustments.

---

## Fulfilment Reconciliation Entity

### Core Attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | PO (FK → purchase_orders) |
| `po_item_id` | UUID | PO line item (FK → purchase_order_items) |
| `quantity_ordered` | Numeric(18,6) | Ordered quantity (from PO) |
| `quantity_shipped` | Numeric(18,6) | Sum across all shipments |
| `quantity_received` | Numeric(18,6) | Sum across all GRNs |
| `quantity_inspected` | Numeric(18,6) | Sum across all inspections |
| `quantity_accepted` | Numeric(18,6) | Sum across all acceptances |
| `quantity_rejected` | Numeric(18,6) | Sum across all rejections |
| `quantity_outstanding` | Numeric(18,6) | Ordered - Accepted |
| `quantity_excess` | Numeric(18,6) | Received - Ordered (if positive) |
| `shipped_pct` | Numeric(5,2) | Shipped / Ordered * 100 |
| `received_pct` | Numeric(5,2) | Received / Ordered * 100 |
| `accepted_pct` | Numeric(5,2) | Accepted / Ordered * 100 |
| `fulfilment_status` | String(32) | Derived status |
| `last_calculated_at` | DateTime | Last recalculation |
| `calculation_version` | Integer | Version for audit |

### Unique Constraint

- `(purchase_order_id, po_item_id)` — One reconciliation per PO line item

---

## Fulfilment Status Derivation

The `fulfilment_status` is **derived**, not a state machine:

```python
def derive_fulfilment_status(row) -> str:
    ordered = row.quantity_ordered
    shipped = row.quantity_shipped
    received = row.quantity_received
    accepted = row.quantity_accepted
    
    if accepted >= ordered:
        return "fully_accepted"
    elif received >= ordered:
        return "received"
    elif received > 0:
        return "partially_received"
    elif shipped >= ordered:
        return "shipped"
    elif shipped > 0:
        return "partially_shipped"
    elif accepted > 0:
        return "partially_accepted"
    elif received > ordered:
        return "over_delivered"
    else:
        return "pending"
```

### Status Meanings

| Status | Meaning | Action |
|--------|---------|--------|
| `pending` | Nothing shipped/received | Follow up with supplier |
| `partially_shipped` | Some quantities shipped | Monitor shipment |
| `shipped` | Full PO qty shipped | Await receipt |
| `partially_received` | Some received | Continue receiving |
| `received` | Full PO qty received | Inspect/accept |
| `partially_accepted` | Some accepted | Complete acceptance |
| `fully_accepted` | Full PO qty accepted | Close line |
| `over_delivered` | Received > Ordered | Review excess |
| `disputed` | Active discrepancy | Resolve discrepancy |

---

## Cumulative Calculations

### Shipped Quantity

```python
quantity_shipped = SUM(
    SELECT quantity_shipped 
    FROM shipment_items 
    WHERE po_item_id = :po_item_id 
    AND shipment_id IN (
        SELECT id FROM shipments 
        WHERE purchase_order_id = :po_id
        AND status NOT IN ('cancelled', 'exception')
    )
)
```

### Received Quantity

```python
quantity_received = SUM(
    SELECT quantity_received 
    FROM goods_receipt_items 
    WHERE po_item_id = :po_item_id 
    AND goods_receipt_id IN (
        SELECT id FROM goods_receipts 
        WHERE purchase_order_id = :po_id
        AND status NOT IN ('cancelled')
    )
)
```

### Inspected Quantity

```python
quantity_inspected = SUM(
    SELECT quantity_inspected 
    FROM inspection_records 
    WHERE goods_receipt_item_id IN (
        SELECT id FROM goods_receipt_items 
        WHERE po_item_id = :po_item_id
    )
    AND inspection_status = 'completed'
)
```

### Accepted Quantity

```python
quantity_accepted = SUM(
    SELECT quantity_accepted 
    FROM acceptance_records 
    WHERE goods_receipt_item_id IN (
        SELECT id FROM goods_receipt_items 
        WHERE po_item_id = :po_item_id
    )
    AND decision = 'accepted'
)
```

### Rejected Quantity

```python
quantity_rejected = SUM(
    SELECT quantity_rejected 
    FROM acceptance_records 
    WHERE goods_receipt_item_id IN (
        SELECT id FROM goods_receipt_items 
        WHERE po_item_id = :po_item_id
    )
    AND decision = 'rejected'
)
```

### Derived Quantities

```python
quantity_outstanding = quantity_ordered - quantity_accepted
quantity_excess = max(0, quantity_received - quantity_ordered)

shipped_pct = (quantity_shipped / quantity_ordered * 100) if quantity_ordered > 0 else 0
received_pct = (quantity_received / quantity_ordered * 100) if quantity_ordered > 0 else 0
accepted_pct = (quantity_accepted / quantity_ordered * 100) if quantity_ordered > 0 else 0
```

---

## Partial Delivery Scenarios

### Scenario 1: Multiple Shipments, Single GRN

```
PO Line: 100 units
├── Shipment A: 40 units (dispatched)
├── Shipment B: 35 units (in_transit)
├── Shipment C: 25 units (planned)
└── GRN-001: 75 units received (40 + 35)

Reconciliation:
- quantity_ordered: 100
- quantity_shipped: 100 (40 + 35 + 25)
- quantity_received: 75
- quantity_accepted: 75
- quantity_outstanding: 25
- fulfilment_status: partially_received
```

### Scenario 2: Multiple GRNs, Single Shipment

```
PO Line: 100 units
├── Shipment A: 100 units (delivered)
├── GRN-001: 60 units (partial)
├── GRN-002: 30 units (partial)
└── GRN-003: 10 units (complete)

Reconciliation:
- quantity_ordered: 100
- quantity_shipped: 100
- quantity_received: 100
- quantity_accepted: 100
- quantity_outstanding: 0
- fulfilment_status: fully_accepted
```

### Scenario 3: Excess Delivery

```
PO Line: 100 units
├── Shipment A: 110 units (excess)
└── GRN-001: 110 units received

Reconciliation:
- quantity_ordered: 100
- quantity_shipped: 110
- quantity_received: 110
- quantity_excess: 10
- fulfilment_status: over_delivered
```

### Scenario 4: Short Delivery with Rejection

```
PO Line: 100 units
├── Shipment A: 100 units
├── GRN-001: 95 units received (5 missing)
├── Inspection: 95 inspected
└── Acceptance: 90 accepted, 5 rejected (damaged)

Reconciliation:
- quantity_ordered: 100
- quantity_shipped: 100
- quantity_received: 95
- quantity_inspected: 95
- quantity_accepted: 90
- quantity_rejected: 5
- quantity_outstanding: 10 (5 missing + 5 rejected)
- fulfilment_status: partially_accepted
```

### Scenario 5: Backorder

```
PO Line: 100 units
├── Shipment A: 60 units
├── Shipment B: 0 units (cancelled - backorder)
└── GRN-001: 60 units

Reconciliation:
- quantity_ordered: 100
- quantity_shipped: 60
- quantity_received: 60
- quantity_outstanding: 40
- fulfilment_status: partially_received
```

---

## Duplicate Prevention

### Shipment-Level

- `shipment_items` unique constraint: `(shipment_id, line_number)`
- `shipment_items` links to `po_item_id` — one shipment item per PO line per shipment
- Same PO line can appear in multiple shipments (different shipment_ids)

### GRN-Level

- `goods_receipt_items` unique constraint: `(goods_receipt_id, po_item_id)`
- One GRN item per PO line per GRN
- Same PO line can appear in multiple GRNs (different GRN ids)

### Reconciliation-Level

- `fulfilment_reconciliation` unique constraint: `(purchase_order_id, po_item_id)`
- Single source of truth per PO line item
- Recalculated on every relevant change

---

## Recalculation Triggers

The `FulfilmentReconciliation` is recalculated when:

| Event | Trigger |
|-------|---------|
| Shipment created/updated | `ShipmentItem` insert/update/delete |
| Shipment status change | `Shipment.status` → `dispatched`/`delivered_carrier`/`cancelled` |
| GRN created/updated | `GoodsReceiptItem` insert/update/delete |
| GRN status change | `GoodsReceipt.status` → `partial`/`complete`/`cancelled` |
| Inspection completed | `InspectionRecord.inspection_status` → `completed` |
| Acceptance decided | `AcceptanceRecord` insert/update |
| Discrepancy resolved | `DeliveryVerificationDecision` with `corrected_values` |

---

## Recalculation Process

```python
def recalculate_fulfilment(po_item_id: uuid.UUID) -> FulfilmentReconciliation:
    # 1. Get or create reconciliation record
    reconciliation = get_or_create_fulfilment(po_item_id)
    
    # 2. Calculate shipped
    reconciliation.quantity_shipped = calculate_shipped(po_item_id)
    
    # 3. Calculate received
    reconciliation.quantity_received = calculate_received(po_item_id)
    
    # 4. Calculate inspected
    reconciliation.quantity_inspected = calculate_inspected(po_item_id)
    
    # 5. Calculate accepted
    reconciliation.quantity_accepted = calculate_accepted(po_item_id)
    
    # 6. Calculate rejected
    reconciliation.quantity_rejected = calculate_rejected(po_item_id)
    
    # 7. Derive quantities
    reconciliation.quantity_outstanding = max(
        Decimal("0"), 
        reconciliation.quantity_ordered - reconciliation.quantity_accepted
    )
    reconciliation.quantity_excess = max(
        Decimal("0"), 
        reconciliation.quantity_received - reconciliation.quantity_ordered
    )
    
    # 8. Calculate percentages
    reconciliation.shipped_pct = calculate_pct(reconciliation.quantity_shipped, reconciliation.quantity_ordered)
    reconciliation.received_pct = calculate_pct(reconciliation.quantity_received, reconciliation.quantity_ordered)
    reconciliation.accepted_pct = calculate_pct(reconciliation.quantity_accepted, reconciliation.quantity_ordered)
    
    # 9. Derive status
    reconciliation.fulfilment_status = derive_fulfilment_status(reconciliation)
    
    # 10. Update metadata
    reconciliation.last_calculated_at = datetime.now(timezone.utc)
    reconciliation.calculation_version += 1
    
    return reconciliation
```

---

## Tolerance Handling

### Configuration

```python
TOLERANCES = {
    "quantity_tolerance_pct": Decimal("0.02"),      # 2% standard
    "excess_tolerance_pct": Decimal("0.05"),        # 5% excess allowed
    "shortage_tolerance_pct": Decimal("0.02"),      # 2% shortage flagged
    "price_tolerance_pct": Decimal("0.01"),         # 1% price
    "tax_tolerance_pct": Decimal("0.005"),          # 0.5% tax
}
```

### Tolerance Application

```python
def check_quantity_tolerance(ordered: Decimal, received: Decimal) -> ToleranceResult:
    if ordered == 0:
        return ToleranceResult(within_tolerance=True, variance_pct=0)
    
    variance = received - ordered
    variance_pct = abs(variance) / ordered
    
    if variance > 0:  # Excess
        within = variance_pct <= EXCESS_TOLERANCE
        severity = "info" if within else "warning"
    else:  # Shortage
        within = variance_pct <= QUANTITY_TOLERANCE
        severity = "info" if within else "warning"
    
    return ToleranceResult(
        within_tolerance=within,
        variance=variance,
        variance_pct=variance_pct,
        severity=severity
    )
```

---

## Discrepancy Detection

### Automatic Discrepancies

| Code | Trigger | Category | Severity |
|------|---------|----------|----------|
| RECV-001 | Received < Shipped * (1 - tolerance) | receipt | warning |
| RECV-002 | Received > Ordered * (1 + excess_tolerance) | receipt | warning |
| RECV-003 | Received > Ordered, no excess approval | receipt | error |
| RECV-004 | Duplicate GRN for same items | receipt | error |
| SHIP-001 | Shipped > Ordered * (1 + tolerance) | shipment | warning |
| SHIP-002 | Shipment cancelled after dispatch | shipment | warning |
| INSP-001 | Inspected < Received * (1 - tolerance) | inspection | warning |
| ACCEPT-001 | Accepted > Received | acceptance | error |
| ACCEPT-002 | Accepted + Rejected > Received | acceptance | error |

---

## Reporting

### Fulfilment Dashboard

| Metric | Description |
|--------|-------------|
| Lines Fully Accepted | `fulfilment_status = fully_accepted` |
| Lines Partially Fulfilled | `fulfilment_status IN (partially_shipped, shipped, partially_received, partially_accepted)` |
| Lines Overdue | `expected_delivery_date < today AND fulfilment_status != fully_accepted` |
| Lines Over Delivered | `fulfilment_status = over_delivered` |
| Lines Disputed | `fulfilment_status = disputed` |

### Aging Reports

```sql
-- Outstanding by age
SELECT 
    po.document_number,
    poi.line_number,
    poi.description,
    fr.quantity_ordered,
    fr.quantity_accepted,
    fr.quantity_outstanding,
    po.requested_delivery_date,
    CURRENT_DATE - po.requested_delivery_date AS days_overdue
FROM fulfilment_reconciliation fr
JOIN purchase_order_items poi ON fr.po_item_id = poi.id
JOIN purchase_orders po ON fr.purchase_order_id = po.id
WHERE fr.fulfilment_status NOT IN ('fully_accepted', 'cancelled')
AND fr.quantity_outstanding > 0
ORDER BY po.requested_delivery_date;
```

### Supplier Performance

```sql
SELECT 
    s.name AS supplier,
    COUNT(DISTINCT po.id) AS total_pos,
    COUNT(DISTINCT poi.id) AS total_lines,
    SUM(fr.quantity_ordered) AS total_ordered,
    SUM(fr.quantity_accepted) AS total_accepted,
    AVG(fr.accepted_pct) AS avg_fulfilment_pct,
    COUNT(CASE WHEN fr.fulfilment_status = 'over_delivered' THEN 1 END) AS excess_deliveries,
    COUNT(CASE WHEN fr.fulfilment_status = 'disputed' THEN 1 END) AS disputed_lines
FROM fulfilment_reconciliation fr
JOIN purchase_order_items poi ON fr.po_item_id = poi.id
JOIN purchase_orders po ON fr.purchase_order_id = po.id
JOIN entities s ON po.supplier_entity_id = s.id
WHERE fr.organization_id = :org_id
GROUP BY s.id, s.name
ORDER BY avg_fulfilment_pct;
```

---

## API Contracts

### Get Fulfilment Reconciliation

```http
GET /api/v1/delivery/fulfilment/{purchase_order_id}
```

**Response:**
```json
{
  "data": [
    {
      "id": "uuid",
      "purchase_order_id": "uuid",
      "po_item_id": "uuid",
      "quantity_ordered": "100.000000",
      "quantity_shipped": "100.000000",
      "quantity_received": "95.000000",
      "quantity_inspected": "95.000000",
      "quantity_accepted": "90.000000",
      "quantity_rejected": "5.000000",
      "quantity_outstanding": "10.000000",
      "quantity_excess": "0.000000",
      "shipped_pct": "100.00",
      "received_pct": "95.00",
      "accepted_pct": "90.00",
      "fulfilment_status": "partially_accepted",
      "last_calculated_at": "2026-01-20T10:00:00Z",
      "calculation_version": 5
    }
  ]
}
```

### Recalculate Fulfilment

```http
POST /api/v1/delivery/fulfilment/{purchase_order_id}/recalculate
```

---

## UI: Fulfilment Dashboard

### PO-Level View

| PO # | Supplier | Line | Item | Ordered | Shipped | Received | Accepted | Outstanding | Status |
|------|----------|------|------|---------|---------|----------|----------|-------------|--------|
| PO-100 | Acme Corp | 1 | Widget A | 100 | 100 | 95 | 90 | 10 | partially_accepted |
| PO-100 | Acme Corp | 2 | Widget B | 50 | 50 | 50 | 50 | 0 | fully_accepted |

### Line-Level Detail

Click line → shows:
- All shipments with quantities and status
- All GRNs with quantities and status
- All inspections with results
- All acceptances with decisions
- Discrepancy history
- Timeline

---

## Testing Scenarios

1. **Single shipment, single GRN, full acceptance**
2. **Multiple shipments, single GRN**
3. **Single shipment, multiple GRNs**
4. **Excess delivery within tolerance**
5. **Excess delivery exceeding tolerance (discrepancy)**
6. **Short delivery within tolerance**
7. **Short delivery exceeding tolerance (discrepancy)**
8. **Partial rejection after inspection**
9. **Backorder (cancelled shipment)**
10. **Duplicate GRN detection**
11. **Duplicate shipment detection**
12. **Recalculation on GRN status change**
13. **Recalculation on acceptance decision**
14. **Recalculation on discrepancy resolution with corrections**
15. **Cross-PO shipment (one shipment for multiple POs)**