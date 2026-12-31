# PurchaseVerify Verification Engine

## Overview

The Verification Engine performs deterministic comparison of matched documents (PO ↔ Invoice, PO + Invoice + Receipt) to identify discrepancies across quantities, prices, taxes, currencies, and totals.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                   VERIFICATION ENGINE                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  Document    │    │   Rules      │    │  Finding     │      │
│  │  Pairing     │───►│   Engine     │───►│  Generation  │      │
│  └──────────────┘    └──────────────┘    └──────┬───────┘      │
│                                                  │              │
│                                                  ▼              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │  Decision    │    │  Resolution  │    │  Audit &     │      │
│  │  Recording   │◄───│  Tracking    │◄───│  History     │      │
│  └──────────────┘    └──────────────┘    └──────────────┘      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## Verification Types

### Two-Way Matching (PO ↔ Invoice)

Compares purchase order against invoice at header and line level.

| Check | Description | Tolerance Source |
|-------|-------------|------------------|
| **Header Total** | PO total vs Invoice total | `config.total_tolerance_pct` |
| **Line Quantity** | PO line qty vs Invoice line qty | `config.quantity_tolerance_pct` |
| **Line Unit Price** | PO line price vs Invoice line price | `config.price_tolerance_pct` |
| **Line Discount** | PO discount vs Invoice discount | `config.discount_tolerance_pct` |
| **Line Tax Rate** | PO tax rate vs Invoice tax rate | `config.tax_rate_tolerance_pct` |
| **Line Tax Amount** | Calculated tax vs Invoice tax | `config.tax_amount_tolerance_pct` |
| **Line Total** | PO line total vs Invoice line total | `config.line_total_tolerance_pct` |
| **Currency** | PO currency vs Invoice currency | Exact match required |
| **Tax Calculation** | Recalculate tax, compare to invoice | `config.tax_calculation_tolerance` |
| **Missing Lines** | Invoice lines without PO match | Flag if `allow_extra_lines=false` |
| **Extra Lines** | PO lines without invoice match | Flag if partial invoicing not allowed |

### Three-Way Matching (PO + Invoice + Receipt)

Adds goods receipt verification:

| Check | Description | Tolerance |
|-------|-------------|-----------|
| **Received Qty** | Receipt qty vs Invoice qty | `config.quantity_tolerance_pct` |
| **Accepted Qty** | Accepted qty vs Invoice qty | `config.quantity_tolerance_pct` |
| **Price Verification** | Receipt doesn't have price - uses PO price | N/A |
| **Receipt Completeness** | All invoiced items received | Based on `quantity_received` |

---

## Rules Engine

### Rule Structure

```python
@dataclass
class VerificationRule:
    code: str                    # Unique identifier: "QTY-001"
    name: str                    # Human readable: "Quantity Mismatch"
    category: str                # "quantity" | "price" | "tax" | "currency" | "total" | "line" | "document"
    severity: str                # "info" | "warning" | "error" | "critical"
    applies_to: List[str]        # ["two_way", "three_way"]
    condition: Callable          # Function returning (bool, Dict[evidence])
    tolerance_config: str        # Config key for tolerance
    message_template: str        # "Expected {expected}, found {actual}"
    auto_resolution_hint: str    # "Contact supplier for credit memo"
```

### Built-in Rules

#### Quantity Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `QTY-001` | Line Quantity Mismatch | `\|inv_qty - po_qty\| / po_qty > tolerance` | warning |
| `QTY-002` | Line Quantity Exceeds PO | `inv_qty > po_qty * (1 + tolerance)` | error |
| `QTY-003` | Line Quantity Short | `inv_qty < po_qty * (1 - tolerance)` | warning |
| `QTY-004` | Missing Line Item | Invoice line has no PO match | warning |
| `QTY-005` | Extra Line Item | PO line has no invoice match | info |
| `QTY-006` | Received vs Invoiced | `inv_qty > received_qty * (1 + tolerance)` | error |
| `QTY-007` | Partial Receipt | `received_qty < po_qty` (not error) | info |

#### Price Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `PRC-001` | Unit Price Mismatch | `\|inv_price - po_price\| / po_price > tolerance` | warning |
| `PRC-002` | Unit Price Exceeds PO | `inv_price > po_price * (1 + tolerance)` | error |
| `PRC-003` | Discount Mismatch | `\|inv_discount - po_discount\| > tolerance` | warning |
| `PRC-004` | Unauthorized Charge | Invoice line not in PO, amount > 0 | error |
| `PRC-005` | Missing Discount | PO has discount, invoice doesn't | warning |

#### Tax Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `TAX-001` | Tax Rate Mismatch | `\|inv_tax_rate - po_tax_rate\| > rate_tolerance` | warning |
| `TAX-002` | Tax Amount Mismatch | Recalculated tax ≠ invoice tax | error |
| `TAX-003` | Tax Calculation Error | `inv_tax ≠ inv_subtotal * inv_tax_rate` | error |
| `TAX-004` | Tax Jurisdiction Mismatch | Different tax jurisdiction inferred | warning |

#### Currency Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `CUR-001` | Currency Mismatch | `inv_currency ≠ po_currency` | critical |
| `CUR-002` | Exchange Rate Variance | Converted amount differs > tolerance | warning |

#### Total Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `TOT-001` | Invoice Total Mismatch | `\|inv_total - po_total\| / po_total > tolerance` | warning |
| `TOT-002` | Overbilling | `inv_total > po_total * (1 + tolerance)` | error |
| `TOT-003` | Rounding Error | Sum of lines ≠ header total | warning |

#### Document Rules

| Code | Name | Condition | Severity |
|------|------|-----------|----------|
| `DOC-001` | Duplicate Invoice | Same supplier + number + date + amount | critical |
| `DOC-002` | Duplicate Billing | Same PO line invoiced twice | error |
| `DOC-003` | Missing PO Reference | Invoice has no PO reference | warning |
| `DOC-004` | Invalid PO Reference | PO reference doesn't exist | error |
| `DOC-005` | Supplier Mismatch | Invoice supplier ≠ PO supplier | critical |

---

## Tolerance Configuration

```python
class VerificationTolerances(BaseModel):
    # Quantity tolerances (percentage of PO quantity)
    quantity_tolerance_pct: Decimal = Decimal("0.02")      # 2%
    quantity_exceeds_tolerance_pct: Decimal = Decimal("0") # 0% - no over-ship
    
    # Price tolerances
    price_tolerance_pct: Decimal = Decimal("0.01")         # 1%
    price_exceeds_tolerance_pct: Decimal = Decimal("0")    # 0% - no over-charge
    
    # Discount tolerances
    discount_tolerance_pct: Decimal = Decimal("0.005")     # 0.5%
    
    # Tax tolerances
    tax_rate_tolerance_pct: Decimal = Decimal("0.001")     # 0.1% (basis points)
    tax_amount_tolerance_pct: Decimal = Decimal("0.005")   # 0.5%
    tax_calculation_tolerance: Decimal = Decimal("0.01")   # 1 cent
    
    # Line total tolerances
    line_total_tolerance_pct: Decimal = Decimal("0.005")   # 0.5%
    
    # Header total tolerances
    total_tolerance_pct: Decimal = Decimal("0.005")        # 0.5%
    
    # Currency
    exchange_rate_tolerance_pct: Decimal = Decimal("0.02") # 2%
    
    # Behavioral
    allow_partial_invoicing: bool = True
    allow_multiple_invoices_per_po: bool = True
    allow_extra_lines_on_invoice: bool = False
    require_receipt_for_payment: bool = False
```

---

## Verification Process

### Two-Way Verification Flow

```python
def verify_two_way(po: PurchaseOrder, invoice: PurchaseInvoice, 
                   match: POInvoiceMatch) -> VerificationResult:
    
    findings = []
    
    # 1. Header-level checks
    findings.extend(check_currency_match(po, invoice))
    findings.extend(check_total_match(po, invoice))
    findings.extend(check_tax_calculation(invoice))
    findings.extend(check_duplicate_invoice(invoice))
    
    # 2. Line-level checks (matched lines)
    for inv_line, po_line in match.matched_lines:
        findings.extend(check_quantity(po_line, inv_line))
        findings.extend(check_unit_price(po_line, inv_line))
        findings.extend(check_discount(po_line, inv_line))
        findings.extend(check_tax_rate(po_line, inv_line))
        findings.extend(check_tax_amount(po_line, inv_line))
        findings.extend(check_line_total(po_line, inv_line))
    
    # 3. Unmatched lines
    for inv_line in match.unmatched_invoice_lines:
        findings.extend(check_unauthorized_charge(inv_line))
        findings.extend(check_missing_po_line(inv_line))
    
    for po_line in match.unmatched_po_lines:
        findings.extend(check_missing_invoice_line(po_line))
    
    # 4. Aggregate findings
    result = VerificationResult(
        po_invoice_match_id=match.id,
        overall_status=determine_overall_status(findings),
        findings=findings,
        summary=generate_summary(findings)
    )
    
    return result
```

### Three-Way Verification Flow

```python
def verify_three_way(po: PurchaseOrder, invoice: PurchaseInvoice, 
                     receipt: GoodsReceipt, match: ThreeWayMatch) -> VerificationResult:
    
    # First run two-way
    two_way_result = verify_two_way(po, invoice, match.po_invoice_match)
    
    # Then add receipt checks
    receipt_findings = []
    for inv_line, po_line, rec_line in match.matched_triplets:
        receipt_findings.extend(check_received_quantity(rec_line, inv_line))
        receipt_findings.extend(check_accepted_quantity(rec_line, inv_line))
        receipt_findings.extend(check_receipt_completeness(po_line, rec_line))
    
    # Combine
    all_findings = two_way_result.findings + receipt_findings
    
    return VerificationResult(...)
```

---

## Finding Generation

### Finding Structure

```python
@dataclass
class VerificationFinding:
    finding_type: str              # From rule.code
    severity: str                  # info | warning | error | critical
    title: str                     # Short title
    description: str               # Detailed description
    expected_value: str            # Expected (from PO/receipt)
    actual_value: str              # Actual (from invoice)
    field_references: List[str]    # ["items[0].quantity", "items[0].unit_price"]
    rule_code: str                 # e.g., "QTY-001"
    rule_metadata: Dict            # Tolerance used, calculation details
    detected_at: datetime
```

### Example Finding

```json
{
  "finding_type": "quantity_mismatch",
  "severity": "warning",
  "title": "Line 1 Quantity Mismatch",
  "description": "Invoice quantity (12) exceeds PO quantity (10) by 20.0%, exceeding 2.0% tolerance",
  "expected_value": "10",
  "actual_value": "12",
  "field_references": ["items[0].quantity"],
  "rule_code": "QTY-002",
  "rule_metadata": {
    "po_quantity": "10",
    "invoice_quantity": "12",
    "variance_pct": "0.20",
    "tolerance_pct": "0.02",
    "variance_amount": "2"
  }
}
```

---

## Overall Status Determination

```python
def determine_overall_status(findings: List[Finding]) -> str:
    if not findings:
        return "perfect_match"
    
    has_critical = any(f.severity == "critical" for f in findings)
    has_error = any(f.severity == "error" for f in findings)
    has_warning = any(f.severity == "warning" for f in findings)
    
    if has_critical:
        return "failed"
    elif has_error:
        return "discrepancy_found"
    elif has_warning:
        return "matched_with_discrepancies"
    else:
        return "verified"  # info only
```

### Status Meanings

| Status | Meaning | Action Required |
|--------|---------|-----------------|
| `perfect_match` | No findings | Auto-approve |
| `verified` | Info findings only | Auto-approve |
| `matched_with_discrepancies` | Warnings present | Review recommended |
| `discrepancy_found` | Errors present | Review required |
| `failed` | Critical issues | Block payment, escalate |

---

## Decision Engine

### Decision Workflow

```
Finding Created (status: open)
         │
         ▼
┌─────────────────────┐
│  Auto-Resolution    │───No──► Requires Human Review
│  (config-based)     │
└─────────┬───────────┘
          │ Yes
          ▼
┌─────────────────────┐
│  Apply Resolution   │
│  (waive/adjust)     │
└─────────┬───────────┘
          │
          ▼
    Finding Resolved
    (status: resolved)
```

### Auto-Resolution Rules

```python
AUTO_RESOLUTION_CONFIG = {
    # Auto-waive info findings
    "info": "waive",
    
    # Auto-waive quantity warnings within 2x tolerance
    "QTY-001": lambda f: f.rule_metadata["variance_pct"] < 2 * config.quantity_tolerance_pct,
    
    # Auto-waive price warnings within 2x tolerance
    "PRC-001": lambda f: f.rule_metadata["variance_pct"] < 2 * config.price_tolerance_pct,
    
    # Auto-escalate critical
    "critical": "escalate",
    
    # Never auto-resolve errors
    "error": "manual",
    
    # Never auto-resolve: currency, duplicate, supplier mismatch
    "CUR-001": "manual",
    "DOC-001": "manual",
    "DOC-005": "manual",
}
```

### Human Decision Types

| Decision | When to Use | Effect |
|----------|-------------|--------|
| `accepted` | Finding is valid, no correction needed | Finding → resolved, no financial change |
| `corrected` | Invoice value was wrong | Provide `corrected_value`, update invoice |
| `waived` | Accept discrepancy, no correction | Finding → resolved, flag for reporting |
| `escalated` | Needs management approval | Create escalation task |
| `deferred` | Decide later | Finding stays open |

---

## Discrepancy Catalog

Standardized discrepancy codes for reporting:

| Code | Category | Title | Default Resolution |
|------|----------|-------|-------------------|
| `QTY-001` | quantity | Quantity Mismatch | negotiate |
| `QTY-002` | quantity | Quantity Exceeds PO | reject |
| `QTY-003` | quantity | Quantity Short | accept |
| `PRC-001` | price | Unit Price Mismatch | negotiate |
| `PRC-002` | price | Price Exceeds PO | reject |
| `TAX-001` | tax | Tax Rate Mismatch | negotiate |
| `TAX-002` | tax | Tax Amount Error | correct |
| `CUR-001` | currency | Currency Mismatch | escalate |
| `TOT-001` | total | Invoice Total Mismatch | negotiate |
| `DOC-001` | documentation | Duplicate Invoice | reject |
| `DOC-002` | documentation | Duplicate Billing | correct |

---

## Resolution Tracking

### Resolution Types

| Type | Description | Financial Impact |
|------|-------------|------------------|
| `accepted` | Pay as invoiced | $0 |
| `corrected` | Adjust invoice value | +/- amount |
| `supplier_credit` | Supplier issues credit memo | -amount |
| `supplier_debit` | Supplier issues debit memo | +amount |
| `price_adjustment` | Negotiated price change | +/- amount |
| `quantity_adjustment` | Verified quantity change | +/- amount |
| `waived` | Accept discrepancy | $0 |
| `escalated` | Management decision | TBD |
| `write_off` | Small amount write-off | -amount |

### Resolution Record

```python
@dataclass
class DiscrepancyResolution:
    discrepancy_id: UUID
    verification_finding_id: UUID
    resolution_type: str
    resolution_amount: Decimal
    resolution_currency: str
    supplier_entity_id: UUID
    resolved_by_user_id: UUID
    approved_by_user_id: UUID
    resolution_note: str
    supplier_response: str
    resolved_at: datetime
```

---

## Performance

### Optimization Strategies

1. **Rule Compilation**: Pre-compile rule conditions to SQL where possible
2. **Batch Verification**: Process multiple matches in single transaction
3. **Incremental Verification**: Re-verify only changed lines on revision
4. **Caching**: Cache PO/invoice data during batch runs

### Expected Performance

| Operation | Target |
|-----------|--------|
| Single two-way verification | < 50ms |
| Single three-way verification | < 100ms |
| Batch (100 matches) | < 5s |
| Finding generation | < 10ms per finding |

---

## Testing

### Rule Testing

```python
def test_qty_001_triggers_on_variance():
    po_line = create_po_line(quantity=100)
    inv_line = create_inv_line(quantity=103)  # 3% variance
    config = VerificationTolerances(quantity_tolerance_pct=0.02)
    
    findings = rule_engine.execute([QTY_001], po_line, inv_line, config)
    
    assert len(findings) == 1
    assert findings[0].rule_code == "QTY-001"
    assert findings[0].severity == "warning"

def test_qty_002_triggers_on_exceed():
    po_line = create_po_line(quantity=100)
    inv_line = create_inv_line(quantity=105)  # 5% exceeds
    config = VerificationTolerances(quantity_tolerance_pct=0.02, quantity_exceeds_tolerance_pct=0)
    
    findings = rule_engine.execute([QTY_002], po_line, inv_line, config)
    
    assert len(findings) == 1
    assert findings[0].severity == "error"

def test_no_finding_within_tolerance():
    po_line = create_po_line(quantity=100)
    inv_line = create_inv_line(quantity=101)  # 1% variance
    config = VerificationTolerances(quantity_tolerance_pct=0.02)
    
    findings = rule_engine.execute([QTY_001], po_line, inv_line, config)
    
    assert len(findings) == 0
```

### Property-Based Tests

```python
@given(
    po_qty=positive_decimals(),
    inv_qty=positive_decimals(),
    tolerance=decimal_percentages()
)
def test_quantity_symmetry(po_qty, inv_qty, tolerance):
    config = VerificationTolerances(quantity_tolerance_pct=tolerance)
    engine = VerificationEngine(config)
    
    po_line = create_po_line(quantity=po_qty)
    inv_line = create_inv_line(quantity=inv_qty)
    
    findings = engine.verify_line(po_line, inv_line)
    
    # Variance calculation should be symmetric
    variance = abs(inv_qty - po_qty) / po_qty
    if variance > tolerance:
        assert any(f.rule_code == "QTY-001" for f in findings)
    else:
        assert not any(f.rule_code == "QTY-001" for f in findings)
```

---

## Monitoring

### Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `verification.runs_total` | Counter | Total verification runs |
| `verification.findings_generated` | Counter | Findings by type/severity |
| `verification.auto_resolved` | Counter | Auto-resolved findings |
| `verification.manual_review_rate` | Gauge | % requiring review |
| `verification.duration_ms` | Histogram | Verification latency |
| `verification.discrepancy_financial_impact` | Histogram | $ impact of discrepancies |

### Alerts

- `verification.critical_findings > 0` → Page on-call
- `verification.manual_review_rate > 20%` → Investigate config
- `verification.duration_ms.p99 > 500ms` → Performance alert

---

## Extensibility

### Custom Rules

```python
# Register custom rule
@verification_engine.register_rule
class CustomRule(VerificationRule):
    code = "CUST-001"
    name = "Custom Validation"
    category = "custom"
    severity = "warning"
    
    def condition(self, po_line, inv_line, context):
        # Custom logic
        if inv_line.custom_field != po_line.custom_field:
            return True, {"expected": po_line.custom_field, "actual": inv_line.custom_field}
        return False, {}
```

### Rule Configuration via API

```http
POST /api/v1/procurement/config/verification-rules
{
  "code": "QTY-001",
  "enabled": true,
  "severity": "error",
  "tolerance_override_pct": "0.05"
}
```

---

## Integration Points

### With Matching Engine

```python
# Matching provides line pairings
match_result = matching_engine.match(invoice)
verification_result = verification_engine.verify(match_result)

# Verification can request re-match
if verification_result.needs_rematch():
    new_match = matching_engine.rematch(invoice, verification_result.unmatched_lines)
```

### With DocumentHub

- Invoice extraction confidence affects verification strictness
- Low confidence → stricter tolerances, more human review

### With EntityLink

- Supplier identity affects tax jurisdiction rules
- Supplier payment terms affect total verification

### Downstream Systems

- ERP: Push verified invoices for payment
- Analytics: Stream findings for dashboards
- Audit: Immutable finding trail