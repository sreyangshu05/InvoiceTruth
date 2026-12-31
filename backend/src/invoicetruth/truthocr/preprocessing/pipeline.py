"""TruthOCR preprocessing pipeline orchestration.

P07-007 — Document Preprocessing & Format Normalization Engine

STATUS: Implemented against the existing backend foundation.

Orchestrates preprocessing for supported document formats:
- PDF: Analysis + embedded text extraction + per-page image preprocessing
- JPEG/PNG/TIFF: Image preprocessing (orientation, deskew, contrast, etc.)

Determines optimal processing strategy per page/document.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from uuid import UUID

import pypdfium2 as pdfium

from invoicetruth.truthocr.domain.errors import PreprocessingError, UnsupportedFormatError
from invoicetruth.truthocr.preprocessing.image import (
    ImagePreprocessor,
)
from invoicetruth.truthocr.preprocessing.image import (
    PreprocessingResult as ImagePreprocessingResult,
)
from invoicetruth.truthocr.preprocessing.pdf import (
    PageType,
    PDFAnalysisResult,
    analyze_pdf,
    extract_pdf_embedded_text,
)


@dataclass(frozen=True)
class PreprocessedPage:
    """A preprocessed page ready for OCR."""

    page_number: int
    image_bytes: bytes
    content_type: str
    source_type: str  # 'pdf_page', 'image_file'
    original_page_type: PageType | None = None
    has_embedded_text: bool = False
    embedded_text: str | None = None
    preprocessing: ImagePreprocessingResult | None = None


@dataclass(frozen=True)
class PreprocessingPipelineResult:
    """Complete preprocessing result for a document."""

    document_id: UUID
    pages: list[PreprocessedPage]
    pdf_analysis: PDFAnalysisResult | None
    recommended_strategy: str  # 'embedded', 'ocr', 'hybrid'
    total_pages: int
    pages_with_text: int
    pages_needing_ocr: int
    warnings: list[str]


class PreprocessingPipeline:
    """Orchestrates document preprocessing for OCR."""

    def __init__(
        self,
        *,
        target_dpi: int = 300,
        max_dimension: int = 4000,
        auto_orient: bool = True,
        deskew: bool = True,
        enhance_contrast: bool = True,
        denoise: bool = False,
        binarize: bool = False,
        extract_embedded_text: bool = True,
    ) -> None:
        self.target_dpi = target_dpi
        self.max_dimension = max_dimension
        self.auto_orient = auto_orient
        self.deskew = deskew
        self.enhance_contrast = enhance_contrast
        self.denoise = denoise
        self.binarize = binarize
        self.extract_embedded_text = extract_embedded_text

        self._image_preprocessor = ImagePreprocessor(
            target_dpi=target_dpi,
            max_dimension=max_dimension,
            auto_orient=auto_orient,
            deskew=deskew,
            enhance_contrast=enhance_contrast,
            denoise=denoise,
            binarize=binarize,
        )

    def process(
        self, document_bytes: bytes, content_type: str, document_id: UUID
    ) -> PreprocessingPipelineResult:
        """Process a document for OCR.

        Args:
            document_bytes: Raw document bytes
            content_type: MIME type
            document_id: Document identifier

        Returns:
            PreprocessingPipelineResult with all pages ready for OCR
        """
        content_type = content_type.lower()

        if content_type == "application/pdf":
            return self._process_pdf(document_bytes, document_id)
        elif content_type in ("image/jpeg", "image/png", "image/tiff"):
            return self._process_image(document_bytes, content_type, document_id)
        else:
            raise UnsupportedFormatError(
                content_type=content_type,
                document_id=str(document_id),
            )

    def _process_pdf(self, pdf_bytes: bytes, document_id: UUID) -> PreprocessingPipelineResult:
        """Process a PDF document."""
        # Analyze PDF structure
        pdf_analysis = analyze_pdf(pdf_bytes, document_id)

        # Extract embedded text if available
        embedded_texts = {}
        if self.extract_embedded_text and pdf_analysis.has_embedded_text:
            try:
                for page_num, text in extract_pdf_embedded_text(pdf_bytes):
                    embedded_texts[page_num] = text
            except Exception:
                # Embedded text extraction failed, continue without
                pass

        # Render each page as image for OCR
        pages = []
        warnings = []

        try:
            doc = pdfium.PdfDocument(pdf_bytes)

            for page_num in range(len(doc)):
                page = doc[page_num]
                page_info = pdf_analysis.pages[page_num]

                # Bound rasterization before rendering untrusted PDF pages.
                width, height = page.get_size()
                scale = self.target_dpi / 72
                if width <= 0 or height <= 0 or width * scale * height * scale > 36_000_000:
                    raise ValueError("PDF page exceeds the local rendering pixel limit")
                bitmap = page.render(scale=scale)
                output = io.BytesIO()
                bitmap.to_pil().save(output, format="PNG")
                img_bytes = output.getvalue()

                # Preprocess the rendered image
                preprocessing = self._image_preprocessor.preprocess(img_bytes, document_id)

                # Get embedded text if available
                embedded_text = embedded_texts.get(page_num + 1)
                has_embedded = bool(embedded_text and embedded_text.strip())

                pages.append(
                    PreprocessedPage(
                        page_number=page_num + 1,
                        image_bytes=preprocessing.processed_bytes,
                        content_type="image/png",
                        source_type="pdf_page",
                        original_page_type=page_info.page_type,
                        has_embedded_text=has_embedded,
                        embedded_text=embedded_text if has_embedded else None,
                        preprocessing=preprocessing,
                    )
                )

            doc.close()

        except Exception as e:
            raise PreprocessingError(
                code="pdf_render_failed",
                title="Failed to render PDF pages",
                detail=f"Could not render PDF: {type(e).__name__}",
                document_id=str(document_id),
                stage="preprocessing",
            ) from e

        # Count pages
        pages_with_text = sum(1 for p in pages if p.has_embedded_text)
        pages_needing_ocr = sum(
            1
            for p in pages
            if p.original_page_type in (PageType.IMAGE, PageType.MIXED, PageType.EMPTY)
        )

        return PreprocessingPipelineResult(
            document_id=document_id,
            pages=pages,
            pdf_analysis=pdf_analysis,
            recommended_strategy=pdf_analysis.recommended_approach,
            total_pages=len(pages),
            pages_with_text=pages_with_text,
            pages_needing_ocr=pages_needing_ocr,
            warnings=warnings,
        )

    def _process_image(
        self, image_bytes: bytes, content_type: str, document_id: UUID
    ) -> PreprocessingPipelineResult:
        """Process a single image file."""
        preprocessing = self._image_preprocessor.preprocess(image_bytes, document_id)

        page = PreprocessedPage(
            page_number=1,
            image_bytes=preprocessing.processed_bytes,
            content_type=content_type,
            source_type="image_file",
            original_page_type=PageType.IMAGE,
            has_embedded_text=False,
            preprocessing=preprocessing,
        )

        return PreprocessingPipelineResult(
            document_id=document_id,
            pages=[page],
            pdf_analysis=None,
            recommended_strategy="ocr",
            total_pages=1,
            pages_with_text=0,
            pages_needing_ocr=1,
            warnings=preprocessing.warnings,
        )


def preprocess_document(
    document_bytes: bytes,
    content_type: str,
    document_id: UUID,
    *,
    target_dpi: int = 300,
    max_dimension: int = 4000,
    auto_orient: bool = True,
    deskew: bool = True,
    enhance_contrast: bool = True,
    denoise: bool = False,
    binarize: bool = False,
    extract_embedded_text: bool = True,
) -> PreprocessingPipelineResult:
    """Convenience function for document preprocessing."""
    pipeline = PreprocessingPipeline(
        target_dpi=target_dpi,
        max_dimension=max_dimension,
        auto_orient=auto_orient,
        deskew=deskew,
        enhance_contrast=enhance_contrast,
        denoise=denoise,
        binarize=binarize,
        extract_embedded_text=extract_embedded_text,
    )
    return pipeline.process(document_bytes, content_type, document_id)
