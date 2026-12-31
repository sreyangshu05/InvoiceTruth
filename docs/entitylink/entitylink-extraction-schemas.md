# EntityLink Extraction Schemas

## Overview

EntityLink uses versioned JSON Schema documents to define the structure of structured extractions for each document type. Schemas define field definitions, types, validation rules, and required fields.

## Schema Registry

```python
from invoicetruth.truthocr.extraction.schemas import get_schema, get_schema_for_document_type

# Get by schema name
schema = get_schema("invoice_v1")

# Get by document type
schema = get_schema_for_document_type("sales_invoice")
```

## Schema Catalog

### Invoice Schemas

#### invoice_v1 (Sales & Purchase Invoices)
```json
{
  "title": "invoice_v1",
  "version": "1.0.0",
  "description": "Schema for sales and purchase invoices",
  "type": "object",
  "required": [
    "invoice_number", "invoice_date", "supplier_name", 
    "customer_name", "currency", "line_items", "total"
  ],
  "properties": {
    "invoice_number": {"type": "string", "description": "Invoice identifier"},
    "invoice_date": {"type": "string", "format": "date"},
    "due_date": {"type": "string", "format": "date"},
    "supplier_name": {"type": "string"},
    "supplier_address": {"type": "string"},
    "supplier_tax_id": {"type": "string"},
    "supplier_registration_number": {"type": "string"},
    "customer_name": {"type": "string"},
    "customer_address": {"type": "string"},
    "customer_tax_id": {"type": "string"},
    "customer_registration_number": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {
      "type": "array",
      "items": {"$ref": "#/definitions/line_item"},
      "minItems": 1
    },
    "subtotal": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "tax_amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "discount_amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "total": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "amount_paid": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "balance_due": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "payment_terms": {"type": "string"},
    "purchase_order_reference": {"type": "string"},
    "contract_reference": {"type": "string"},
    "notes": {"type": "string"}
  },
  "definitions": {
    "line_item": {
      "type": "object",
      "properties": {
        "line_number": {"type": "integer", "minimum": 1},
        "description": {"type": "string"},
        "quantity": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "unit": {"type": "string"},
        "unit_price": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "discount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "tax_rate": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "tax_amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "line_total": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
        "product_code": {"type": "string"}
      },
      "required": ["description", "quantity", "unit_price", "line_total"]
    }
  }
}
```

#### credit_note_v1
```json
{
  "title": "credit_note_v1",
  "version": "1.0.0",
  "required": [
    "credit_note_number", "credit_note_date", "supplier_name",
    "customer_name", "currency", "line_items", "total"
  ],
  "properties": {
    "credit_note_number": {"type": "string"},
    "credit_note_date": {"type": "string", "format": "date"},
    "original_invoice_reference": {"type": "string"},
    "original_invoice_date": {"type": "string", "format": "date"},
    "supplier_name": {"type": "string"},
    "supplier_address": {"type": "string"},
    "supplier_tax_id": {"type": "string"},
    "customer_name": {"type": "string"},
    "customer_address": {"type": "string"},
    "customer_tax_id": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {"type": "array", "items": {"$ref": "#/definitions/line_item"}, "minItems": 1},
    "reason": {"type": "string"},
    "subtotal": {"type": "string"},
    "tax_amount": {"type": "string"},
    "total": {"type": "string"}
  }
}
```

#### debit_note_v1
```json
{
  "title": "debit_note_v1",
  "version": "1.0.0",
  "required": [
    "debit_note_number", "debit_note_date", "supplier_name",
    "customer_name", "currency", "line_items", "total"
  ],
  "properties": {
    "debit_note_number": {"type": "string"},
    "debit_note_date": {"type": "string", "format": "date"},
    "original_invoice_reference": {"type": "string"},
    "supplier_name": {"type": "string"},
    "supplier_address": {"type": "string"},
    "supplier_tax_id": {"type": "string"},
    "customer_name": {"type": "string"},
    "customer_address": {"type": "string"},
    "customer_tax_id": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {"type": "array", "items": {"$ref": "#/definitions/line_item"}, "minItems": 1},
    "reason": {"type": "string"},
    "subtotal": {"type": "string"},
    "tax_amount": {"type": "string"},
    "total": {"type": "string"}
  }
}
```

### Order Schemas

#### purchase_order_v1
```json
{
  "title": "purchase_order_v1",
  "version": "1.0.0",
  "required": [
    "po_number", "po_date", "supplier_name", "buyer_name",
    "currency", "line_items", "total"
  ],
  "properties": {
    "po_number": {"type": "string"},
    "po_date": {"type": "string", "format": "date"},
    "delivery_date": {"type": "string", "format": "date"},
    "supplier_name": {"type": "string"},
    "supplier_address": {"type": "string"},
    "supplier_tax_id": {"type": "string"},
    "buyer_name": {"type": "string"},
    "buyer_address": {"type": "string"},
    "buyer_tax_id": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "unit": {"type": "string"},
          "unit_price": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
          "line_total": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"}
        },
        "required": ["description", "quantity", "unit_price", "line_total"]
      },
      "minItems": 1
    },
    "subtotal": {"type": "string"},
    "tax_amount": {"type": "string"},
    "total": {"type": "string"},
    "payment_terms": {"type": "string"},
    "delivery_terms": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

#### sales_order_v1
```json
{
  "title": "sales_order_v1",
  "version": "1.0.0",
  "required": [
    "so_number", "so_date", "seller_name", "buyer_name",
    "currency", "line_items", "total"
  ],
  "properties": {
    "so_number": {"type": "string"},
    "so_date": {"type": "string", "format": "date"},
    "delivery_date": {"type": "string", "format": "date"},
    "seller_name": {"type": "string"},
    "seller_address": {"type": "string"},
    "seller_tax_id": {"type": "string"},
    "buyer_name": {"type": "string"},
    "buyer_address": {"type": "string"},
    "buyer_tax_id": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {"type": "array", "items": {"$ref": "#/definitions/line_item"}, "minItems": 1},
    "subtotal": {"type": "string"},
    "tax_amount": {"type": "string"},
    "total": {"type": "string"},
    "payment_terms": {"type": "string"},
    "delivery_terms": {"type": "string"},
    "customer_po_reference": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

### Delivery/Logistics Schemas

#### delivery_challan_v1
```json
{
  "title": "delivery_challan_v1",
  "version": "1.0.0",
  "required": [
    "challan_number", "challan_date", "sender_name",
    "receiver_name", "currency", "line_items"
  ],
  "properties": {
    "challan_number": {"type": "string"},
    "challan_date": {"type": "string", "format": "date"},
    "delivery_date": {"type": "string", "format": "date"},
    "sender_name": {"type": "string"},
    "sender_address": {"type": "string"},
    "sender_tax_id": {"type": "string"},
    "receiver_name": {"type": "string"},
    "receiver_address": {"type": "string"},
    "receiver_tax_id": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "unit": {"type": "string"},
          "unit_price": {"type": "string"},
          "line_total": {"type": "string"}
        },
        "required": ["description", "quantity"]
      },
      "minItems": 1
    },
    "vehicle_number": {"type": "string"},
    "driver_name": {"type": "string"},
    "lr_number": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

#### goods_receipt_v1
```json
{
  "title": "goods_receipt_v1",
  "version": "1.0.0",
  "required": [
    "grn_number", "grn_date", "po_reference",
    "supplier_name", "receiver_name", "currency", "line_items"
  ],
  "properties": {
    "grn_number": {"type": "string"},
    "grn_date": {"type": "string", "format": "date"},
    "po_reference": {"type": "string"},
    "supplier_name": {"type": "string"},
    "supplier_address": {"type": "string"},
    "receiver_name": {"type": "string"},
    "receiver_address": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "ordered_quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "received_quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "unit": {"type": "string"},
          "unit_price": {"type": "string"},
          "condition": {"type": "string", "enum": ["good", "damaged", "short", "wrong_item"]}
        },
        "required": ["description", "ordered_quantity", "received_quantity"]
      },
      "minItems": 1
    },
    "inspection_status": {"type": "string", "enum": ["pending", "passed", "failed", "partial"]},
    "notes": {"type": "string"}
  }
}
```

#### proof_of_delivery_v1
```json
{
  "title": "proof_of_delivery_v1",
  "version": "1.0.0",
  "required": [
    "pod_number", "pod_date", "delivery_date",
    "sender_name", "receiver_name", "items_delivered"
  ],
  "properties": {
    "pod_number": {"type": "string"},
    "pod_date": {"type": "string", "format": "date"},
    "delivery_date": {"type": "string", "format": "date"},
    "delivery_time": {"type": "string", "format": "time"},
    "sender_name": {"type": "string"},
    "receiver_name": {"type": "string"},
    "receiver_signature": {"type": "string"},
    "receiver_name_printed": {"type": "string"},
    "delivery_address": {"type": "string"},
    "items_delivered": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "unit": {"type": "string"},
          "condition": {"type": "string", "enum": ["good", "damaged", "missing"]}
        },
        "required": ["description", "quantity"]
      },
      "minItems": 1
    },
    "carrier": {"type": "string"},
    "tracking_number": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

### Financial Schemas

#### receipt_v1
```json
{
  "title": "receipt_v1",
  "version": "1.0.0",
  "required": [
    "receipt_number", "receipt_date", "payment_date",
    "payer_name", "payee_name", "currency", "amount", "payment_method"
  ],
  "properties": {
    "receipt_number": {"type": "string"},
    "receipt_date": {"type": "string", "format": "date"},
    "payment_date": {"type": "string", "format": "date"},
    "payer_name": {"type": "string"},
    "payer_address": {"type": "string"},
    "payee_name": {"type": "string"},
    "payee_address": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "payment_method": {"type": "string", "enum": ["cash", "check", "bank_transfer", "card", "digital_wallet", "other"]},
    "payment_reference": {"type": "string"},
    "purpose": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

#### bank_statement_v1
```json
{
  "title": "bank_statement_v1",
  "version": "1.0.0",
  "required": [
    "account_number", "account_name", "bank_name",
    "statement_period_start", "statement_period_end",
    "opening_balance", "closing_balance", "currency"
  ],
  "properties": {
    "account_number": {"type": "string"},
    "account_name": {"type": "string"},
    "bank_name": {"type": "string"},
    "statement_period_start": {"type": "string", "format": "date"},
    "statement_period_end": {"type": "string", "format": "date"},
    "opening_balance": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "closing_balance": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "transactions": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "date": {"type": "string", "format": "date"},
          "value_date": {"type": "string", "format": "date"},
          "description": {"type": "string"},
          "reference": {"type": "string"},
          "debit": {"type": "string"},
          "credit": {"type": "string"},
          "balance": {"type": "string"},
          "category": {"type": "string"}
        },
        "required": ["date", "description"]
      }
    },
    "notes": {"type": "string"}
  }
}
```

#### payment_confirmation_v1
```json
{
  "title": "payment_confirmation_v1",
  "version": "1.0.0",
  "required": [
    "confirmation_number", "confirmation_date", "payment_date",
    "payer_name", "payee_name", "amount", "currency", "payment_method", "status"
  ],
  "properties": {
    "confirmation_number": {"type": "string"},
    "confirmation_date": {"type": "string", "format": "date"},
    "payment_date": {"type": "string", "format": "date"},
    "payer_name": {"type": "string"},
    "payer_account": {"type": "string"},
    "payee_name": {"type": "string"},
    "payee_account": {"type": "string"},
    "amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "payment_method": {"type": "string", "enum": ["bank_transfer", "check", "card", "ach", "wire", "other"]},
    "reference": {"type": "string"},
    "status": {"type": "string", "enum": ["initiated", "processing", "completed", "failed", "reversed"]},
    "fees": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

### Other Schemas

#### expense_v1
```json
{
  "title": "expense_v1",
  "version": "1.0.0",
  "required": [
    "expense_report_number", "report_date", "employee_name",
    "employee_id", "department", "currency", "expenses", "total_amount"
  ],
  "properties": {
    "expense_report_number": {"type": "string"},
    "report_date": {"type": "string", "format": "date"},
    "employee_name": {"type": "string"},
    "employee_id": {"type": "string"},
    "department": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "expenses": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "date": {"type": "string", "format": "date"},
          "category": {"type": "string", "enum": ["travel", "meals", "lodging", "transport", "office_supplies", "software", "training", "other"]},
          "description": {"type": "string"},
          "amount": {"type": "string"},
          "tax_amount": {"type": "string"},
          "receipt_reference": {"type": "string"},
          "billable": {"type": "boolean"},
          "project_code": {"type": "string"}
        },
        "required": ["date", "category", "description", "amount"]
      }
    },
    "total_amount": {"type": "string"},
    "total_tax": {"type": "string"},
    "advance_amount": {"type": "string"},
    "reimbursement_amount": {"type": "string"},
    "approval_status": {"type": "string", "enum": ["draft", "submitted", "approved", "rejected", "paid"]},
    "approver": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

#### contract_v1
```json
{
  "title": "contract_v1",
  "version": "1.0.0",
  "required": [
    "contract_number", "contract_date", "effective_date",
    "expiration_date", "party_a_name", "party_b_name",
    "contract_type", "currency", "total_value"
  ],
  "properties": {
    "contract_number": {"type": "string"},
    "contract_date": {"type": "string", "format": "date"},
    "effective_date": {"type": "string", "format": "date"},
    "expiration_date": {"type": "string", "format": "date"},
    "party_a_name": {"type": "string"},
    "party_a_address": {"type": "string"},
    "party_a_tax_id": {"type": "string"},
    "party_b_name": {"type": "string"},
    "party_b_address": {"type": "string"},
    "party_b_tax_id": {"type": "string"},
    "contract_type": {"type": "string", "enum": ["service", "supply", "license", "employment", "nda", "partnership", "other"]},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "total_value": {"type": "string"},
    "payment_terms": {"type": "string"},
    "renewal_terms": {"type": "string"},
    "termination_terms": {"type": "string"},
    "governing_law": {"type": "string"},
    "notes": {"type": "string"}
  }
}
```

#### service_agreement_v1
```json
{
  "title": "service_agreement_v1",
  "version": "1.0.0",
  "required": [
    "agreement_number", "agreement_date", "effective_date",
    "expiration_date", "service_provider_name", "client_name",
    "service_description", "currency", "amount"
  ],
  "properties": {
    "agreement_number": {"type": "string"},
    "agreement_date": {"type": "string", "format": "date"},
    "effective_date": {"type": "string", "format": "date"},
    "expiration_date": {"type": "string", "format": "date"},
    "service_provider_name": {"type": "string"},
    "service_provider_address": {"type": "string"},
    "service_provider_tax_id": {"type": "string"},
    "client_name": {"type": "string"},
    "client_address": {"type": "string"},
    "client_tax_id": {"type": "string"},
    "service_description": {"type": "string"},
    "service_level": {"type": "string"},
    "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
    "fee_structure": {"type": "string", "enum": ["fixed", "hourly", "retainer", "milestone", "usage_based"]},
    "amount": {"type": "string"},
    "payment_schedule": {"type": "string"},
    "renewal_terms": {"type": "string"},
    "termination_notice_days": {"type": "integer", "minimum": 0},
    "notes": {"type": "string"}
  }
}
```

#### generic_v1 (fallback)
```json
{
  "title": "generic_v1",
  "version": "1.0.0",
  "required": ["document_type"],
  "properties": {
    "document_type": {"type": "string"},
    "raw_text_length": {"type": "integer"},
    "extracted_fields": {"type": "object"}
  }
}
```

---

## Document Type to Schema Mapping

```python
DOCUMENT_TYPE_TO_SCHEMA = {
    "sales_invoice": "invoice_v1",
    "purchase_invoice": "invoice_v1",
    "credit_note": "credit_note_v1",
    "debit_note": "debit_note_v1",
    "purchase_order": "purchase_order_v1",
    "sales_order": "sales_order_v1",
    "delivery_challan": "delivery_challan_v1",
    "goods_receipt_note": "goods_receipt_v1",
    "proof_of_delivery": "proof_of_delivery_v1",
    "receipt": "receipt_v1",
    "bank_statement": "bank_statement_v1",
    "payment_confirmation": "payment_confirmation_v1",
    "expense_document": "expense_v1",
    "contract": "contract_v1",
    "service_agreement": "service_agreement_v1",
    "other_business_document": "generic_v1",
    "unknown": "generic_v1",
}
```

---

## Schema Versioning

### Version Format
`MAJOR.MINOR.PATCH` (SemVer)
- **MAJOR**: Breaking changes (field removal, type change)
- **MINOR**: New optional fields, relaxed constraints
- **PATCH**: Bug fixes, documentation

### Versioning Policy
- Schemas are immutable once published
- New versions created for any change
- Consumers specify exact version in extraction requests
- Backward compatibility maintained within MAJOR version

### Deprecation Policy
1. Announce deprecation 6 months in advance
2. Support old version for 12 months after deprecation
3. Provide migration guide
4. Automated migration script where possible

---

## Schema Loading

```python
from invoicetruth.truthocr.extraction.schemas import get_schema, get_extraction_schema

# Get schema by name (returns copy)
schema = get_schema("invoice_v1")

# Get schema for extraction request (includes metadata)
schema = get_extraction_schema("invoice_v1")

# List all available schemas
from invoicetruth.truthocr.extraction.schemas import list_schemas
schemas = list_schemas()
# Returns: [{"name": "invoice_v1", "title": "...", "version": "1.0.0"}, ...]
```

---

## Custom Schemas

### Adding Organization-Specific Schemas
```python
# 1. Create schema file
# 2. Register in SCHEMA_REGISTRY
# 3. Add to DOCUMENT_TYPE_TO_SCHEMA mapping
# 4. Add validation rules if needed

CUSTOM_SCHEMA = create_schema(
    title="custom_invoice_v1",
    version="1.0.0",
    description="Custom invoice for Acme Corp",
    properties={
        **INVOICE_SCHEMA_V1["properties"],
        "custom_field": {"type": "string", "description": "Acme-specific field"}
    },
    required=INVOICE_SCHEMA_V1["required"] + ["custom_field"]
)
```

### Schema Validation
```python
from invoicetruth.truthocr.extraction.schemas import validate_extraction_data

errors = validate_extraction_data("invoice_v1", extraction_data)
if errors:
    raise ValidationError(errors)
```

---

## Schema Evolution Guidelines

### Adding Fields
1. Add as optional (not in `required`)
2. Provide default or nullable
3. Increment MINOR version

### Removing Fields
1. Mark deprecated in current version
2. Remove in next MAJOR version
3. Provide migration path

### Changing Types
1. Only compatible changes in MINOR (e.g., string → number with validation)
2. Breaking changes require MAJOR version

### Adding Constraints
1. Tighten validation in MINOR (e.g., add pattern)
2. Loosen validation requires MAJOR

---

## Testing Schemas

```python
# Test schema validity
def test_schema_valid():
    schema = get_schema("invoice_v1")
    import jsonschema
    jsonschema.Draft202012Validator.check_schema(schema)

# Test extraction validation
def test_invoice_validation():
    valid_data = {"invoice_number": "INV-001", "invoice_date": "2026-01-15", ...}
    errors = validate_extraction_data("invoice_v1", valid_data)
    assert errors == []

    invalid_data = {"invoice_number": "INV-001"}  # missing required
    errors = validate_extraction_data("invoice_v1", invalid_data)
    assert len(errors) > 0
```