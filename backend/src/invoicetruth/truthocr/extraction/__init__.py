"""TruthOCR extraction package.

P07-013 through P07-020 — Classification & Extraction

Public exports for schemas, engine, provenance, normalization, line items, and validation.
"""

from __future__ import annotations

from invoicetruth.truthocr.extraction.engine import (
    ExtractionEngine,
    ExtractionOutput,
    extract_fields,
)
from invoicetruth.truthocr.extraction.normalization import (
    CurrencyNormalizationResult,
    DateNormalizationResult,
    DecimalNormalizationResult,
    FinancialNormalizer,
    InvoiceNumberNormalizationResult,
    NormalizationResult,
    PercentageNormalizationResult,
    QuantityNormalizationResult,
    TaxIdNormalizationResult,
    normalize_currency,
    normalize_date,
    normalize_decimal,
    normalize_extraction_data,
    normalize_financial_field,
    normalize_invoice_number,
    normalize_percentage,
    normalize_quantity,
    normalize_tax_id,
)
from invoicetruth.truthocr.extraction.provenance import (
    ExtractionProvenanceSummary,
    FieldProvenance,
    ProvenanceService,
    get_extraction_provenance_summary,
    get_field_provenance,
    trace_field_to_source,
)
from invoicetruth.truthocr.extraction.schemas import (
    DOCUMENT_TYPE_TO_SCHEMA,
    SCHEMA_REGISTRY,
    get_schema,
    get_schema_for_document_type,
    list_schemas,
    validate_extraction_data,
)
from invoicetruth.truthocr.extraction.validation import run_validation_rules

__all__ = [
    # Schemas
    "get_schema",
    "get_schema_for_document_type",
    "list_schemas",
    "validate_extraction_data",
    "SCHEMA_REGISTRY",
    "DOCUMENT_TYPE_TO_SCHEMA",
    # Engine
    "ExtractionEngine",
    "ExtractionOutput",
    "extract_fields",
    # Provenance
    "FieldProvenance",
    "ExtractionProvenanceSummary",
    "ProvenanceService",
    "get_field_provenance",
    "get_extraction_provenance_summary",
    "trace_field_to_source",
    # Normalization
    "CurrencyNormalizationResult",
    "DecimalNormalizationResult",
    "DateNormalizationResult",
    "QuantityNormalizationResult",
    "PercentageNormalizationResult",
    "TaxIdNormalizationResult",
    "InvoiceNumberNormalizationResult",
    "NormalizationResult",
    "FinancialNormalizer",
    "normalize_currency",
    "normalize_decimal",
    "normalize_date",
    "normalize_quantity",
    "normalize_percentage",
    "normalize_tax_id",
    "normalize_invoice_number",
    "normalize_financial_field",
    "normalize_extraction_data",
    # Validation
    "run_validation_rules",
]
