# Quantity Reconciliation Rules

## Overview

This document defines the deterministic rules for quantity reconciliation across the delivery lifecycle — from ordered through shipped, received, inspected, accepted, and rejected.

**Key Principle**: All calculations use Decimal arithmetic with explicit precision. No floating-point. Full audit trail for every calculation.

---

## Quantity Categories

### Definitions

| Category | Field | Source | Description |
|----------|-------|--------|-------------|
| **Ordered** | `quantity_ordered` | PurchaseOrderItem | Quantity on purchase order |
| **Shipped** | `quantity_shipped` | ShipmentItem (sum) | Quantity supplier dispatched |
| **Received** | `quantity_received` | GoodsReceiptItem (sum) | Quantity buyer physically received |
| **Inspected** | `quantity_inspected` | InspectionRecord (sum) | Quantity inspected |
| **Accepted** | `quantity_accepted` | AcceptanceRecord (sum) | Quantity accepted by buyer |
| **Rejected** | `quantity_rejected` | AcceptanceRecord (sum) | Quantity rejected by buyer |
| **Quarantined** | `quantity_quarantined` | InspectionRecord (sum) | Held for further review |

### Derived Quantities

| Derived | Formula | Meaning |
|---------|---------|---------|
| `quantity_outstanding` | `ordered - accepted` | What remains to be fulfilled |
| `quantity_excess` | `max(0, received - ordered)` | Over-delivery amount |
| `shipped_pct` | `shipped / ordered * 100` | Shipment progress |
| `received_pct` | `received / ordered * 100` | Receipt progress |
| `accepted_pct` | `accepted / ordered * 100` | Acceptance progress |

---

## Aggregation Rules

### Shipped Quantity (per PO line item)

```python
def calculate_shipped(po_item_id: UUID) -> Decimal:
    """Sum of shipped quantities across all non-cancelled shipments."""
    return sum(
        item.quantity_shipped
        for item in get_shipment_items(po_item_id)
        if item.shipment.status not in ('cancelled', 'exception')
    )
```

### Received Quantity (per PO line item)

```python
def calculate_received(po_item_id: UUID) -> Decimal:
    """Sum of received quantities across all non-cancelled GRNs."""
    return sum(
        item.quantity_received
        for item in get_grn_items(po_item_id)
        if item.goods_receipt.status != 'cancelled'
    )
```

### Inspected Quantity (per GRN line item)

```python
def calculate_inspected(grn_item_id: UUID) -> Decimal:
    """Sum of inspected quantities across completed inspections."""
    return sum(
        insp.quantity_inspected
        for insp in get_inspections(grn_item_id)
        if insp.inspection_status == 'completed'
    )
```

### Accepted Quantity (per GRN line item)

```python
def calculate_accepted(grn_item_id: UUID) -> Decimal:
    """Sum of accepted quantities across all acceptance records."""
    return sum(
        acc.quantity_accepted
        for acc in get_acceptances(grn_item_id)
        if acc.decision == 'accepted'
    )
```

### Rejected Quantity (per GRN line item)

```python
def calculate_rejected(grn_item_id: UUID) -> Decimal:
    """Sum of rejected quantities across all acceptance records."""
    return sum(
        acc.quantity_rejected
        for acc in get_acceptances(grn_item_id)
        if acc.decision == 'rejected'
    )
```

---

## Reconciliation Constraints

### Hard Constraints (Enforced at DB Level)

| Constraint | Formula | Error If Violated |
|------------|---------|-------------------|
| Received ≤ Ordered + Tolerance | `received ≤ ordered * (1 + tolerance)` | Warning/Error |
| Accepted ≤ Received | `accepted ≤ received` | Hard Error |
| Rejected ≤ Received | `rejected ≤ received` | Hard Error |
| Accepted + Rejected ≤ Received | `accepted + rejected ≤ received` | Hard Error |
| Inspected ≤ Received | `inspected ≤ received` | Hard Error |
| Inspected = Accepted + Rejected + Quarantined | `inspected = accepted + rejected + quarantined` | Hard Error |

### Soft Constraints (Warnings)

| Rule | Formula | Severity |
|------|---------|----------|
| Received within tolerance | `\|received - ordered\| / ordered ≤ tolerance` | Warning |
| Shipped within tolerance | `\|shipped - ordered\| / ordered ≤ tolerance` | Warning |
| Excess delivery flagged | `received > ordered * (1 + excess_tolerance)` | Warning |

---

## Tolerance Configuration

### Standard Tolerances

```python
DEFAULT_TOLERANCES = {
    "quantity_tolerance_pct": Decimal("0.02"),      # 2% standard
    "quantity_excess_tolerance_pct": Decimal("0"),  # 0% - no over-ship by default
    "excess_tolerance_pct": Decimal("0.05"),        # 5% excess allowed
}
```

### Per-Category Tolerances

```python
CATEGORY_TOLERANCES = {
    "default": {"qty": "0.02", "excess": "0.05"},
    "raw_materials": {"qty": "0.01", "excess": "0.03"},
    "precision_components": {"qty": "0.005", "excess": "0.01"},
    "bulk_commodities": {"qty": "0.05", "excess": "0.10"},
    "office_supplies": {"qty": "0.02", "excess": "0.10"},
    "regulated_goods": {"qty": "0.001", "excess": "0.00"},
}
```

### Tolerance Resolution

```python
def get_tolerance(category: str, tolerance_type: str) -> Decimal:
    """Resolve tolerance for a category."""
    if category in CATEGORY_TOLERANCES:
        return Decimal(CATEGORY_TOLERANCES[category][tolerance_type])
    return DEFAULT_TOLERANCES[tolerance_type]
```

---

## Reconciliation Status Derivation

### Status Logic

```python
def derive_fulfilment_status(
    ordered: Decimal,
    shipped: Decimal,
    received: Decimal,
    accepted: Decimal,
    config: ReconciliationConfig
) -> str:
    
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

### Status Transitions (Automatic)

```
pending → partially_shipped → shipped → partially_received → received
                                      → partially_accepted → fully_accepted
                                      → over_delivered
                                      → disputed (if discrepancy)
```

---

## Multi-Shipment & Multi-GRN Handling

### Shipment Aggregation

```python
def aggregate_shipments(po_item_id: UUID) -> AggregatedQuantities:
    items = get_shipment_items(po_item_id)
    
    # Only count non-cancelled shipments
    active_items = [i for i in items if i.shipment.status not in ('cancelled', 'exception')]
    
    return AggregatedQuantities(
        total_shipped=sum(i.quantity_shipped for i in active_items),
        by_shipment={i.shipment_id: i.quantity_shipped for i in active_items},
        shipment_count=len(active_items),
    )
```

### GRN Aggregation

```python
def aggregate_grns(po_item_id: UUID) -> AggregatedQuantities:
    items = get_grn_items(po_item_id)
    
    # Only count non-cancelled GRNs
    active_items = [i for i in items if i.goods_receipt.status != 'cancelled']
    
    return AggregatedQuantities(
        total_received=sum(i.quantity_received for i in active_items),
        total_accepted=sum(calculate_accepted(i.id) for i in active_items),
        total_rejected=sum(calculate_rejected(i.id) for i in active_items),
        by_grn={i.goods_receipt_id: i.quantity_received for i in active_items},
        grn_count=len(active_items),
    )
```

### Duplicate Prevention

```python
def validate_no_duplicates(po_item_id: UUID) -> List[DuplicateError]:
    errors = []
    
    # Check shipment duplicates
    shipment_items = get_shipment_items(po_item_id)
    po_lines_seen = set()
    for item in shipment_items:
        key = (item.shipment_id, item.po_item_id)
        if key in po_lines_seen:
            errors.append(DuplicateError(
                type="shipment_duplicate",
                message=f"PO line {item.po_item_id} appears twice in shipment {item.shipment_id}"
            ))
        po_lines_seen.add(key)
    
    # Check GRN duplicates
    grn_items = get_grn_items(po_item_id)
    po_lines_seen = set()
    for item in grn_items:
        key = (item.goods_receipt_id, item.po_item_id)
        if key in po_lines_seen:
            errors.append(DuplicateError(
                type="grn_duplicate",
                message=f"PO line {item.po_item_id} appears twice in GRN {item.goods_receipt_id}"
            ))
        po_lines_seen.add(key)
    
    return errors
```

---

## Partial Delivery Scenarios

### Scenario 1: Multiple Shipments, Single GRN

```
PO Line: 100 units
├── Shipment A: 40 units
├── Shipment B: 35 units
├── Shipment C: 25 units
└── GRN-001: 75 units (received A + B)

Aggregated:
- ordered: 100
- shipped: 100 (40+35+25)
- received: 75
- outstanding: 25
- status: partially_received
```

### Scenario 2: Multiple GRNs, Single Shipment

```
PO Line: 100 units
├── Shipment A: 100 units
├── GRN-001: 60 units
├── GRN-002: 30 units
└── GRN-003: 10 units

Aggregated:
- ordered: 100
- shipped: 100
- received: 100
- accepted: 100 (after acceptance)
- status: fully_accepted
```

### Scenario 3: Excess Delivery

```
PO Line: 100 units
├── Shipment A: 110 units (10% excess)
└── GRN-001: 110 units

Aggregated:
- ordered: 100
- shipped: 110
- received: 110
- excess: 10
- status: over_delivered
```

### Scenario 4: Partial Rejection

```
PO Line: 100 units
├── Shipment A: 100 units
├── GRN-001: 100 units
├── Inspection: 100 inspected
└── Acceptance: 90 accepted, 10 rejected

Aggregated:
- ordered: 100
- shipped: 100
- received: 100
- accepted: 90
- rejected: 10
- outstanding: 10
- status: partially_accepted
```

---

## Unit of Measure (UOM) Conversion

### UOM Consistency

```python
def validate_uom_consistency(po_item_id: UUID) -> List[UOMError]:
    errors = []
    
    po_item = get_po_item(po_item_id)
    po_uom = po_item.unit_of_measure
    
    # Check shipment items
    for item in get_shipment_items(po_item_id):
        if item.unit_of_measure and item.unit_of_measure != po_uom:
            if not can_convert(item.unit_of_measure, po_uom):
                errors.append(UOMError(
                    source="shipment",
                    entity_id=item.id,
                    expected_uom=po_uom,
                    actual_uom=item.unit_of_measure,
                ))
    
    # Check GRN items
    for item in get_grn_items(po_item_id):
        if item.unit_of_measure and item.unit_of_measure != po_uom:
            if not can_convert(item.unit_of_measure, po_uom):
                errors.append(UOMError(
                    source="grn",
                    entity_id=item.id,
                    expected_uom=po_uom,
                    actual_uom=item.unit_of_measure,
                ))
    
    return errors
```

### UOM Conversion

```python
UOM_CONVERSIONS = {
    ("KG", "LB"): Decimal("2.20462"),
    ("LB", "KG"): Decimal("0.453592"),
    ("M", "FT"): Decimal("3.28084"),
    ("FT", "M"): Decimal("0.3048"),
    ("L", "GAL"): Decimal("0.264172"),
    ("GAL", "L"): Decimal("3.78541"),
}

def convert_quantity(qty: Decimal, from_uom: str, to_uom: str) -> Decimal:
    if from_uom == to_uom:
        return qty
    key = (from_uom.upper(), to_uom.upper())
    if key in UOM_CONVERSIONS:
        return qty * UOM_CONVERSIONS[key]
    raise UOMConversionError(f"No conversion from {from_uom} to {to_uom}")
```

---

## Decimal Precision Rules

### Precision Standards

| Quantity Type | Precision | Scale |
|---------------|-----------|-------|
| Ordered/Received/Shipped | 18 | 6 |
| Inspected/Accepted/Rejected | 18 | 6 |
| Percentages | 5 | 2 |
| Financial (amounts) | 19 | 4 |

### Rounding Rules

```python
from decimal import ROUND_HALF_UP

def round_quantity(qty: Decimal) -> Decimal:
    """Round to 6 decimal places."""
    return qty.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)

def round_percentage(pct: Decimal) -> Decimal:
    """Round to 2 decimal places."""
    return pct.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def round_financial(amt: Decimal) -> Decimal:
    """Round to 4 decimal places."""
    return amt.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
```

### Arithmetic Operations

```python
# All quantity arithmetic uses Decimal
# Never use float for financial/quantity calculations

def safe_add(*quantities: Decimal) -> Decimal:
    return sum(round_quantity(q) for q in quantities)

def safe_subtract(minuend: Decimal, subtrahend: Decimal) -> Decimal:
    return round_quantity(minuend - subtrahend)

def safe_multiply(qty: Decimal, factor: Decimal) -> Decimal:
    return round_quantity(qty * factor)

def safe_divide(numerator: Decimal, denominator: Decimal) -> Decimal:
    if denominator == 0:
        return Decimal('0')
    return round_percentage(numerator / denominator * 100)
```

---

## Reconciliation Recalculation

### Trigger Events

| Event | Recalculation Scope |
|-------|---------------------|
| ShipmentItem created/updated | PO line item |
| Shipment status → cancelled | PO line item |
| GoodsReceiptItem created/updated | PO line item |
| GoodsReceipt status → cancelled | PO line item |
| InspectionRecord status → completed | GRN line item |
| AcceptanceRecord created/updated | GRN line item |
| Discrepancy resolved with corrections | PO line item |

### Recalculation Process

```python
def recalculate_fulfilment(po_item_id: UUID) -> FulfilmentReconciliation:
    # 1. Get or create reconciliation record
    reconciliation = get_or_create_fulfilment(po_item_id)
    
    # 2. Get PO item for ordered quantity
    po_item = get_po_item(po_item_id)
    reconciliation.quantity_ordered = po_item.quantity
    
    # 3. Calculate shipped
    reconciliation.quantity_shipped = calculate_shipped(po_item_id)
    
    # 4. Calculate received
    reconciliation.quantity_received = calculate_received(po_item_id)
    
    # 5. Calculate inspected
    reconciliation.quantity_inspected = sum(
        calculate_inspected(item.id) 
        for item in get_grn_items(po_item_id)
    )
    
    # 6. Calculate accepted
    reconciliation.quantity_accepted = sum(
        calculate_accepted(item.id) 
        for item in get_grn_items(po_item_id)
    )
    
    # 7. Calculate rejected
    reconciliation.quantity_rejected = sum(
        calculate_rejected(item.id) 
        for item in get_grn_items(po_item_id)
    )
    
    # 8. Derive quantities
    reconciliation.quantity_outstanding = max(
        Decimal("0"), 
        reconciliation.quantity_ordered - reconciliation.quantity_accepted
    )
    reconciliation.quantity_excess = max(
        Decimal("0"), 
        reconciliation.quantity_received - reconciliation.quantity_ordered
    )
    
    # 9. Calculate percentages
    reconciliation.shipped_pct = safe_divide(reconciliation.quantity_shipped, reconciliation.quantity_ordered)
    reconciliation.received_pct = safe_divide(reconciliation.quantity_received, reconciliation.quantity_ordered)
    reconciliation.accepted_pct = safe_divide(reconciliation.quantity_accepted, reconciliation.quantity_ordered)
    
    # 10. Derive status
    reconciliation.fulfilment_status = derive_fulfilment_status(
        reconciliation.quantity_ordered,
        reconciliation.quantity_shipped,
        reconciliation.quantity_received,
        reconciliation.quantity_accepted,
        config
    )
    
    # 11. Update metadata
    reconciliation.last_calculated_at = datetime.now(timezone.utc)
    reconciliation.calculation_version += 1
    
    return reconciliation
```

---

## Reporting & Validation

### Reconciliation Report

```sql
SELECT 
    po.document_number AS po_number,
    poi.line_number,
    poi.description,
    poi.product_code,
    fr.quantity_ordered,
    fr.quantity_shipped,
    fr.quantity_received,
    fr.quantity_inspected,
    fr.quantity_accepted,
    fr.quantity_rejected,
    fr.quantity_outstanding,
    fr.quantity_excess,
    fr.shipped_pct,
    fr.received_pct,
    fr.accepted_pct,
    fr.fulfilment_status
FROM fulfilment_reconciliation fr
JOIN purchase_order_items poi ON fr.po_item_id = poi.id
JOIN purchase_orders po ON fr.purchase_order_id = po.id
WHERE fr.organization_id = :org_id
ORDER BY po.document_number, poi.line_number;
```

### Validation Queries

```sql
-- Find inconsistencies
SELECT * FROM fulfilment_reconciliation
WHERE quantity_accepted > quantity_received
   OR quantity_rejected > quantity_received
   OR quantity_accepted + quantity_rejected > quantity_received
   OR quantity_received > quantity_ordered * 1.05
   OR quantity_shipped > quantity_ordered * 1.05;
```

---

## Testing Scenarios

1. **Exact match**: Ordered=100, Shipped=100, Received=100, Accepted=100 → fully_accepted
2. **Partial receipt**: Ordered=100, Shipped=100, Received=60 → partially_received
3. **Excess within tolerance**: Ordered=100, Received=102 (2% tolerance) → received
3. **Excess over tolerance**: Ordered=100, Received=110 (5% tolerance) → over_delivered
4. **Partial rejection**: Received=100, Accepted=95, Rejected=5 → partially_accepted
5. **Multiple shipments**: 3 shipments (40+35+25) = 100 → shipped=100
5. **Multiple GRNs**: 3 GRNs (40+35+25) = 100 → received=100
6. **Partial rejection then re-receipt**: Rejected=5, then new GRN=5 → accepted=100
7. **UOM conversion**: PO in KG, Shipment in LB → auto-convert
8. **Cancelled shipment**: Shipment cancelled → excluded from shipped total
9. **Cancelled GRN**: GRN cancelled → excluded from received total
10. **Precision edge case**: 0.000001 quantities handled correctly