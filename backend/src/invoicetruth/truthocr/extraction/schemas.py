"""TruthOCR financial extraction schemas.

P07-015 — Financial Extraction Schema & Document-Type Contracts

STATUS: Implemented against the existing backend foundation.

Defines versioned extraction schemas for supported financial document types.
Each schema is a JSON Schema with field definitions, types, and validation rules.

For invoices, fields include:
- Invoice number, date, due date
- Supplier/customer info (name, address, tax ID)
- Currency, line items, totals
- Payment terms, PO reference

Other document types have appropriate type-specific schemas.
"""

from __future__ import annotations

from typing import Any

# Base field definitions shared across schemas
COMMON_FIELDS = {
    "document_type": {"type": "string", "description": "Document type identifier"},
    "extraction_confidence": {
        "type": "number",
        "minimum": 0,
        "maximum": 1,
        "description": "Overall extraction confidence",
    },
}

# Money amount field (decimal string)
MONEY_FIELD = {
    "type": "string",
    "pattern": r"^-?\d+(\.\d+)?$",
    "description": "Monetary amount as decimal string (e.g., '1234.56')",
}

# ISO date field
DATE_FIELD = {
    "type": "string",
    "format": "date",
    "description": "Date in ISO 8601 format (YYYY-MM-DD)",
}

# ISO currency code
CURRENCY_FIELD = {
    "type": "string",
    "pattern": r"^[A-Z]{3}$",
    "description": "ISO 4217 currency code (e.g., USD, EUR)",
}

# Tax ID field
TAX_ID_FIELD = {
    "type": "string",
    "description": "Tax identification number",
}

# Address field
ADDRESS_FIELD = {
    "type": "string",
    "description": "Full address as single string",
}

# Line item schema
LINE_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string", "description": "Line item description"},
        "quantity": {
            "type": "string",
            "pattern": r"^-?\d+(\.\d+)?$",
            "description": "Quantity as decimal string",
        },
        "unit": {"type": "string", "description": "Unit of measure (e.g., hours, pieces, kg)"},
        "unit_price": MONEY_FIELD,
        "discount": MONEY_FIELD,
        "tax_rate": {
            "type": "string",
            "pattern": r"^-?\d+(\.\d+)?$",
            "description": "Tax rate as decimal (e.g., '0.085' for 8.5%)",
        },
        "tax_amount": MONEY_FIELD,
        "line_total": MONEY_FIELD,
        "product_code": {"type": "string", "description": "Product/service code"},
        "line_number": {"type": "integer", "minimum": 1, "description": "Line sequence number"},
    },
    "required": ["description", "quantity", "unit_price", "line_total"],
    "additionalProperties": False,
}


def create_schema(
    title: str,
    version: str,
    properties: dict[str, Any],
    required: list[str],
    description: str = "",
) -> dict[str, Any]:
    """Create a JSON Schema document."""
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "version": version,
        "description": description,
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


# =============================================================================
# INVOICE SCHEMA (used for sales_invoice and purchase_invoice)
# =============================================================================

INVOICE_SCHEMA_V1 = create_schema(
    title="invoice_v1",
    version="1.0.0",
    description="Schema for sales and purchase invoices",
    properties={
        **COMMON_FIELDS,
        "invoice_number": {"type": "string", "description": "Invoice identifier"},
        "invoice_date": DATE_FIELD,
        "due_date": DATE_FIELD,
        "supplier_name": {"type": "string", "description": "Supplier/vendor name"},
        "supplier_address": ADDRESS_FIELD,
        "supplier_tax_id": TAX_ID_FIELD,
        "supplier_registration_number": {
            "type": "string",
            "description": "Supplier business registration number",
        },
        "customer_name": {"type": "string", "description": "Customer/buyer name"},
        "customer_address": ADDRESS_FIELD,
        "customer_tax_id": TAX_ID_FIELD,
        "customer_registration_number": {
            "type": "string",
            "description": "Customer business registration number",
        },
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": LINE_ITEM_SCHEMA,
            "minItems": 1,
            "description": "Invoice line items",
        },
        "subtotal": MONEY_FIELD,
        "tax_amount": MONEY_FIELD,
        "discount_amount": MONEY_FIELD,
        "total": MONEY_FIELD,
        "amount_paid": MONEY_FIELD,
        "balance_due": MONEY_FIELD,
        "payment_terms": {
            "type": "string",
            "description": "Payment terms (e.g., Net 30, 2/10 Net 30)",
        },
        "purchase_order_reference": {"type": "string", "description": "Associated PO number"},
        "contract_reference": {"type": "string", "description": "Associated contract number"},
        "notes": {"type": "string", "description": "Additional notes"},
    },
    required=[
        "invoice_number",
        "invoice_date",
        "supplier_name",
        "customer_name",
        "currency",
        "line_items",
        "total",
    ],
)

# =============================================================================
# CREDIT NOTE SCHEMA
# =============================================================================

CREDIT_NOTE_SCHEMA_V1 = create_schema(
    title="credit_note_v1",
    version="1.0.0",
    description="Schema for credit notes (reducing amount owed)",
    properties={
        **COMMON_FIELDS,
        "credit_note_number": {"type": "string", "description": "Credit note identifier"},
        "credit_note_date": DATE_FIELD,
        "original_invoice_reference": {
            "type": "string",
            "description": "Reference to original invoice",
        },
        "original_invoice_date": DATE_FIELD,
        "supplier_name": {"type": "string"},
        "supplier_address": ADDRESS_FIELD,
        "supplier_tax_id": TAX_ID_FIELD,
        "customer_name": {"type": "string"},
        "customer_address": ADDRESS_FIELD,
        "customer_tax_id": TAX_ID_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": LINE_ITEM_SCHEMA,
            "minItems": 1,
        },
        "reason": {
            "type": "string",
            "description": "Reason for credit (return, discount, error correction)",
        },
        "subtotal": MONEY_FIELD,
        "tax_amount": MONEY_FIELD,
        "total": MONEY_FIELD,
        "notes": {"type": "string"},
    },
    required=[
        "credit_note_number",
        "credit_note_date",
        "original_invoice_reference",
        "supplier_name",
        "customer_name",
        "currency",
        "line_items",
        "total",
    ],
)

# =============================================================================
# DEBIT NOTE SCHEMA
# =============================================================================

DEBIT_NOTE_SCHEMA_V1 = create_schema(
    title="debit_note_v1",
    version="1.0.0",
    description="Schema for debit notes (increasing amount owed)",
    properties={
        **COMMON_FIELDS,
        "debit_note_number": {"type": "string"},
        "debit_note_date": DATE_FIELD,
        "original_invoice_reference": {"type": "string"},
        "supplier_name": {"type": "string"},
        "supplier_address": ADDRESS_FIELD,
        "supplier_tax_id": TAX_ID_FIELD,
        "customer_name": {"type": "string"},
        "customer_address": ADDRESS_FIELD,
        "customer_tax_id": TAX_ID_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": LINE_ITEM_SCHEMA,
            "minItems": 1,
        },
        "reason": {
            "type": "string",
            "description": "Reason for debit (additional charges, correction)",
        },
        "subtotal": MONEY_FIELD,
        "tax_amount": MONEY_FIELD,
        "total": MONEY_FIELD,
        "notes": {"type": "string"},
    },
    required=[
        "debit_note_number",
        "debit_note_date",
        "original_invoice_reference",
        "supplier_name",
        "customer_name",
        "currency",
        "line_items",
        "total",
    ],
)

# =============================================================================
# PURCHASE ORDER SCHEMA
# =============================================================================

PURCHASE_ORDER_SCHEMA_V1 = create_schema(
    title="purchase_order_v1",
    version="1.0.0",
    description="Schema for purchase orders",
    properties={
        **COMMON_FIELDS,
        "po_number": {"type": "string", "description": "Purchase order number"},
        "po_date": DATE_FIELD,
        "delivery_date": DATE_FIELD,
        "supplier_name": {"type": "string"},
        "supplier_address": ADDRESS_FIELD,
        "supplier_tax_id": TAX_ID_FIELD,
        "buyer_name": {"type": "string"},
        "buyer_address": ADDRESS_FIELD,
        "buyer_tax_id": TAX_ID_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    **LINE_ITEM_SCHEMA["properties"],
                    "product_code": {"type": "string"},
                    "description": {"type": "string"},
                    "quantity": {"type": "string", "pattern": r"^\d+(\.\d+)?$"},
                    "unit": {"type": "string"},
                    "unit_price": MONEY_FIELD,
                    "line_total": MONEY_FIELD,
                },
                "required": ["description", "quantity", "unit_price", "line_total"],
            },
            "minItems": 1,
        },
        "subtotal": MONEY_FIELD,
        "tax_amount": MONEY_FIELD,
        "total": MONEY_FIELD,
        "payment_terms": {"type": "string"},
        "delivery_terms": {"type": "string", "description": "Incoterms, delivery instructions"},
        "notes": {"type": "string"},
    },
    required=[
        "po_number",
        "po_date",
        "supplier_name",
        "buyer_name",
        "currency",
        "line_items",
        "total",
    ],
)

# =============================================================================
# SALES ORDER SCHEMA
# =============================================================================

SALES_ORDER_SCHEMA_V1 = create_schema(
    title="sales_order_v1",
    version="1.0.0",
    description="Schema for sales orders",
    properties={
        **COMMON_FIELDS,
        "so_number": {"type": "string", "description": "Sales order number"},
        "so_date": DATE_FIELD,
        "delivery_date": DATE_FIELD,
        "seller_name": {"type": "string"},
        "seller_address": ADDRESS_FIELD,
        "seller_tax_id": TAX_ID_FIELD,
        "buyer_name": {"type": "string"},
        "buyer_address": ADDRESS_FIELD,
        "buyer_tax_id": TAX_ID_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": LINE_ITEM_SCHEMA,
            "minItems": 1,
        },
        "subtotal": MONEY_FIELD,
        "tax_amount": MONEY_FIELD,
        "total": MONEY_FIELD,
        "payment_terms": {"type": "string"},
        "delivery_terms": {"type": "string"},
        "customer_po_reference": {"type": "string", "description": "Customer's PO number"},
        "notes": {"type": "string"},
    },
    required=[
        "so_number",
        "so_date",
        "seller_name",
        "buyer_name",
        "currency",
        "line_items",
        "total",
    ],
)

# =============================================================================
# DELIVERY CHALLAN SCHEMA
# =============================================================================

DELIVERY_CHALLAN_SCHEMA_V1 = create_schema(
    title="delivery_challan_v1",
    version="1.0.0",
    description="Schema for delivery challans (goods dispatch without invoice)",
    properties={
        **COMMON_FIELDS,
        "challan_number": {"type": "string"},
        "challan_date": DATE_FIELD,
        "delivery_date": DATE_FIELD,
        "sender_name": {"type": "string"},
        "sender_address": ADDRESS_FIELD,
        "sender_tax_id": TAX_ID_FIELD,
        "receiver_name": {"type": "string"},
        "receiver_address": ADDRESS_FIELD,
        "receiver_tax_id": TAX_ID_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "quantity": {"type": "string", "pattern": r"^\d+(\.\d+)?$"},
                    "unit": {"type": "string"},
                    "unit_price": MONEY_FIELD,
                    "line_total": MONEY_FIELD,
                },
                "required": ["description", "quantity"],
            },
            "minItems": 1,
        },
        "vehicle_number": {"type": "string", "description": "Transport vehicle number"},
        "driver_name": {"type": "string"},
        "lr_number": {"type": "string", "description": "Lorry receipt number"},
        "notes": {"type": "string"},
    },
    required=[
        "challan_number",
        "challan_date",
        "sender_name",
        "receiver_name",
        "line_items",
    ],
)

# =============================================================================
# GOODS RECEIPT NOTE SCHEMA
# =============================================================================

GOODS_RECEIPT_SCHEMA_V1 = create_schema(
    title="goods_receipt_v1",
    version="1.0.0",
    description="Schema for goods receipt notes (acknowledgment of goods received)",
    properties={
        **COMMON_FIELDS,
        "grn_number": {"type": "string"},
        "grn_date": DATE_FIELD,
        "po_reference": {"type": "string"},
        "supplier_name": {"type": "string"},
        "supplier_address": ADDRESS_FIELD,
        "receiver_name": {"type": "string"},
        "receiver_address": ADDRESS_FIELD,
        "currency": CURRENCY_FIELD,
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "ordered_quantity": {"type": "string", "pattern": r"^\d+(\.\d+)?$"},
                    "received_quantity": {"type": "string", "pattern": r"^\d+(\.\d+)?$"},
                    "unit": {"type": "string"},
                    "unit_price": MONEY_FIELD,
                    "condition": {
                        "type": "string",
                        "enum": ["good", "damaged", "short", "wrong_item"],
                    },
                },
                "required": ["description", "ordered_quantity", "received_quantity"],
            },
            "minItems": 1,
        },
        "inspection_status": {"type": "string", "enum": ["pending", "passed", "failed", "partial"]},
        "notes": {"type": "string"},
    },
    required=[
        "grn_number",
        "grn_date",
        "po_reference",
        "supplier_name",
        "receiver_name",
        "line_items",
    ],
)

# =============================================================================
# PROOF OF DELIVERY SCHEMA
# =============================================================================

PROOF_OF_DELIVERY_SCHEMA_V1 = create_schema(
    title="proof_of_delivery_v1",
    version="1.0.0",
    description="Schema for proof of delivery documents",
    properties={
        **COMMON_FIELDS,
        "pod_number": {"type": "string"},
        "pod_date": DATE_FIELD,
        "delivery_date": DATE_FIELD,
        "delivery_time": {"type": "string", "format": "time", "description": "Time of delivery"},
        "sender_name": {"type": "string"},
        "receiver_name": {"type": "string"},
        "receiver_signature": {
            "type": "string",
            "description": "Base64 encoded signature or reference",
        },
        "receiver_name_printed": {"type": "string"},
        "delivery_address": ADDRESS_FIELD,
        "items_delivered": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "quantity": {"type": "string", "pattern": r"^\d+(\.\d+)?$"},
                    "unit": {"type": "string"},
                    "condition": {"type": "string", "enum": ["good", "damaged", "missing"]},
                },
                "required": ["description", "quantity"],
            },
            "minItems": 1,
        },
        "carrier": {"type": "string"},
        "tracking_number": {"type": "string"},
        "notes": {"type": "string"},
    },
    required=[
        "pod_number",
        "pod_date",
        "delivery_date",
        "sender_name",
        "receiver_name",
        "items_delivered",
    ],
)

# =============================================================================
# RECEIPT SCHEMA
# =============================================================================

RECEIPT_SCHEMA_V1 = create_schema(
    title="receipt_v1",
    version="1.0.0",
    description="Schema for payment receipts",
    properties={
        **COMMON_FIELDS,
        "receipt_number": {"type": "string"},
        "receipt_date": DATE_FIELD,
        "payment_date": DATE_FIELD,
        "payer_name": {"type": "string"},
        "payer_address": ADDRESS_FIELD,
        "payee_name": {"type": "string"},
        "payee_address": ADDRESS_FIELD,
        "currency": CURRENCY_FIELD,
        "amount": MONEY_FIELD,
        "payment_method": {
            "type": "string",
            "enum": ["cash", "check", "bank_transfer", "card", "digital_wallet", "other"],
        },
        "payment_reference": {"type": "string", "description": "Invoice/PO/reference number"},
        "purpose": {"type": "string", "description": "Purpose of payment"},
        "notes": {"type": "string"},
    },
    required=[
        "receipt_number",
        "receipt_date",
        "payer_name",
        "payee_name",
        "currency",
        "amount",
        "payment_method",
    ],
)

# =============================================================================
# BANK STATEMENT SCHEMA
# =============================================================================

BANK_STATEMENT_SCHEMA_V1 = create_schema(
    title="bank_statement_v1",
    version="1.0.0",
    description="Schema for bank statements",
    properties={
        **COMMON_FIELDS,
        "account_number": {"type": "string", "description": "Masked account number"},
        "account_name": {"type": "string"},
        "bank_name": {"type": "string"},
        "statement_period_start": DATE_FIELD,
        "statement_period_end": DATE_FIELD,
        "opening_balance": MONEY_FIELD,
        "closing_balance": MONEY_FIELD,
        "currency": CURRENCY_FIELD,
        "transactions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": DATE_FIELD,
                    "value_date": DATE_FIELD,
                    "description": {"type": "string"},
                    "reference": {"type": "string"},
                    "debit": MONEY_FIELD,
                    "credit": MONEY_FIELD,
                    "balance": MONEY_FIELD,
                    "category": {"type": "string"},
                },
                "required": ["date", "description"],
            },
        },
        "notes": {"type": "string"},
    },
    required=[
        "account_number",
        "bank_name",
        "statement_period_start",
        "statement_period_end",
        "opening_balance",
        "closing_balance",
        "currency",
    ],
)

# =============================================================================
# PAYMENT CONFIRMATION SCHEMA
# =============================================================================

PAYMENT_CONFIRMATION_SCHEMA_V1 = create_schema(
    title="payment_confirmation_v1",
    version="1.0.0",
    description="Schema for payment confirmations",
    properties={
        **COMMON_FIELDS,
        "confirmation_number": {"type": "string"},
        "confirmation_date": DATE_FIELD,
        "payment_date": DATE_FIELD,
        "payer_name": {"type": "string"},
        "payer_account": {"type": "string", "description": "Masked account"},
        "payee_name": {"type": "string"},
        "payee_account": {"type": "string", "description": "Masked account"},
        "amount": MONEY_FIELD,
        "currency": CURRENCY_FIELD,
        "payment_method": {
            "type": "string",
            "enum": ["bank_transfer", "check", "card", "ach", "wire", "other"],
        },
        "reference": {"type": "string", "description": "Invoice/PO reference"},
        "status": {
            "type": "string",
            "enum": ["initiated", "processing", "completed", "failed", "reversed"],
        },
        "fees": MONEY_FIELD,
        "notes": {"type": "string"},
    },
    required=[
        "confirmation_number",
        "confirmation_date",
        "payer_name",
        "payee_name",
        "amount",
        "currency",
        "payment_method",
        "status",
    ],
)

# =============================================================================
# EXPENSE DOCUMENT SCHEMA
# =============================================================================

EXPENSE_SCHEMA_V1 = create_schema(
    title="expense_v1",
    version="1.0.0",
    description="Schema for employee expense reports",
    properties={
        **COMMON_FIELDS,
        "expense_report_number": {"type": "string"},
        "report_date": DATE_FIELD,
        "employee_name": {"type": "string"},
        "employee_id": {"type": "string"},
        "department": {"type": "string"},
        "currency": CURRENCY_FIELD,
        "expenses": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": DATE_FIELD,
                    "category": {
                        "type": "string",
                        "enum": [
                            "travel",
                            "meals",
                            "lodging",
                            "transport",
                            "office_supplies",
                            "software",
                            "training",
                            "other",
                        ],
                    },
                    "description": {"type": "string"},
                    "amount": MONEY_FIELD,
                    "tax_amount": MONEY_FIELD,
                    "receipt_reference": {"type": "string"},
                    "billable": {"type": "boolean"},
                    "project_code": {"type": "string"},
                },
                "required": ["date", "category", "description", "amount"],
            },
        },
        "total_amount": MONEY_FIELD,
        "total_tax": MONEY_FIELD,
        "advance_amount": MONEY_FIELD,
        "reimbursement_amount": MONEY_FIELD,
        "approval_status": {
            "type": "string",
            "enum": ["draft", "submitted", "approved", "rejected", "paid"],
        },
        "approver": {"type": "string"},
        "notes": {"type": "string"},
    },
    required=[
        "expense_report_number",
        "report_date",
        "employee_name",
        "currency",
        "expenses",
        "total_amount",
    ],
)

# =============================================================================
# CONTRACT SCHEMA
# =============================================================================

CONTRACT_SCHEMA_V1 = create_schema(
    title="contract_v1",
    version="1.0.0",
    description="Schema for contracts and agreements",
    properties={
        **COMMON_FIELDS,
        "contract_number": {"type": "string"},
        "contract_date": DATE_FIELD,
        "effective_date": DATE_FIELD,
        "expiration_date": DATE_FIELD,
        "party_a_name": {"type": "string"},
        "party_a_address": ADDRESS_FIELD,
        "party_a_tax_id": TAX_ID_FIELD,
        "party_b_name": {"type": "string"},
        "party_b_address": ADDRESS_FIELD,
        "party_b_tax_id": TAX_ID_FIELD,
        "contract_type": {
            "type": "string",
            "enum": ["service", "supply", "license", "employment", "nda", "partnership", "other"],
        },
        "currency": CURRENCY_FIELD,
        "total_value": MONEY_FIELD,
        "payment_terms": {"type": "string"},
        "renewal_terms": {"type": "string"},
        "termination_terms": {"type": "string"},
        "governing_law": {"type": "string"},
        "notes": {"type": "string"},
    },
    required=[
        "contract_number",
        "contract_date",
        "party_a_name",
        "party_b_name",
        "contract_type",
    ],
)

# =============================================================================
# SERVICE AGREEMENT SCHEMA
# =============================================================================

SERVICE_AGREEMENT_SCHEMA_V1 = create_schema(
    title="service_agreement_v1",
    version="1.0.0",
    description="Schema for service agreements",
    properties={
        **COMMON_FIELDS,
        "agreement_number": {"type": "string"},
        "agreement_date": DATE_FIELD,
        "effective_date": DATE_FIELD,
        "expiration_date": DATE_FIELD,
        "service_provider_name": {"type": "string"},
        "service_provider_address": ADDRESS_FIELD,
        "service_provider_tax_id": TAX_ID_FIELD,
        "client_name": {"type": "string"},
        "client_address": ADDRESS_FIELD,
        "client_tax_id": TAX_ID_FIELD,
        "service_description": {"type": "string"},
        "service_level": {"type": "string"},
        "currency": CURRENCY_FIELD,
        "fee_structure": {
            "type": "string",
            "enum": ["fixed", "hourly", "retainer", "milestone", "usage_based"],
        },
        "amount": MONEY_FIELD,
        "payment_schedule": {"type": "string"},
        "renewal_terms": {"type": "string"},
        "termination_notice_days": {"type": "integer", "minimum": 0},
        "notes": {"type": "string"},
    },
    required=[
        "agreement_number",
        "agreement_date",
        "service_provider_name",
        "client_name",
        "service_description",
        "currency",
        "amount",
    ],
)

# =============================================================================
# GENERIC/OTHER SCHEMA
# =============================================================================

GENERIC_SCHEMA_V1 = create_schema(
    title="generic_v1",
    version="1.0.0",
    description="Generic schema for unclassified documents",
    properties={
        **COMMON_FIELDS,
        "document_type": {"type": "string"},
        "raw_text_length": {"type": "integer"},
        "extracted_fields": {"type": "object", "description": "Any extracted key-value pairs"},
    },
    required=["document_type"],
)

# =============================================================================
# SCHEMA REGISTRY
# =============================================================================

SCHEMA_REGISTRY: dict[str, dict[str, Any]] = {
    "invoice_v1": INVOICE_SCHEMA_V1,
    "credit_note_v1": CREDIT_NOTE_SCHEMA_V1,
    "debit_note_v1": DEBIT_NOTE_SCHEMA_V1,
    "purchase_order_v1": PURCHASE_ORDER_SCHEMA_V1,
    "sales_order_v1": SALES_ORDER_SCHEMA_V1,
    "delivery_challan_v1": DELIVERY_CHALLAN_SCHEMA_V1,
    "goods_receipt_v1": GOODS_RECEIPT_SCHEMA_V1,
    "proof_of_delivery_v1": PROOF_OF_DELIVERY_SCHEMA_V1,
    "receipt_v1": RECEIPT_SCHEMA_V1,
    "bank_statement_v1": BANK_STATEMENT_SCHEMA_V1,
    "payment_confirmation_v1": PAYMENT_CONFIRMATION_SCHEMA_V1,
    "expense_v1": EXPENSE_SCHEMA_V1,
    "contract_v1": CONTRACT_SCHEMA_V1,
    "service_agreement_v1": SERVICE_AGREEMENT_SCHEMA_V1,
    "generic_v1": GENERIC_SCHEMA_V1,
}

# Document type to schema mapping
DOCUMENT_TYPE_TO_SCHEMA: dict[str, str] = {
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


def get_schema(schema_name: str) -> dict[str, Any] | None:
    """Get schema by name."""
    return SCHEMA_REGISTRY.get(schema_name)


def get_extraction_schema(schema_name: str) -> dict[str, Any] | None:
    """Return a copy of the registered schema for provider requests."""
    schema = SCHEMA_REGISTRY.get(schema_name)
    return dict(schema) if schema is not None else None


def get_schema_for_document_type(doc_type: str) -> dict[str, Any] | None:
    """Get schema for a document type."""
    schema_name = DOCUMENT_TYPE_TO_SCHEMA.get(doc_type)
    if schema_name:
        return SCHEMA_REGISTRY.get(schema_name)
    return None


def list_schemas() -> list[dict[str, str]]:
    """List all available schemas."""
    return [
        {
            "name": name,
            "title": schema.get("title", name),
            "version": schema.get("version", "1.0.0"),
        }
        for name, schema in SCHEMA_REGISTRY.items()
    ]


def validate_extraction_data(schema_name: str, data: dict[str, Any]) -> list[str]:
    """Validate extraction data against schema.

    Returns list of validation errors (empty if valid).
    """
    import jsonschema

    schema = SCHEMA_REGISTRY.get(schema_name)
    if not schema:
        return [f"Schema '{schema_name}' not found"]

    try:
        jsonschema.validate(instance=data, schema=schema)
        return []
    except jsonschema.ValidationError as e:
        return [f"{e.json_path}: {e.message}"]
    except Exception as e:
        return [f"Validation error: {e}"]
