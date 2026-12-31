# TruthOCR OCR Page, Layout & Source Coordinate Preservation

**Prompt:** P07-010 — OCR Page, Layout & Source Coordinate Preservation  
**Status:** Implemented  
**Date:** 2026-12-03

---

## 1. Overview

This document describes the layout analysis and coordinate preservation implementation for TruthOCR. The system preserves page-level and layout-aware OCR output with a consistent internal representation independent of the OCR provider.

---

## 2. Layout Hierarchy

The internal layout model uses a hierarchical structure:

```
DocumentLayout (document_id, pages[])
  └── PageLayout (page_number, page_width, page_height, root, reading_order, columns)
       └── LayoutElement (PAGE)
            ├── LayoutElement (BLOCK)          # Text block / section
            │     ├── LayoutElement (PARAGRAPH)
            │     │     ├── LayoutElement (LINE)
            │     │     │     ├── LayoutElement (WORD)
            │     │     │     ├── LayoutElement (WORD)
            │     │     │     └── ...
            │     │     └── LayoutElement (LINE)
            │     │     └── ...
            │     └── LayoutElement (PARAGRAPH)
            ├── LayoutElement (TABLE)
            │     ├── LayoutElement (TABLE_ROW)
            │     │     ├── LayoutElement (TABLE_CELL)
            │     │     └── ...
            │     └── ...
            ├── LayoutElement (FIGURE)
            ├── LayoutElement (HEADER)
            └── LayoutElement (FOOTER)
```

---

## 3. Core Data Structures

### 3.1 BoundingBox (Normalized Coordinates)
```python
@dataclass(frozen=True)
class BoundingBox:
    x: float        # Left (0.0 = left edge)
    y: float        # Top (0.0 = top edge)
    width: float    # Width (0.0-1.0)
    height: float   # Height (0.0-1.0)

    # Methods:
    - to_absolute(page_width, page_height) → AbsoluteBoundingBox
    - center() → (x, y)
    - intersects(other) → bool
    - contains(other) → bool
    - union(other) → BoundingBox
```

**Key Design Decision:** All coordinates are normalized (0.0-1.0) relative to page dimensions. This makes layouts resolution-independent and comparable across different DPI renderings.

### 3.2 LayoutElement
```python
@dataclass
class LayoutElement:
    element_id: str
    element_type: LayoutElementType
    bbox: BoundingBox
    page_number: int
    confidence: float | None
    reading_order: ReadingOrder | None
    parent_id: str | None
    children: list[LayoutElement]
    text: str
    language: str | None
    font_info: dict | None
    metadata: dict
```

### 3.3 LayoutElementType Enum
| Type | Description |
|------|-------------|
| `PAGE` | Root page element |
| `BLOCK` | Text block / section |
| `PARAGRAPH` | Paragraph |
| `LINE` | Text line |
| `WORD` | Individual word |
| `TABLE` | Table region |
| `TABLE_ROW` | Table row |
| `TABLE_CELL` | Table cell |
| `FIGURE` | Image/figure region |
| `FORMULA` | Mathematical formula |
| `HEADER` | Page header |
| `FOOTER` | Page footer |
| `FOOTNOTE` | Footnote |
| `UNKNOWN` | Unclassified |

### 3.4 ReadingOrder Enum
| Order | Description |
|-------|-------------|
| `LEFT_TO_RIGHT` | Standard LTR |
| `RIGHT_TO_LEFT` | RTL (Arabic, Hebrew) |
| `TOP_TO_BOTTOM` | Vertical text |
| `BOTTOM_TO_TOP` | Rare vertical |
| `COLUMNS` | Multi-column layout |

---

## 4. Provider Normalization

The `LayoutNormalizer` converts provider-specific layout data to the internal representation:

### 4.1 Supported Providers

| Provider | Method | Key Features |
|----------|--------|--------------|
| AWS Textract | `_normalize_aws_textract()` | Blocks with relationships (CHILD), Geometry with BoundingBox |
| Azure Document Intelligence | `_normalize_azure_di()` | Pages with lines/spans, tables with boundingRegions |
| Google Document AI | `_normalize_google_dai()` | Blocks → Paragraphs → Lines → Tokens hierarchy |
| Generic | `_normalize_generic()` | Expects 'blocks' list with bbox/text |

### 4.2 Normalization Flow

```
Provider Response
       │
       ▼
LayoutNormalizer.normalize(provider, layout, page_width, page_height, page_number)
       │
       ├── AWS Textract: Parse Blocks, build tree from Relationships
       ├── Azure DI: Parse pages → lines → spans, tables
       ├── Google DAI: Parse blocks → paragraphs → lines → tokens
       └── Generic: Parse blocks list
       │
       ▼
PageLayout (root=PAGE element with full hierarchy)
```

---

## 5. Implementation Files

### 5.1 Layout Module
- `backend/src/invoicetruth/truthocr/pipeline/layout.py`
  - `BoundingBox` / `AbsoluteBoundingBox` — Coordinate classes with conversion methods
  - `LayoutElementType` / `ReadingOrder` — Enums
  - `LayoutElement` — Hierarchical element with children
  - `PageLayout` — Single page with root element
  - `DocumentLayout` — Multi-page document layout
  - `LayoutNormalizer` — Provider-agnostic normalization
  - `create_layout_normalizer()` — Factory function

### 5.2 Pipeline Integration
- `backend/src/invoicetruth/truthocr/pipeline/__init__.py` — Exports layout components

---

## 6. Coordinate Preservation in OCR Pipeline

### 6.1 ExtractedText Storage
The `ExtractedText` model stores layout metadata:
```python
bbox_data: dict[str, Any] | None  # {blocks: [...], page_width, page_height}
```

### 6.2 FieldExtraction Provenance
Each `FieldExtraction` includes:
```python
source_bbox: dict[str, Any] | None  # {x, y, width, height} normalized
source_page: int | None
source_snippet: str | None
```

### 6.3 Provider Metadata
`ProviderMetadata` stores provider-specific layout info for debugging.

---

## 7. Usage Examples

### 7.1 Normalize Provider Layout
```python
from invoicetruth.truthocr.pipeline import create_layout_normalizer

normalizer = create_layout_normalizer()
page_layout = normalizer.normalize(
    provider="aws_textract",
    provider_layout=textract_response,
    page_width=2480,
    page_height=3508,
    page_number=1,
)

# Access elements
for block in page_layout.get_text_blocks():
    print(f"Block: {block.text[:50]}...")
    for para in block.get_paragraphs():
        for line in para.get_lines():
            for word in line.get_words():
                print(f"  Word: {word.text} @ {word.bbox}")
```

### 7.2 Convert to Absolute Coordinates
```python
abs_bbox = norm_bbox.to_absolute(page_width=2480, page_height=3508)
# Draw on image: cv2.rectangle(img, (abs_bbox.x, abs_bbox.y), 
#                              (abs_bbox.x + abs_bbox.width, abs_bbox.y + abs_bbox.height), ...)
```

### 7.3 Find Elements by Type
```python
tables = page_layout.get_tables()
words = page_layout.get_words()
headers = page_layout.root.find_elements_by_type(LayoutElementType.HEADER)
```

---

## 8. Serialization

All layout objects support `.to_dict()` for JSON serialization:

```python
# Full document layout
doc_layout = DocumentLayout(document_id=uuid, pages=[...])
json_data = doc_layout.to_dict()

# Single page
page_json = page_layout.to_dict()

# Element
elem_json = layout_element.to_dict()
```

---

## 9. Testing

### Unit Tests
- BoundingBox operations (intersection, containment, union, conversion)
- LayoutElement hierarchy (add_child, get_all_text, find_by_type)
- LayoutNormalizer with mock provider data

### Integration Tests
- Normalize actual AWS Textract / Azure DI / Google DAI responses
- Verify coordinate accuracy against ground truth

---

## 10. Acceptance Criteria Verification

| Criterion | Status | Evidence |
|-----------|--------|----------|
| OCR text traced to specific page and region | ✅ | `ExtractedText.page_number`, `FieldExtraction.source_bbox` |
| Layout metadata optional and safely handled | ✅ | `bbox_data` nullable, `LayoutNormalizer` graceful fallback |
| Provider-specific structures don't leak | ✅ | `LayoutNormalizer` isolates provider parsing |
| Unsupported layout features documented | ✅ | `LayoutElementType.UNKNOWN`, generic normalizer |

---

## 11. Next Steps

Proceed to:
- **P07-011** — OCR Quality Assessment & Extraction Confidence
- **P07-012** — OCR Retry, Idempotency & Processing Reliability

---

Historical status recheck: Partial; local tests do not verify live provider, database, storage, tenant-isolation, or production behavior. See truthocr-phase-validation-results.md.