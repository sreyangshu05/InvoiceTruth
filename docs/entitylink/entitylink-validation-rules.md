# EntityLink Validation Rules

## Overview

EntityLink implements a deterministic validation engine that runs after structured extraction to verify financial consistency, completeness, and data integrity. All rules are transparent, explainable, and auditable.

## Validation Architecture

```
Extraction Complete
        │
        ▼
┌───────────────────┐
│  Validation Engine │
│  (deterministic)   │
└────────┬──────────┘
         │
    ┌────┴────┬──────────┐
    ▼         ▼          ▼
┌────────┐ ┌────────┐ ┌────────┐
│ Cross- │ │  Field │ │ Schema │
│ Field  │ │  Level │ │  Comp  │
└────┬───┘ └────┬───┘ └────┬───┘
     │          │          │
     ▼          ▼          ▼
┌───────────────────────────┐
│  Aggregated Findings      │
│  • severity: critical     │
│  • severity: error        │
│  • severity: warning      │
│  • severity: info         │
└───────────┬───────────────┘
            │
            ▼
    ┌───────────────┐
    │ Status Update │
    │ valid |       │
    │ invalid |     │
    │ review_req    │
    └───────────────┘
```

---

## Validation Categories

### 1. Cross-Field Consistency (Financial)

#### Invoice Totals
| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `invoice.total_matches_subtotal_plus_tax` | `total = subtotal + tax_amount + discount_amount` | error |
| `invoice.tax_matches_rate` | `tax_amount = subtotal × tax_rate` (within rounding) | warning |
| `invoice.line_items_sum_matches_subtotal` | `Σ line_total = subtotal` | error |
| `invoice.total_matches_amount_paid_plus_balance` | `total = amount_paid + balance_due` | error |
| `invoice.currency_consistent` | All monetary fields same currency | error |

#### Purchase Order
| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `po.total_matches_subtotal_plus_tax` | Same as invoice | error |
| `po.line_items_sum_matches_subtotal` | Σ line_total = subtotal | error |

#### Credit/Debit Note
| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `credit_note.total_refers_to_original` | References original invoice | warning |
| `credit_note.total_not_exceed_original` | ≤ original invoice total | error |

#### Payment/Receipt
| Rule Code | Description | Severity |
|-----------|-------------|----------|
| `receipt.amount_paid_matches_invoice` | amount_paid ≤ invoice.total | error |
| `payment_confirmation.amount_matches_invoice` | Same | error |

### 2. Field-Level Validation

#### Required Fields (per schema)
| Document Type | Required Fields |
|---------------|-----------------|
| invoice_v1 | invoice_number, invoice_date, supplier_name, customer_name, currency, line_items, total |
| credit_note_v1 | credit_note_number, credit_note_date, supplier_name, customer_name, currency, line_items, total |
| purchase_order_v1 | po_number, po_date, supplier_name, buyer_name, currency, line_items, total |
| receipt_v1 | receipt_number, receipt_date, payer_name, payee_name, currency, amount, payment_method |

#### Field Format Validation
| Field | Validation |
|-------|------------|
| invoice_number | Non-empty, max 64 chars |
| invoice_date / due_date | Valid ISO date, not future > 30 days |
| email | RFC 5322 format |
| phone | E.164 or national format |
| tax_id | Jurisdiction-specific format |
| currency | ISO 4217 (3 letters) |
| monetary amounts | Decimal string, 2 decimal places max |
| percentages | 0-100 (or decimal 0-1) |

#### Field Value Ranges
| Field | Min | Max |
|-------|-----|-----|
| quantity | 0.001 | 999999 |
| unit_price | 0 | 999999999.99 |
| tax_rate | 0 | 100 |
| discount | 0 | 100 |
| line_total | 0 | 999999999.99 |

### 3. Schema Compliance

#### Schema Validation (JSON Schema Draft 2020-12)
```python
def validate_extraction_data(schema_name: str, data: dict) -> list[str]:
    """Returns list of validation errors (empty if valid)"""
```

#### Schema Constraints
| Constraint | Enforced |
|------------|----------|
| Required fields present | ✅ |
| No additional properties | ✅ (strict) |
| Type matching | ✅ |
| String patterns (regex) | ✅ |
| Numeric ranges | ✅ |
| Enum values | ✅ |
| Array minItems | ✅ |

#### Schema Versioning
| Schema | Version | Status |
|--------|---------|--------|
| invoice_v1 | 1.0.0 | Active |
| credit_note_v1 | 1.0.0 | Active |
| purchase_order_v1 | 1.0.0 | Active |
| ... | ... | ... |

### 4. Business Rule Validation

#### Date Logic
| Rule | Description | Severity |
|------|-------------|----------|
| `due_date_after_invoice_date` | due_date ≥ invoice_date | warning |
| `invoice_date_not_future` | invoice_date ≤ today + 30 days | warning |
| `delivery_date_after_order_date` | PO/delivery chronology | warning |
| `payment_date_after_invoice` | Payment after invoice | warning |

#### Identifier Uniqueness
| Rule | Description | Severity |
|------|-------------|----------|
| `invoice_number_unique_per_supplier` | Per supplier per org | error |
| `po_number_unique_per_buyer` | Per buyer per org | error |
| `credit_note_references_valid_invoice` | Original exists | error |

#### Tax Compliance
| Jurisdiction | Rule | Severity |
|--------------|------|----------|
| India (GST) | GSTIN format, HSN codes | error |
| EU (VAT) | VAT number format, reverse charge | warning |
| US | EIN format, 1099 requirements | warning |

---

## Finding Structure

```json
{
  "rule_code": "invoice.total_matches_subtotal_plus_tax",
  "severity": "error",
  "message": "Invoice total (150.00) does not match subtotal (125.00) + tax (12.50) = 137.50",
  "expected": "137.50",
  "actual": "150.00",
  "field_references": ["subtotal", "tax_amount", "total"],
  "rule_metadata": {
    "formula": "subtotal + tax_amount - discount_amount = total",
    "tolerance": "0.01"
  }
}
```

### Severity Levels
| Severity | Meaning | Status Impact |
|----------|---------|---------------|
| `critical` | Data corruption risk | `invalid` |
| `error` | Financial inconsistency | `invalid` |
| `warning` | Potential issue | `review_required` |
| `info` | Informational | `valid` |

### Status Determination
```python
def determine_status(findings: list[Finding]) -> str:
    if any(f.severity == "critical" for f in findings):
        return "invalid"
    if any(f.severity == "error" for f in findings):
        return "invalid"
    if any(f.severity == "warning" for f in findings):
        return "review_required"
    return "valid"
```

---

## Validation Summary Output

```json
{
  "status": "review_required",
  "findings_count": 3,
  "severity_counts": {
    "critical": 0,
    "error": 1,
    "warning": 2,
    "info": 0
  },
  "findings": [
    {
      "rule_code": "invoice.total_matches_subtotal_plus_tax",
      "severity": "error",
      "message": "Total (150.00) != subtotal (125.00) + tax (12.50) = 137.50",
      "expected": "137.50",
      "actual": "150.00",
      "field_references": ["subtotal", "tax_amount", "total"]
    },
    {
      "rule_code": "invoice.line_items_sum_matches_subtotal",
      "severity": "warning",
      "message": "Line items sum (120.00) != subtotal (125.00)",
      "expected": "125.00",
      "actual": "120.00",
      "field_references": ["line_items", "subtotal"]
    },
    {
      "rule_code": "invoice.tax_matches_rate",
      "severity": "info",
      "message": "Tax rate 10% applied correctly",
      "field_references": ["tax_amount", "tax_rate", "subtotal"]
    }
  ]
}
```

---

## Running Validation

### API Endpoint
```
GET /api/v1/entitylink/entities/{document_id}/ocr/validation
```

### Direct Function Call
```python
from invoicetruth.truthocr.extraction.validation import run_validation_rules

findings = run_validation_rules(
    extraction_data=extraction.extraction_data,
    field_extractions=fields,
    schema_name=extraction.schema_name
)
```

---

## Extending Validation Rules

### Adding Custom Rules
```python
from invoicetruth.truthocr.extraction.validation import ValidationRule

CUSTOM_RULES = [
    ValidationRule(
        code="custom.our_business_rule",
        description="Custom business validation",
        severity="warning",
        validate_fn=lambda data, fields: check_custom_logic(data)
    )
]
```

### Rule Registration
```python
# In validation module
VALIDATION_RULES = {
    "invoice": [
        rule_total_matches,
        rule_tax_matches,
        rule_line_items_sum,
        # ... custom rules appended
    ],
    "purchase_order": [...],
}
```

---

## Tolerance & Rounding

### Monetary Precision
- All monetary values: Decimal string (exact)
- Comparisons: Exact decimal equality
- Tolerance: **0** (exact match required)

### Rounding Rules
| Operation | Rule |
|-----------|------|
| Tax calculation | Round half up, 2 decimals |
| Line totals | Round half up, 2 decimals |
| Subtotal | Sum of rounded line totals |
| Tax amount | Subtotal × rate, rounded |
| Total | Subtotal + tax - discount, rounded |

### Tolerance Configuration
```python
VALIDATION_TOLERANCE = Decimal("0.01")  # 1 cent

def amounts_match(expected: Decimal, actual: Decimal) -> bool:
    return abs(expected - actual) <= VALIDATION_TOLERANCE
```

---

## Validation in Pipeline

### Pipeline Stage: `validating`
```python
# backend/src/invoicetruth/truthocr/pipeline/stages.py

async def handle_validation_stage(job, session, extraction_id):
    extraction = get_extraction(extraction_id)
    fields = get_field_extractions(extraction_id)
    
    findings = run_validation_rules(
        extraction_data=extraction.extraction_data,
        field_extractions=fields,
        schema_name=extraction.schema_name
    )
    
    # Store findings
    for finding in findings:
        session.add(ValidationFinding(...))
    
    # Determine status
    extraction.status = determine_status(findings)
    
    # Enqueue review if needed
    if extraction.status == "review_required":
        enqueue_review_job(...)
```

---

## Testing Validation Rules

```python
# backend/tests/test_validation_rules.py

def test_invoice_total_validation():
    data = {
        "subtotal": "125.00",
        "tax_amount": "12.50",
        "total": "150.00",  # Wrong! Should be 137.50
        "line_items": [{"line_total": "125.00"}]
    }
    fields = create_mock_fields(data)
    
    findings = run_validation_rules(data, fields, "invoice_v1")
    
    errors = [f for f in findings if f["severity"] == "error"]
    assert len(errors) == 1
    assert errors[0]["rule_code"] == "invoice.total_matches_subtotal_plus_tax"
    assert errors[0]["expected"] == "137.50"
    assert errors[0]["actual"] == "150.00"

def test_line_items_sum():
    data = {
        "subtotal": "125.00",
        "line_items": [
            {"line_total": "100.00"},
            {"line_total": "20.00"}  # Sum = 120.00
        ]
    }
    # ... validation catches mismatch
```

---

## Integration with Review

### Validation → Review Flow
```
Validation Complete
        │
        ▼
Status = review_required
        │
        ▼
ExtractionReviewPage loads
        │
        ▼
Reviewer sees:
  - Validation summary (error/warning counts)
  - Each finding with expected/actual
  - Field-level actions (Correct/Confirm)
  - Line items with validation status
```

### Reviewer Actions on Validation
| Finding | Reviewer Action |
|---------|-----------------|
| Error (total mismatch) | Correct total field |
| Warning (line items) | Correct line item or subtotal |
| Info (tax rate OK) | Confirm |

---

## Performance

| Metric | Target |
|--------|--------|
| Validation latency | < 50ms per document |
| Rules evaluated | ~50 per document |
| Memory usage | < 10MB |

---

## Configuration

```python
# settings
validation_enabled: bool = True
validation_tolerance_cents: int = 1
strict_schema_validation: bool = True
allow_negative_amounts: bool = False
max_tax_rate_percent: Decimal = 100
```

---

## Future Rules (Planned)

| Rule | Description |
|------|-------------|
| `duplicate_invoice_detected` | Same supplier+number+date |
| `sequential_invoice_numbers` | Gap detection |
| `vendor_master_data_match` | Supplier master data |
| `po_matching` | Invoice ↔ PO three-way match |
| `grn_matching` | Invoice ↔ GRN ↔ PO three-way |
| `payment_terms_compliance` | Due date vs payment date |
| `early_payment_discount` | Discount calculation |
| `withholding_tax` | TDS/WHT compliance |