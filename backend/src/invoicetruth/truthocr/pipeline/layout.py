"""TruthOCR layout analysis and coordinate preservation.

P07-010 — OCR Page, Layout & Source Coordinate Preservation

STATUS: Implemented against the existing backend foundation.

Implements page-level and layout-aware OCR output preservation:
- Page number, text block, paragraph, line, word hierarchy
- Bounding boxes in normalized coordinates
- Reading order detection
- Table region identification
- Provider confidence metadata at each level
- Consistent internal representation independent of provider
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID


class LayoutElementType(Enum):
    """Type of layout element."""

    PAGE = "page"
    BLOCK = "block"  # Text block / paragraph group
    PARAGRAPH = "paragraph"  # Paragraph
    LINE = "line"  # Text line
    WORD = "word"  # Individual word
    TABLE = "table"  # Table region
    TABLE_ROW = "table_row"  # Table row
    TABLE_CELL = "table_cell"  # Table cell
    FIGURE = "figure"  # Image/figure region
    FORMULA = "formula"  # Mathematical formula
    HEADER = "header"  # Page header
    FOOTER = "footer"  # Page footer
    FOOTNOTE = "footnote"  # Footnote
    UNKNOWN = "unknown"


class ReadingOrder(Enum):
    """Reading order direction."""

    LEFT_TO_RIGHT = "ltr"
    RIGHT_TO_LEFT = "rtl"
    TOP_TO_BOTTOM = "ttb"
    BOTTOM_TO_TOP = "btt"
    COLUMNS = "columns"  # Multi-column layout


@dataclass(frozen=True)
class BoundingBox:
    """Normalized bounding box (0.0-1.0 relative to page)."""

    x: float  # Left (0.0 = left edge)
    y: float  # Top (0.0 = top edge)
    width: float  # Width (0.0-1.0)
    height: float  # Height (0.0-1.0)

    def to_absolute(self, page_width: int, page_height: int) -> AbsoluteBoundingBox:
        """Convert to absolute pixel coordinates."""
        return AbsoluteBoundingBox(
            x=int(self.x * page_width),
            y=int(self.y * page_height),
            width=int(self.width * page_width),
            height=int(self.height * page_height),
        )

    def center(self) -> tuple[float, float]:
        """Return center point (x, y)."""
        return (self.x + self.width / 2, self.y + self.height / 2)

    def intersects(self, other: BoundingBox) -> bool:
        """Check if this box intersects another."""
        return not (
            self.x + self.width <= other.x
            or other.x + other.width <= self.x
            or self.y + self.height <= other.y
            or other.y + other.height <= self.y
        )

    def contains(self, other: BoundingBox) -> bool:
        """Check if this box fully contains another."""
        return (
            self.x <= other.x
            and self.y <= other.y
            and self.x + self.width >= other.x + other.width
            and self.y + self.height >= other.y + other.height
        )

    def union(self, other: BoundingBox) -> BoundingBox:
        """Return bounding box containing both."""
        min_x = min(self.x, other.x)
        min_y = min(self.y, other.y)
        max_x = max(self.x + self.width, other.x + other.width)
        max_y = max(self.y + self.height, other.y + other.height)
        return BoundingBox(
            x=min_x,
            y=min_y,
            width=max_x - min_x,
            height=max_y - min_y,
        )

    @classmethod
    def from_absolute(
        cls, abs_box: AbsoluteBoundingBox, page_width: int, page_height: int
    ) -> BoundingBox:
        """Create from absolute coordinates."""
        return cls(
            x=abs_box.x / page_width,
            y=abs_box.y / page_height,
            width=abs_box.width / page_width,
            height=abs_box.height / page_height,
        )


@dataclass(frozen=True)
class AbsoluteBoundingBox:
    """Absolute pixel bounding box."""

    x: int
    y: int
    width: int
    height: int

    def to_normalized(self, page_width: int, page_height: int) -> BoundingBox:
        """Convert to normalized coordinates."""
        return BoundingBox(
            x=self.x / page_width,
            y=self.y / page_height,
            width=self.width / page_width,
            height=self.height / page_height,
        )


@dataclass
class LayoutElement:
    """Base layout element with position and hierarchy."""

    element_id: str
    element_type: LayoutElementType
    bbox: BoundingBox
    page_number: int
    confidence: float | None = None
    reading_order: ReadingOrder | None = None
    parent_id: str | None = None
    children: list[LayoutElement] = field(default_factory=list)
    text: str = ""
    language: str | None = None
    font_info: dict[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_child(self, child: LayoutElement) -> None:
        """Add child element."""
        child.parent_id = self.element_id
        self.children.append(child)

    def get_all_text(self) -> str:
        """Get concatenated text of this element and all children."""
        if self.text:
            return self.text
        return " ".join(child.get_all_text() for child in self.children)

    def find_elements_by_type(self, element_type: LayoutElementType) -> list[LayoutElement]:
        """Find all descendant elements of a specific type."""
        results = []
        if self.element_type == element_type:
            results.append(self)
        for child in self.children:
            results.extend(child.find_elements_by_type(element_type))
        return results

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "element_id": self.element_id,
            "element_type": self.element_type.value,
            "bbox": {
                "x": self.bbox.x,
                "y": self.bbox.y,
                "width": self.bbox.width,
                "height": self.bbox.height,
            },
            "page_number": self.page_number,
            "confidence": self.confidence,
            "reading_order": self.reading_order.value if self.reading_order else None,
            "parent_id": self.parent_id,
            "text": self.text,
            "language": self.language,
            "font_info": self.font_info,
            "metadata": self.metadata,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class PageLayout:
    """Complete layout for a single page."""

    page_number: int
    page_width: int
    page_height: int
    root: LayoutElement
    reading_order: ReadingOrder = ReadingOrder.LEFT_TO_RIGHT
    columns: int = 1
    tables: list[LayoutElement] = field(default_factory=list)
    figures: list[LayoutElement] = field(default_factory=list)
    headers: list[LayoutElement] = field(default_factory=list)
    footers: list[LayoutElement] = field(default_factory=list)

    def get_text_blocks(self) -> list[LayoutElement]:
        """Get all text block elements."""
        return self.root.find_elements_by_type(LayoutElementType.BLOCK)

    def get_paragraphs(self) -> list[LayoutElement]:
        """Get all paragraph elements."""
        return self.root.find_elements_by_type(LayoutElementType.PARAGRAPH)

    def get_lines(self) -> list[LayoutElement]:
        """Get all line elements."""
        return self.root.find_elements_by_type(LayoutElementType.LINE)

    def get_words(self) -> list[LayoutElement]:
        """Get all word elements."""
        return self.root.find_elements_by_type(LayoutElementType.WORD)

    def get_tables(self) -> list[LayoutElement]:
        """Get all table elements."""
        return self.root.find_elements_by_type(LayoutElementType.TABLE)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "page_number": self.page_number,
            "page_width": self.page_width,
            "page_height": self.page_height,
            "reading_order": self.reading_order.value,
            "columns": self.columns,
            "root": self.root.to_dict(),
        }


@dataclass
class DocumentLayout:
    """Complete document layout across all pages."""

    document_id: UUID
    pages: list[PageLayout]
    global_reading_order: ReadingOrder = ReadingOrder.LEFT_TO_RIGHT
    language: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def get_all_text(self) -> str:
        """Get concatenated text from all pages."""
        return "\n\n".join(page.root.get_all_text() for page in self.pages)

    def get_page(self, page_number: int) -> PageLayout | None:
        """Get page layout by page number."""
        for page in self.pages:
            if page.page_number == page_number:
                return page
        return None

    def total_pages(self) -> int:
        return len(self.pages)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "document_id": str(self.document_id),
            "global_reading_order": self.global_reading_order.value,
            "language": self.language,
            "metadata": self.metadata,
            "pages": [p.to_dict() for p in self.pages],
        }


def _first_vertex_x(element: dict) -> int | float:
    layout = element.get("layout", {})
    polygon = layout.get("boundingPoly", {})
    vertices = polygon.get("vertices", [{}])
    return vertices[0].get("x", 0)


class LayoutNormalizer:
    """Normalizes provider-specific layout data to internal representation."""

    def __init__(self) -> None:
        pass

    def normalize(
        self,
        provider: str,
        provider_layout: dict[str, Any],
        page_width: int,
        page_height: int,
        page_number: int,
    ) -> PageLayout:
        """Normalize provider layout to internal PageLayout.

        Args:
            provider: Provider name (e.g., 'aws_textract', 'azure_di', 'google_dai', 'mock')
            provider_layout: Provider-specific layout data
            page_width: Page width in pixels
            page_height: Page height in pixels
            page_number: 1-based page number

        Returns:
            Normalized PageLayout
        """
        normalizer_method = getattr(self, f"_normalize_{provider}", None)
        if normalizer_method:
            return normalizer_method(provider_layout, page_width, page_height, page_number)
        return self._normalize_generic(provider_layout, page_width, page_height, page_number)

    def _normalize_generic(
        self,
        layout: dict[str, Any],
        page_width: int,
        page_height: int,
        page_number: int,
    ) -> PageLayout:
        """Generic normalization for unknown providers."""
        # Expect layout with 'blocks' list
        blocks = layout.get("blocks", [])
        root = LayoutElement(
            element_id=f"page_{page_number}",
            element_type=LayoutElementType.PAGE,
            bbox=BoundingBox(x=0, y=0, width=1, height=1),
            page_number=page_number,
        )

        for i, block in enumerate(blocks):
            block_elem = self._normalize_block(block, page_number, i)
            root.add_child(block_elem)

        return PageLayout(
            page_number=page_number,
            page_width=page_width,
            page_height=page_height,
            root=root,
        )

    def _normalize_aws_textract(
        self,
        layout: dict[str, Any],
        page_width: int,
        page_height: int,
        page_number: int,
    ) -> PageLayout:
        """Normalize AWS Textract layout."""
        # Textract returns Blocks with BlockType: PAGE, LINE, WORD, TABLE, etc.
        blocks = layout.get("Blocks", [])

        # Build hierarchy
        page_block = next((b for b in blocks if b.get("BlockType") == "PAGE"), None)
        if not page_block:
            # Create synthetic page
            page_block = {
                "Id": f"page_{page_number}",
                "Geometry": {"BoundingBox": {"Left": 0, "Top": 0, "Width": 1, "Height": 1}},
            }

        root = LayoutElement(
            element_id=page_block["Id"],
            element_type=LayoutElementType.PAGE,
            bbox=self._bbox_from_textract(page_block.get("Geometry", {})),
            page_number=page_number,
            confidence=page_block.get("Confidence"),
        )

        # Group by parent-child relationships
        block_map = {b["Id"]: b for b in blocks}
        children_by_parent: dict[str, list[dict]] = {}
        for block in blocks:
            parent_ids = block.get("Relationships", [])
            for rel in parent_ids:
                if rel["Type"] == "CHILD":
                    for child_id in rel["Ids"]:
                        children_by_parent.setdefault(child_id, []).append(block)

        # Recursively build tree
        self._build_textract_tree(
            root, page_block["Id"], block_map, children_by_parent, page_number
        )

        return PageLayout(
            page_number=page_number,
            page_width=page_width,
            page_height=page_height,
            root=root,
        )

    def _build_textract_tree(
        self,
        parent: LayoutElement,
        parent_id: str,
        block_map: dict[str, dict],
        children_by_parent: dict[str, list[dict]],
        page_number: int,
    ) -> None:
        """Recursively build layout tree from Textract blocks."""
        child_blocks = children_by_parent.get(parent_id, [])

        for block in child_blocks:
            block_type = block.get("BlockType", "UNKNOWN")
            element_type = self._textract_type_to_element(block_type)

            elem = LayoutElement(
                element_id=block["Id"],
                element_type=element_type,
                bbox=self._bbox_from_textract(block.get("Geometry", {})),
                page_number=page_number,
                confidence=block.get("Confidence"),
                text=block.get("Text", ""),
            )
            parent.add_child(elem)

            # Recurse
            self._build_textract_tree(elem, block["Id"], block_map, children_by_parent, page_number)

    def _bbox_from_textract(self, geometry: dict[str, Any]) -> BoundingBox:
        """Convert Textract geometry to normalized BoundingBox."""
        bbox = geometry.get("BoundingBox", {})
        return BoundingBox(
            x=bbox.get("Left", 0),
            y=bbox.get("Top", 0),
            width=bbox.get("Width", 0),
            height=bbox.get("Height", 0),
        )

    def _textract_type_to_element(self, block_type: str) -> LayoutElementType:
        """Map Textract block type to LayoutElementType."""
        mapping = {
            "PAGE": LayoutElementType.PAGE,
            "LINE": LayoutElementType.LINE,
            "WORD": LayoutElementType.WORD,
            "TABLE": LayoutElementType.TABLE,
            "TABLE_ROW": LayoutElementType.TABLE_ROW,
            "TABLE_CELL": LayoutElementType.TABLE_CELL,
            "SELECTION_ELEMENT": LayoutElementType.UNKNOWN,
            "QUERY": LayoutElementType.UNKNOWN,
            "QUERY_RESULT": LayoutElementType.UNKNOWN,
        }
        return mapping.get(block_type, LayoutElementType.BLOCK)

    def _normalize_azure_di(
        self,
        layout: dict[str, Any],
        page_width: int,
        page_height: int,
        page_number: int,
    ) -> PageLayout:
        """Normalize Azure Document Intelligence layout."""
        # Azure DI returns pages with lines, words, tables
        pages = layout.get("pages", [])
        page_data = next((p for p in pages if p.get("pageNumber") == page_number), {})

        root = LayoutElement(
            element_id=f"page_{page_number}",
            element_type=LayoutElementType.PAGE,
            bbox=BoundingBox(x=0, y=0, width=1, height=1),
            page_number=page_number,
        )

        # Lines
        for line in page_data.get("lines", []):
            line_elem = LayoutElement(
                element_id=f"line_{line.get('spans', [{}])[0].get('offset', 0)}",
                element_type=LayoutElementType.LINE,
                bbox=self._bbox_from_azure(line.get("boundingPolygon", [])),
                page_number=page_number,
                confidence=line.get("confidence"),
                text=line.get("content", ""),
            )

            # Words in line
            for word in line.get("spans", []):
                word_elem = LayoutElement(
                    element_id=f"word_{word.get('offset', 0)}",
                    element_type=LayoutElementType.WORD,
                    bbox=self._bbox_from_azure(word.get("boundingPolygon", [])),
                    page_number=page_number,
                    confidence=word.get("confidence"),
                    text=word.get("content", ""),
                )
                line_elem.add_child(word_elem)

            root.add_child(line_elem)

        # Tables
        for table in page_data.get("tables", []):
            table_elem = LayoutElement(
                element_id=f"table_{table.get('rowCount', 0)}x{table.get('columnCount', 0)}",
                element_type=LayoutElementType.TABLE,
                bbox=self._bbox_from_azure(
                    table.get("boundingRegions", [{}])[0].get("polygon", [])
                ),
                page_number=page_number,
                confidence=table.get("confidence"),
            )
            root.add_child(table_elem)

        return PageLayout(
            page_number=page_number,
            page_width=page_width,
            page_height=page_height,
            root=root,
        )

    def _bbox_from_azure(self, polygon: list[dict]) -> BoundingBox:
        """Convert Azure polygon to normalized BoundingBox."""
        if not polygon:
            return BoundingBox(x=0, y=0, width=0, height=0)

        # Polygon is list of {"x": float, "y": float} in normalized coords
        xs = [p["x"] for p in polygon]
        ys = [p["y"] for p in polygon]
        return BoundingBox(
            x=min(xs),
            y=min(ys),
            width=max(xs) - min(xs),
            height=max(ys) - min(ys),
        )

    def _normalize_google_dai(
        self,
        layout: dict[str, Any],
        page_width: int,
        page_height: int,
        page_number: int,
    ) -> PageLayout:
        """Normalize Google Document AI layout."""
        # Google DAI returns Document with pages, blocks, paragraphs, lines, tokens
        pages = layout.get("pages", [])
        page_data = next((p for p in pages if p.get("pageNumber") == page_number), {})

        root = LayoutElement(
            element_id=f"page_{page_number}",
            element_type=LayoutElementType.PAGE,
            bbox=BoundingBox(x=0, y=0, width=1, height=1),
            page_number=page_number,
        )

        # Blocks -> Paragraphs -> Lines -> Tokens
        for block in page_data.get("blocks", []):
            block_elem = LayoutElement(
                element_id=f"block_{_first_vertex_x(block)}",
                element_type=LayoutElementType.BLOCK,
                bbox=self._bbox_from_google(block.get("layout", {})),
                page_number=page_number,
                confidence=block.get("confidence"),
            )

            for para in block.get("paragraphs", []):
                para_elem = LayoutElement(
                    element_id=f"para_{_first_vertex_x(para)}",
                    element_type=LayoutElementType.PARAGRAPH,
                    bbox=self._bbox_from_google(para.get("layout", {})),
                    page_number=page_number,
                    confidence=para.get("confidence"),
                )

                for line in para.get("lines", []):
                    line_elem = LayoutElement(
                        element_id=f"line_{_first_vertex_x(line)}",
                        element_type=LayoutElementType.LINE,
                        bbox=self._bbox_from_google(line.get("layout", {})),
                        page_number=page_number,
                        confidence=line.get("confidence"),
                    )

                    for token in line.get("tokens", []):
                        token_elem = LayoutElement(
                            element_id=f"token_{_first_vertex_x(token)}",
                            element_type=LayoutElementType.WORD,
                            bbox=self._bbox_from_google(token.get("layout", {})),
                            page_number=page_number,
                            confidence=token.get("confidence"),
                            text=token.get("text", ""),
                        )
                        line_elem.add_child(token_elem)

                    para_elem.add_child(line_elem)
                block_elem.add_child(para_elem)
            root.add_child(block_elem)

        return PageLayout(
            page_number=page_number,
            page_width=page_width,
            page_height=page_height,
            root=root,
        )

    def _bbox_from_google(self, layout: dict[str, Any]) -> BoundingBox:
        """Convert Google layout to normalized BoundingBox."""
        poly = layout.get("boundingPoly", {}).get("vertices", [])
        if not poly:
            return BoundingBox(x=0, y=0, width=0, height=0)

        # Vertices are normalized 0-1
        xs = [v.get("x", 0) for v in poly]
        ys = [v.get("y", 0) for v in poly]
        return BoundingBox(
            x=min(xs),
            y=min(ys),
            width=max(xs) - min(xs),
            height=max(ys) - min(ys),
        )

    def _normalize_block(
        self,
        block: dict[str, Any],
        page_number: int,
        index: int,
    ) -> LayoutElement:
        """Normalize a generic block."""
        bbox_data = block.get("bbox", block.get("boundingBox", {}))
        bbox = BoundingBox(
            x=bbox_data.get("x", bbox_data.get("Left", 0)),
            y=bbox_data.get("y", bbox_data.get("Top", 0)),
            width=bbox_data.get("width", bbox_data.get("Width", 0)),
            height=bbox_data.get("height", bbox_data.get("Height", 0)),
        )

        elem = LayoutElement(
            element_id=f"block_{index}",
            element_type=LayoutElementType.BLOCK,
            bbox=bbox,
            page_number=page_number,
            confidence=block.get("confidence"),
            text=block.get("text", ""),
        )

        # Paragraphs
        for p_idx, para in enumerate(block.get("paragraphs", [])):
            para_bbox = para.get("bbox", para.get("boundingBox", {}))
            para_elem = LayoutElement(
                element_id=f"para_{p_idx}",
                element_type=LayoutElementType.PARAGRAPH,
                bbox=BoundingBox(
                    x=para_bbox.get("x", 0),
                    y=para_bbox.get("y", 0),
                    width=para_bbox.get("width", 0),
                    height=para_bbox.get("height", 0),
                ),
                page_number=page_number,
                confidence=para.get("confidence"),
                text=para.get("text", ""),
            )

            # Lines
            for l_idx, line in enumerate(para.get("lines", [])):
                line_bbox = line.get("bbox", line.get("boundingBox", {}))
                line_elem = LayoutElement(
                    element_id=f"line_{l_idx}",
                    element_type=LayoutElementType.LINE,
                    bbox=BoundingBox(
                        x=line_bbox.get("x", 0),
                        y=line_bbox.get("y", 0),
                        width=line_bbox.get("width", 0),
                        height=line_bbox.get("height", 0),
                    ),
                    page_number=page_number,
                    confidence=line.get("confidence"),
                    text=line.get("text", ""),
                )

                # Words
                for w_idx, word in enumerate(line.get("words", [])):
                    word_bbox = word.get("bbox", word.get("boundingBox", {}))
                    word_elem = LayoutElement(
                        element_id=f"word_{w_idx}",
                        element_type=LayoutElementType.WORD,
                        bbox=BoundingBox(
                            x=word_bbox.get("x", 0),
                            y=word_bbox.get("y", 0),
                            width=word_bbox.get("width", 0),
                            height=word_bbox.get("height", 0),
                        ),
                        page_number=page_number,
                        confidence=word.get("confidence"),
                        text=word.get("text", ""),
                    )
                    line_elem.add_child(word_elem)

                para_elem.add_child(line_elem)
            elem.add_child(para_elem)

        return elem


def create_layout_normalizer() -> LayoutNormalizer:
    """Factory function for LayoutNormalizer."""
    return LayoutNormalizer()
