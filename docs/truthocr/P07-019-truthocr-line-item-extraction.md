# TruthOCR Line-Item Extraction & Table Reconstruction

**Prompt:** P07-019 — Line-Item Extraction & Table Reconstruction  
**Status:** Implemented (integrated in extraction engine)  
**Date:** 2026-12-03

---

## 1. Overview

Line-item extraction is integrated into the structured extraction engine (`extraction/engine.py`) rather than a separate module. The system extracts invoice and financial-document line items as structured arrays within the main extraction.

---

## 2. Line Item Schema

Each line item conforms to the `LINE_ITEM_SCHEMA` (defined in `schemas.py`):

```json
{
  "type": "object",
  "properties": {
    "description": {"type": "string", "description": "Line item description"},
    "quantity": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Quantity as decimal string"},
    "unit": {"type": "string", "description": "Unit of measure (e.g., hours, pieces, kg)"},
    "unit_price": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Unit price as decimal string"},
    "discount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Discount amount"},
    "tax_rate": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Tax rate as decimal (e.g., '0.085' for 8.5%)"},
    "tax_amount": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Tax amount"},
    "line_total": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$", "description": "Line total"},
    "product_code": {"type": "string", "description": "Product/service code"},
    "line_number": {"type": "integer", "minimum": 1, "description": "Line sequence number"}
  },
  "required": ["description", "quantity", "unit_price", "line_total"],
  "additionalProperties": false
}
```

---

## 3. Extraction Process

Line items are extracted as part of the main structured extraction:

1. **Schema selection** — Based on document classification (e.g., `invoice_v1` for invoices)
2. **Provider extraction** — Extraction provider (LLM/deterministic) returns `line_items` array in `extraction_data`
3. **Provenance attachment** — Each line item field gets provenance via `field_provenance` dict
4. **Storage** — Line items stored as JSON array in `StructuredExtraction.extraction_data["line_items"]`
5. **Field-level tracking** — Each line item field could be expanded to individual `FieldExtraction` records (future enhancement)

---

## 4. Provenance for Line Items

Line items in `ExtractionResult.field_provenance` include per-field source references:

```python
field_provenance = {
    "line_items[0].description": {"page": 1, "bbox": {...}, "snippet": "...", "confidence": 0.95},
    "line_items[0].quantity": {"page": 1, "bbox": {...}, "snippet": "...", "confidence": 0.92},
    "line_items[0].unit_price": {"page": 1, "bbox": {...}, "snippet": "...", "confidence": 0.94},
    "line_items[0].line_total": {"page": 1, "bbox": {...}, "snippet": "...", "confidence": 0.96},
    # ... more fields
}
```

---

## 5. Validation Rules for Line Items

The validation engine (`validation.py`) includes line-item specific rules:

| Rule | Description |
|------|-------------|
| `invoice.line_items_sum_to_subtotal` | Sum of `line_total` == `subtotal` |
| `invoice.line_item_{i}.quantity_times_unit_price` | `quantity * unit_price ≈ line_total` (within 0.02) |
| `invoice.line_item_{i}.tax_calculation` | `line_total * tax_rate ≈ tax_amount` |

Validation findings reference fields like `line_items[0].quantity`, `line_items[0].unit_price`, etc.

---

## 6. Table Reconstruction

For documents with table structures (detected via layout analysis):

1. **Layout detection** — Provider returns table regions in `bbox_data`
2. **Cell extraction** — OCR extracts text per cell with row/column coordinates
3. **Row reconstruction** — Cells grouped by row (y-coordinate proximity)
4. **Column alignment** — Cells grouped by column (x-coordinate proximity)
5. **Schema mapping** — Columns mapped to line item fields (description, qty, price, etc.)

**Current limitation:** Full table reconstruction is handled by the extraction provider. The internal layout model (`PageLayout`, `LayoutElementType.TABLE`) supports it but provider integration is minimal.

---

## 7. Handling Complex Cases

| Challenge | Approach |
|-----------|----------|
| Multi-page tables | Each page extracted separately; line items concatenated |
| Wrapped descriptions | Full description captured in single field; bbox spans multiple lines |
| Repeated headers | Detected via layout analysis; filtered out |
| Missing values | Optional fields remain optional; validation flags missing required |
| Irregular layouts | Provider handles; internal model flexible |

---

## 8. Implementation Files

| File | Purpose |
|------|---------|
| `backend/src/invoicetruth/truthocr/extraction/engine.py` | Main extraction with line items |
| `backend/src/invoicetruth/truthocr/extraction/schemas.py` | `LINE_ITEM_SCHEMA` definition |
| `backend/src/invoicetruth/truthocr/extraction/validation.py` | Line item validation rules |
| `backend/src/invoicetruth/truthocr/pipeline/layout.py` | `LayoutElementType.TABLE` for table regions |

---

## 9. Known Limitations

1. **No separate `FieldExtraction` per line item field** — Currently line items stored as JSON array; per-field provenance requires expansion
2. **Table reconstruction provider-dependent** — Quality varies by provider
3. **Multi-page table stitching** — Not yet implemented
4. **Merged cells** — Not explicitly handled

---

## 10. Next Steps

Proceed to:
- **P07-020** — Financial Consistency & Document-Level Validation Engine (already implemented)

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.