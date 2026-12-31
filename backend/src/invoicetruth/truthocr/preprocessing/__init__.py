"""TruthOCR preprocessing package.

P07-007 — Document Preprocessing & Format Normalization Engine

Public exports for PDF analysis, image preprocessing, and pipeline orchestration.
"""

from __future__ import annotations

from invoicetruth.truthocr.preprocessing.image import (
    ImageInfo,
    ImagePreprocessor,
    PreprocessingResult,
    preprocess_image,
)
from invoicetruth.truthocr.preprocessing.pdf import (
    PageType,
    PDFAnalysisResult,
    PDFAnalyzer,
    PDFPageInfo,
    analyze_pdf,
    extract_pdf_embedded_text,
)
from invoicetruth.truthocr.preprocessing.pipeline import (
    PreprocessedPage,
    PreprocessingPipeline,
    PreprocessingPipelineResult,
    preprocess_document,
)

__all__ = [
    # PDF
    "PDFAnalyzer",
    "PDFPageInfo",
    "PDFAnalysisResult",
    "PageType",
    "analyze_pdf",
    "extract_pdf_embedded_text",
    # Image
    "ImagePreprocessor",
    "ImageInfo",
    "PreprocessingResult",
    "preprocess_image",
    # Pipeline
    "PreprocessedPage",
    "PreprocessingPipelineResult",
    "PreprocessingPipeline",
    "preprocess_document",
]
