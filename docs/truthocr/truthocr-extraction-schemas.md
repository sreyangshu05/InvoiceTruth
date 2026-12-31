# TruthOCR Extraction Schemas

**Version:** 1.0  
**Date:** 2026-12-04  
**Status:** Partial; schemas exist, but no extraction provider is implemented or configured.

---

## 1. Overview

This document describes the structured extraction schemas used by TruthOCR for financial document processing. Each schema is a JSON Schema (Draft 2020-12) with versioning support.

---

## 2. Schema Registry

### 1.1 Registered Schemas

| Schema Name | Version | Document Types | Description |
|-------------|---------|----------------|-------------|
| `invoice_v1` | 1.0.0 | sales_invoice, purchase_invoice | Full invoice extraction |
| `credit_note_v1` | 1.0.0 | credit_note | Credit note extraction |
| `debit_note_v1` | 1.0.0 | debit_note | Debit note extraction |
| `purchase_order_v1` | 1.0.0 | purchase_order | Purchase order extraction |
| `sales_order_v1` | 1.0.0 | sales_order | Sales order extraction |
| `delivery_challan_v1` | 1.0.0 | delivery_challan | Delivery challan |
| `goods_receipt_v1` | 1.0.0 | goods_receipt_note | Goods receipt |
| `proof_of_delivery_v1` | 1.0.0 | proof_of_delivery | Delivery proof |
| `receipt_v1` | 1.0.0 | receipt | Payment receipt |
| `bank_statement_v1` | 1.0.0 | bank_statement | Bank statement |
| `payment_confirmation_v1` | 1.0.0 | payment_confirmation | Payment confirmation |
| `expense_v1` | 1.0.0 | expense_document | Expense report |
| `contract_v1` | 1.0.0 | contract | Contract agreement |
| `service_agreement_v1` | 1.0.0 | service_agreement | Service agreement |
| `generic_v1` | 1.0.0 | other_business_document, unknown | Fallback schema |

---

## 2. Schema Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Versioned** | Each schema has semantic version (semver) |
| **Decimal-safe money** | All monetary fields use string pattern `^-?\d+(\.\d+)?$` |
| **ISO Standards** | Dates (ISO 8601), Currencies (ISO 4217), Countries (ISO 3166) |
| **No Fabrication** | Only extractable fields; optional fields truly optional |
| **Type-Specific** | Each document type has purpose-built schema |
| **Line Items as Arrays** | Structured line items with full field set |
| **Validation Ready** | JSON Schema + custom validation rules |

---

## 3. Core Field Definitions

### 2.1 Money Field
```json
{
  "type": "string",
  "pattern": "^-?\\d+(\\.\\d+)?$",
  "description": "Monetary amount as decimal string (e.g., '1234.56')"
}
```

### 2.2 Date Field
```json
{
  "type": "string",
  "format": "date",
  "description": "ISO 8601 date (YYYY-MM-DD)"
}
```

### 2.3 Currency Field
```json
{
  "type": "string",
  "pattern": "^[A-Z]{3}$",
  "description": "ISO 4217 currency code (e.g., USD, EUR)"
}
```

### 2.4 Line Item Schema
```json
{
  "type": "object",
  "properties": {
    "description": {"type": "string", "description": "Line item description"},
    "quantity": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Quantity as decimal string"},
    "unit": {"type": "string", "description": "Unit of measure (e.g., hours, pieces, kg)"},
    "unit_price": {"$ref": "#/$defs/money"},
    "discount": {"$ref": "#/$defs/money"},
    "tax_rate": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Tax rate as decimal (e.g., '0.085' for 8.5%)"},
    "tax_amount": {"$ref": "#/$defs/money"},
    "line_total": {"$ref": "#/$defs/money"},
    "product_code": {"type": "string", "description": "Product/service code"},
    "line_number": {"type": "integer", "minimum": 1, "description": "Line sequence number"}
  },
  "required": ["description", "quantity", "unit_price", "line_total"],
  "additionalProperties": false
}
```

---

## 3. Schema Definitions

### 3.1 Invoice Schema (`invoice_v1`)

Used for: `sales_invoice`, `purchase_invoice`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "invoice_v1",
  "version": "1.0.0",
  "description": "Schema for sales and purchase invoices",
  "type": "object",
  "properties": {
    "document_type": {"type": "string"},
    "extraction_confidence": {"type": "number", "minimum": 0, "maximum": 1},
    "invoice_number": {"type": "string"},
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
      "items": { "$ref": "#/$defs/line_item" },
      "minItems": 1
    },
    "subtotal": {"$ref": "#/$defs/money"},
    "tax_amount": {"$ref": "#/$defs/money"},
    "discount_amount": {"$ref": "#/$defs/money"},
    "total": {"$ref": "#/$defs/money"},
    "amount_paid": {"$ref": "#/$defs/money"},
    "balance_due": {"$ref": "#/$defs/money"},
    "payment_terms": {"type": "string"},
    "purchase_order_reference": {"type": "string"},
    "contract_reference": {"type": "string"},
    "notes": {"type": "string"}
  },
  "required": [
    "invoice_number", "invoice_date", "supplier_name", 
    "customer_name", "currency", "line_items", "total"
  ],
  "additionalProperties": false
}
```

---

### 3.2 Credit Note (`credit_note_v1`)

```json
{
  "title": "credit_note_v1",
  "version": "1.0.0",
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
    "currency": {"$ref": "#/$defs/currency"},
    "line_items": {"type": "array", "items": {"$ref": "#/$defs/line_item"}, "minItems": 1},
    "reason": {"type": "string"},
    "subtotal": {"$ref": "#/$defs/money"},
    "tax_amount": {"$ref": "#/$defs/money"},
    "total": {"$ref": "#/$defs/money"},
    "notes": {"type": "string"}
  },
  "required": ["credit_note_number", "credit_note_date", "original_invoice_reference", "supplier_name", "customer_name", "currency", "line_items", "total"]
}
```

---

### 3.3 Purchase Order (`purchase_order_v1`)

```json
{
  "title": "purchase_order_v1",
  "version": "1.0.0",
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
    "currency": {"$ref": "#/$defs/currency"},
    "line_items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "description": {"type": "string"},
          "quantity": {"type": "string", "pattern": "^\\d+(\\.\\d+)?$"},
          "unit": {"type": "string"},
          "unit_price": {"$ref": "#/$defs/money"},
          "line_total": {"$ref": "#/$defs/money"}
        },
        "required": ["description", "quantity", "unit_price", "line_total"]
      },
      "minItems": 1
    },
    "subtotal": {"$ref": "#/$defs/money"},
    "tax_amount": {"$ref": "#/$defs/money"},
    "total": {"$ref": "#/$defs/money"},
    "payment_terms": {"type": "string"},
    "delivery_terms": {"type": "string"},
    "notes": {"type": "string"}
  },
  "required": ["po_number", "po_date", "supplier_name", "buyer_name", "currency", "line_items", "total"]
}
```

---

### 3.4 Receipt (`receipt_v1`)

```json
{
  "title": "receipt_v1",
  "version": "1.0.0",
  "properties": {
    "receipt_number": {"type": "string"},
    "receipt_date": {"type": "string", "format": "date"},
    "payment_date": {"type": "string", "format": "date"},
    "payer_name": {"type": "string"},
    "payer_address": {"type": "string"},
    "payee_name": {"type": "string"},
    "payee_address": {"type": "string"},
    "currency": {"$ref": "#/$defs/currency"},
    "amount": {"$ref": "#/$defs/money"},
    "payment_method": {"type": "string", "enum": ["cash", "check", "bank_transfer", "card", "digital_wallet", "other"]},
    "payment_reference": {"type": "string"},
    "purpose": {"type": "string"},
    "notes": {"type": "string"}
  },
  "required": ["receipt_number", "receipt_date", "payer_name", "payee_name", "currency", "amount", "payment_method"]
}
```

---

### 3.5 Bank Statement (`bank_statement_v1`)

```json
{
  "title": "bank_statement_v1",
  "version": "1.0.0",
  "properties": {
    "account_number": {"type": "string"},
    "account_name": {"type": "string"},
    "bank_name": {"type": "string"},
    "statement_period_start": {"type": "string", "format": "date"},
    "statement_period_end": {"type": "string", "format": "date"},
    "opening_balance": {"$ref": "#/$defs/money"},
    "closing_balance": {"$ref": "#/$defs/money"},
    "currency": {"$ref": "#/$defs/currency"},
    "transactions": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "date": {"type": "string", "format": "date"},
          "value_date": {"type": "string", "format": "date"},
          "description": {"type": "string"},
          "reference": {"type": "string"},
          "debit": {"$ref": "#/$defs/money"},
          "credit": {"$ref": "#/$defs/money"},
          "balance": {"$ref": "#/$defs/money"},
          "category": {"type": "string"}
        },
        "required": ["date", "description"]
      }
    }
  },
  "required": ["account_number", "bank_name", "statement_period_start", "statement_period_end", "opening_balance", "closing_balance", "currency"]
}
```

---

### 3.6 Payment Confirmation (`payment_confirmation_v1`)

```json
{
  "title": "payment_confirmation_v1",
  "version": "1.0.0",
  "properties": {
    "confirmation_number": {"type": "string"},
    "confirmation_date": {"type": "string", "format": "date"},
    "payment_date": {"type": "string", "format": "date"},
    "payer_name": {"type": "string"},
    "payer_account": {"type": "string"},
    "payee_name": {"type": "string"},
    "payee_account": {"type": "string"},
    "amount": {"$ref": "#/$defs/money"},
    "currency": {"$ref": "#/$defs/currency"},
    "payment_method": {"type": "string", "enum": ["bank_transfer", "check", "card", "ach", "wire", "other"]},
    "reference": {"type": "string"},
    "status": {"type": "string", "enum": ["initiated", "processing", "completed", "failed", "reversed"]},
    "fees": {"$ref": "#/$defs/money"},
    "notes": {"type": "string"}
  },
  "required": ["confirmation_number", "confirmation_date", "payer_name", "payee_name", "amount", "currency", "payment_method", "status"]
}
```

---

### 3.7 Expense Document (`expense_v1`)

```json
{
  "title": "expense_v1",
  "version": "1.0.0",
  "properties": {
    "expense_report_number": {"type": "string"},
    "report_date": {"type": "string", "format": "date"},
    "employee_name": {"type": "string"},
    "employee_id": {"type": "string"},
    "department": {"type": "string"},
    "currency": {"$ref": "#/$defs/currency"},
    "expenses": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "date": {"type": "string", "format": "date"},
          "category": {"type": "string", "enum": ["travel", "meals", "lodging", "transport", "office_supplies", "software", "training", "other"]},
          "description": {"type": "string"},
          "amount": {"$ref": "#/$defs/money"},
          "tax_amount": {"$ref": "#/$defs/money"},
          "receipt_reference": {"type": "string"},
          "billable": {"type": "boolean"},
          "project_code": {"type": "string"}
        },
        "required": ["date", "category", "description", "amount"]
      }
    },
    "total_amount": {"$ref": "#/$defs/money"},
    "total_tax": {"$ref": "#/$defs/money"},
    "advance_amount": {"$ref": "#/$defs/money"},
    "reimbursement_amount": {"$ref": "#/$defs/money"},
    "approval_status": {"type": "string", "enum": ["draft", "submitted", "approved", "rejected", "paid"]},
    "approver": {"type": "string"},
    "notes": {"type": "string"}
  },
  "required": ["expense_report_number", "report_date", "employee_name", "currency", "expenses", "total_amount"]
}
```

---

### 3.8 Contract (`contract_v1`)

```json
{
  "title": "contract_v1",
  "version": "1.0.0",
  "properties": {
    "contract_number": {"type": "string"},
    "contract_date": {"type": "string", "format": "date"},
    "effective_date": {"type": "string", "format": "date"},
    "expiration_date": {"type": "string", "format": "date"},
    "party_a_name": {"type": "string"},
    "party_a_address": {"type": "string"},
    "party_a_tax_id": {"$ref": "#/$defs/tax_id"},
    "party_b_name": {"type": "string"},
    "party_b_address": {"type": "string"},
    "party_b_tax_id": {"$ref": "#/$defs/tax_id"},
    "contract_type": {"type": "string", "enum": ["service", "supply", "license", "employment", "nda", "partnership", "other"]},
    "currency": {"$ref": "#/$defs/currency"},
    "total_value": {"$ref": "#/$defs/money"},
    "payment_terms": {"type": "string"},
    "renewal_terms": {"type": "string"},
    "termination_terms": {"type": "string"},
    "governing_law": {"type": "string"},
    "notes": {"type": "string"}
  },
  "required": ["contract_number", "contract_date", "party_a_name", "party_b_name", "contract_type"]
}
```

---

### 3.9 Service Agreement (`service_agreement_v1`)

```json
{
  "title": "service_agreement_v1",
  "version": "1.0.0",
  "properties": {
    "agreement_number": {"type": "string"},
    "agreement_date": {"type": "string", "format": "date"},
    "effective_date": {"type": "string", "format": "date"},
    "expiration_date": {"type": "string", "format": "date"},
    "service_provider_name": {"type": "string"},
    "service_provider_address": {"type": "string"},
    "service_provider_tax_id": {"$ref": "#/$defs/tax_id"},
    "client_name": {"type": "string"},
    "client_address": {"type": "string"},
    "client_tax_id": {"$ref": "#/$defs/tax_id"},
    "service_description": {"type": "string"},
    "service_level": {"type": "string"},
    "currency": {"$ref": "#/$defs/currency"},
    "fee_structure": {"type": "string", "enum": ["fixed", "hourly", "retainer", "milestone", "usage_based"]},
    "amount": {"$ref": "#/$defs/money"},
    "payment_schedule": {"type": "string"},
    "renewal_terms": {"type": "string"},
    "termination_notice_days": {"type": "integer", "minimum": 0},
    "notes": {"type": "string"}
  },
  "required": ["agreement_number", "agreement_date", "service_provider_name", "client_name", "service_description", "currency", "amount"]
}
```

---

### 3.10 Generic/Other (`generic_v1`)

```json
{
  "title": "generic_v1",
  "version": "1.0.0",
  "description": "Generic schema for unclassified documents",
  "properties": {
    "document_type": {"type": "string"},
    "raw_text_length": {"type": "integer"},
    "extracted_fields": {"type": "object", "description": "Any extracted key-value pairs"}
  },
  "required": ["document_type"]
}
```

---

## 2. Schema Registry

### 2.1 Schema Registry Access

```python
from invoicetruth.truthocr.extraction import (
    get_schema,
    get_schema_for_document_type,
    list_schemas,
    validate_extraction_data,
)

# By schema name
schema = get_schema("invoice_v1")

# By document type
schema = get_schema_for_document_type("sales_invoice")

# List all
schemas = list_schemas()
# [{"name": "invoice_v1", "title": "invoice_v1", "version": "1.0.0"}, ...]

# Validate
errors = validate_extraction_data("invoice_v1", extracted_data)
```

### 2.2 Document Type → Schema Mapping

| Document Type | Schema |
|---------------|--------|
| `sales_invoice` | `invoice_v1` |
| `purchase_invoice` | `invoice_v1` |
| `credit_note` | `credit_note_v1` |
| `debit_note` | `debit_note_v1` |
| `purchase_order` | `purchase_order_v1` |
| `sales_order` | `sales_order_v1` |
| `delivery_challan` | `delivery_challan_v1` |
| `goods_receipt_note` | `goods_receipt_v1` |
| `proof_of_delivery` | `proof_of_delivery_v1` |
| `receipt` | `receipt_v1` |
| `bank_statement` | `bank_statement_v1` |
| `payment_confirmation` | `payment_confirmation_v1` |
| `expense_document` | `expense_v1` |
| `contract` | `contract_v1` |
| `service_agreement` | `service_agreement_v1` |
| `other_business_document` | `generic_v1` |
| `unknown` | `generic_v1` |

---

## 3. Validation

### 3.1 JSON Schema Validation

```python
errors = validate_extraction_data("invoice_v1", extracted_data)
# Returns [] if valid, or list of error strings
# Errors include JSON Schema validation + custom rules
```

### 3.2 Custom Validation Rules (Beyond JSON Schema)

| Rule Code | Description |
|-----------|-------------|
| `invoice.total_matches_subtotal_plus_tax` | `total == subtotal + tax_amount` |
| `invoice.line_items_sum_to_subtotal` | Σ line_total == subtotal |
| `invoice.line_item_N.quantity_times_unit_price` | qty × unit_price ≈ line_total |
| `invoice.due_date_after_invoice_date` | due_date ≥ invoice_date |
| `invoice.invoice_date_not_future` | invoice_date ≤ today |
| `invoice.currency_format` | Valid ISO 4217 code |
| `credit_note.negative_total` | total ≤ 0 |
| `credit_note.original_invoice_reference` | Required reference |

---

## 3. Field Types Reference

| Type | JSON Schema | Normalized Format |
|------|-------------|-------------------|
| Money | `{"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"}` | Decimal string (e.g., "1234.56") |
| Date | `{"type": "string", "format": "date"}` | YYYY-MM-DD |
| Currency | `{"type": "string", "pattern": "^[A-Z]{3}$"}` | ISO 4217 (USD, EUR) |
| Tax ID | `{"type": "string"}` | Country-specific format |
| Quantity | `{"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"}` | Decimal string |
| Percentage | `{"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"}` | Decimal (0.085 = 8.5%) |

---

## 4. Versioning Policy

| Change Type | Version Bump | Example |
|-------------|--------------|---------|
| Add optional field | PATCH | 1.0.0 → 1.0.1 |
| Add required field | MINOR | 1.0.0 → 1.1.0 |
| Remove field | MAJOR | 1.0.0 → 2.0.0 |
| Change field type | MAJOR | 1.0.0 → 2.0.0 |
| Change validation rule | MINOR | 1.0.0 → 1.1.0 |

---

## 4. Schema Access

```python
from invoicetruth.truthocr.extraction import (
    get_schema,
    get_schema_for_document_type,
    list_schemas,
    validate_extraction_data,
)

# By name
schema = get_schema("invoice_v1")

# By document type
schema = get_schema_for_document_type("sales_invoice")

# List all
schemas = list_schemas()

# Validate
errors = validate_extraction_data("invoice_v1", extracted_data)
# [] if valid, ["field: error message"] if invalid
```

---

*Extraction Schemas document version 1.0 — TruthOCR Phase 07 Complete*
