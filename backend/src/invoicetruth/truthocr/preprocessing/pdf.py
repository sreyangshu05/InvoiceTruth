"""TruthOCR PDF preprocessing and analysis.

P07-007 — Document Preprocessing & Format Normalization Engine

STATUS: Implemented against the existing backend foundation.

Implements PDF analysis for:
- Embedded selectable text detection
- Scanned image page detection
- Mixed text and image content classification
- Per-page text extractability assessment
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

try:
    import pypdfium2 as pdfium

    PDFIUM_AVAILABLE = True
except ImportError:
    PDFIUM_AVAILABLE = False
    pdfium = None  # type: ignore

from invoicetruth.truthocr.domain.errors import PreprocessingError


class PageType(Enum):
    """Classification of a PDF page."""

    TEXT = "text"  # Has extractable selectable text
    IMAGE = "image"  # Scanned/image-only page
    MIXED = "mixed"  # Both text and images
    EMPTY = "empty"  # No content detected


@dataclass(frozen=True)
class PDFPageInfo:
    """Information about a single PDF page."""

    page_number: int  # 1-based
    page_type: PageType
    has_text: bool
    text_length: int
    image_count: int
    rotation: int  # 0, 90, 180, 270
    width: float
    height: float
    text_blocks: int  # Number of text blocks found


@dataclass(frozen=True)
class PDFAnalysisResult:
    """Complete PDF analysis result."""

    document_id: UUID
    total_pages: int
    pages: list[PDFPageInfo]
    has_embedded_text: bool
    has_scanned_pages: bool
    is_mixed: bool
    recommended_approach: str  # 'embedded', 'ocr', 'hybrid'


class PDFAnalyzer:
    """Analyzes PDF documents to determine processing strategy."""

    def __init__(self) -> None:
        if not PDFIUM_AVAILABLE:
            raise PreprocessingError(
                code="dependency_missing",
                title="PDFium not available",
                detail="PDF analysis requires the pinned pypdfium2 dependency.",
                stage="preprocessing",
                status=503,
            )

    def analyze(self, pdf_bytes: bytes, document_id: UUID) -> PDFAnalysisResult:
        """Analyze a PDF document to determine page types and processing approach.

        Args:
            pdf_bytes: Raw PDF bytes
            document_id: Document identifier for error reporting

        Returns:
            PDFAnalysisResult with per-page classification and recommended approach

        Raises:
            PreprocessingError: If PDF cannot be parsed
        """
        try:
            doc = pdfium.PdfDocument(pdf_bytes)
        except Exception as e:
            raise PreprocessingError(
                code="pdf_parse_failed",
                title="Failed to parse PDF",
                detail=f"Could not open PDF: {e}",
                document_id=str(document_id),
                stage="preprocessing",
            ) from e

        try:
            pages = []
            has_text = False
            has_images = False

            for page_num in range(len(doc)):
                page = doc[page_num]
                page_info = self._analyze_page(page, page_num + 1)
                pages.append(page_info)

                if page_info.has_text:
                    has_text = True
                if page_info.image_count > 0:
                    has_images = True

            # Determine recommended approach
            if has_text and not has_images:
                recommended = "embedded"
            elif has_images and not has_text:
                recommended = "ocr"
            else:
                recommended = "hybrid"

            return PDFAnalysisResult(
                document_id=document_id,
                total_pages=len(doc),
                pages=pages,
                has_embedded_text=has_text,
                has_scanned_pages=has_images,
                is_mixed=has_text and has_images,
                recommended_approach=recommended,
            )
        finally:
            doc.close()

    def _analyze_page(self, page, page_number: int) -> PDFPageInfo:
        """Analyze a single page."""
        rotation = page.get_rotation() * 90
        width, height = page.get_size()
        text_page = page.get_textpage()
        text = text_page.get_text_range()
        text_length = len(text.strip())
        text_blocks = text_page.count_rects()
        image_count = sum(1 for _ in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]))
        text_page.close()

        # Determine page type
        has_text = text_length > 50  # Threshold for meaningful text
        has_images = image_count > 0

        if has_text and has_images:
            page_type = PageType.MIXED
        elif has_text:
            page_type = PageType.TEXT
        elif has_images:
            page_type = PageType.IMAGE
        else:
            page_type = PageType.EMPTY

        return PDFPageInfo(
            page_number=page_number,
            page_type=page_type,
            has_text=has_text,
            text_length=text_length,
            image_count=image_count,
            rotation=rotation,
            width=width,
            height=height,
            text_blocks=text_blocks,
        )

    def extract_embedded_text(self, pdf_bytes: bytes) -> list[tuple[int, str]]:
        """Extract embedded text from all pages.

        Args:
            pdf_bytes: Raw PDF bytes

        Returns:
            List of (page_number, text) tuples
        """
        doc = pdfium.PdfDocument(pdf_bytes)
        try:
            results = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                text_page = page.get_textpage()
                text = text_page.get_text_range()
                results.append((page_num + 1, text))
                text_page.close()
            return results
        finally:
            doc.close()


def analyze_pdf(pdf_bytes: bytes, document_id: UUID) -> PDFAnalysisResult:
    """Convenience function for PDF analysis."""
    analyzer = PDFAnalyzer()
    return analyzer.analyze(pdf_bytes, document_id)


def extract_pdf_embedded_text(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Convenience function for embedded text extraction."""
    analyzer = PDFAnalyzer()
    return analyzer.extract_embedded_text(pdf_bytes)
