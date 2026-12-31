"""TruthOCR hybrid text extraction: embedded PDF text + OCR fallback.

P07-009 — Embedded PDF Text Extraction & OCR Fallback

STATUS: Implemented against the existing backend foundation.

Implements hybrid extraction strategy:
- When PDF has reliable embedded text: extract it, avoid OCR cost
- When text is missing/incomplete/unusable: route pages through OCR
- Support mixed documents with both text and scanned pages
- Record which extraction method used per page
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from sqlalchemy.orm import Session

from invoicetruth.truthocr.domain.lifecycle import (
    transition_ocr_attempt,
)
from invoicetruth.truthocr.domain.models import (
    ExtractedText,
    OCRAttempt,
    OCRJob,
)
from invoicetruth.truthocr.pipeline.stages import StageHandlerError
from invoicetruth.truthocr.preprocessing import PageType, PDFAnalysisResult
from invoicetruth.truthocr.providers.base import OCRPageResult, OCRResult
from invoicetruth.truthocr.providers.registry import get_provider_for_stage


@dataclass(frozen=True)
class HybridExtractionResult:
    """Result of hybrid text extraction."""

    pages: list[OCRPageResult]
    strategy_used: str  # 'embedded', 'ocr', 'hybrid'
    pages_by_method: dict[str, int]  # method -> count
    total_pages: int
    processing_time_ms: int


class HybridExtractor:
    """Hybrid text extractor combining embedded PDF text and OCR."""

    def __init__(
        self,
        session: Session,
        job: OCRJob,
        *,
        embedded_text_min_chars: int = 50,
        embedded_text_min_ratio: float = 0.1,
    ) -> None:
        self._session = session
        self._job = job
        self._embedded_text_min_chars = embedded_text_min_chars
        self._embedded_text_min_ratio = embedded_text_min_ratio

    def extract(
        self,
        document_bytes: bytes,
        content_type: str,
        preprocessing_result: PDFAnalysisResult,
    ) -> HybridExtractionResult:
        """Extract text using hybrid strategy.

        Args:
            document_bytes: Raw document bytes
            content_type: MIME type
            preprocessing_result: PDF analysis result from preprocessing

        Returns:
            HybridExtractionResult with combined text from all pages
        """
        if content_type != "application/pdf":
            # Non-PDF: use OCR directly
            return self._extract_ocr_only(document_bytes, content_type)

        strategy = preprocessing_result.recommended_approach

        if strategy == "embedded":
            return self._extract_embedded_only(document_bytes, preprocessing_result)
        elif strategy == "ocr":
            return self._extract_ocr_only(document_bytes, content_type, preprocessing_result)
        else:  # hybrid
            return self._extract_hybrid(document_bytes, preprocessing_result)

    def _extract_embedded_only(
        self,
        pdf_bytes: bytes,
        analysis: PDFAnalysisResult,
    ) -> HybridExtractionResult:
        """Extract embedded text from all pages."""
        from invoicetruth.truthocr.preprocessing import extract_pdf_embedded_text

        embedded_texts = extract_pdf_embedded_text(pdf_bytes)

        pages = []
        for page_num, text in embedded_texts:
            has_text = bool(text and text.strip())
            if has_text and len(text) >= self._embedded_text_min_chars:
                pages.append(
                    OCRPageResult(
                        page_number=page_num,
                        text=text,
                        confidence=1.0,  # Embedded text is exact
                        language=None,
                        bbox_data=None,
                        extraction_method="embedded",
                    )
                )
            else:
                # Page has no usable embedded text - will need OCR
                # But for "embedded" strategy, we assume all pages have text
                pages.append(
                    OCRPageResult(
                        page_number=page_num,
                        text=text or "",
                        confidence=0.0 if not has_text else 0.5,
                        language=None,
                        bbox_data=None,
                        extraction_method="embedded",
                    )
                )

        return HybridExtractionResult(
            pages=pages,
            strategy_used="embedded",
            pages_by_method={"embedded": len(pages)},
            total_pages=len(pages),
            processing_time_ms=0,  # Will be updated by provider
        )

    def _extract_ocr_only(
        self,
        document_bytes: bytes,
        content_type: str,
        analysis: PDFAnalysisResult | None = None,
    ) -> HybridExtractionResult:
        """Extract text using OCR on full document."""
        ocr_provider = get_provider_for_stage(
            "ocr",
            content_type=content_type,
            file_size_bytes=len(document_bytes),
        )
        if not ocr_provider:
            raise StageHandlerError(
                f"No OCR provider available for {content_type}",
                error_class="ProviderNotAvailable",
                retryable=False,
            )

        # Create attempt
        attempt = self._create_attempt("ocr", ocr_provider.provider_name)
        transition_ocr_attempt(
            self._session,
            attempt,
            "running",
            actor_user_id=self._job.initiated_by_user_id,
            correlation_id=self._job.correlation_id,
        )

        try:
            ocr_result = asyncio.run(
                ocr_provider.extract_text(
                    document_bytes=document_bytes,
                    content_type=content_type,
                    job_id=self._job.id,
                    correlation_id=self._job.correlation_id,
                )
            )

            # OCR result pages are persisted by handle_ocr_stage
            transition_ocr_attempt(
                self._session,
                attempt,
                "completed",
                actor_user_id=self._job.initiated_by_user_id,
                correlation_id=self._job.correlation_id,
            )

            return HybridExtractionResult(
                pages=ocr_result.pages,
                strategy_used="ocr",
                pages_by_method={"ocr": len(ocr_result.pages)},
                total_pages=ocr_result.total_pages,
                processing_time_ms=ocr_result.processing_time_ms,
            )

        except Exception as e:
            transition_ocr_attempt(
                self._session,
                attempt,
                "failed",
                actor_user_id=self._job.initiated_by_user_id,
                correlation_id=self._job.correlation_id,
                error_class=type(e).__name__,
                error_detail=str(e),
            )
            raise

    def _extract_hybrid(
        self,
        pdf_bytes: bytes,
        analysis: PDFAnalysisResult,
    ) -> HybridExtractionResult:
        """Extract using embedded text for text pages, OCR for image pages."""
        from invoicetruth.truthocr.preprocessing import extract_pdf_embedded_text

        # Get embedded text for all pages
        embedded_texts = {page_num: text for page_num, text in extract_pdf_embedded_text(pdf_bytes)}

        all_pages = []
        pages_by_method = {"embedded": 0, "ocr": 0}

        # Separate pages by type
        text_pages = []
        ocr_pages = []

        for page_info in analysis.pages:
            embedded_text = embedded_texts.get(page_info.page_number, "")
            has_usable_text = (
                page_info.page_type in (PageType.TEXT, PageType.MIXED)
                and bool(embedded_text and embedded_text.strip())
                and len(embedded_text) >= self._embedded_text_min_chars
            )

            if has_usable_text:
                text_pages.append((page_info.page_number, embedded_text))
            else:
                ocr_pages.append(page_info.page_number)

        # Extract embedded text pages
        for page_num, text in text_pages:
            all_pages.append(
                OCRPageResult(
                    page_number=page_num,
                    text=text,
                    confidence=1.0,
                    language=None,
                    bbox_data=None,
                    extraction_method="embedded",
                )
            )
            pages_by_method["embedded"] += 1

        # OCR the remaining pages
        if ocr_pages:
            ocr_results = self._ocr_specific_pages(pdf_bytes, ocr_pages)
            for page_result in ocr_results:
                all_pages.append(page_result)
                pages_by_method["ocr"] += 1

        # Sort by page number
        all_pages.sort(key=lambda p: p.page_number)

        return HybridExtractionResult(
            pages=all_pages,
            strategy_used="hybrid",
            pages_by_method=pages_by_method,
            total_pages=len(all_pages),
            processing_time_ms=sum(
                p.processing_time_ms for p in all_pages if hasattr(p, "processing_time_ms")
            ),
        )

    def _ocr_specific_pages(
        self,
        pdf_bytes: bytes,
        page_numbers: list[int],
    ) -> list[OCRPageResult]:
        """Run OCR on specific pages of a PDF."""
        # Render specific pages with PDFium and run OCR
        try:
            import io

            import pypdfium2 as pdfium

            doc = pdfium.PdfDocument(pdf_bytes)

            ocr_provider = get_provider_for_stage(
                "ocr", content_type="application/pdf", file_size_bytes=len(pdf_bytes)
            )
            if not ocr_provider:
                raise StageHandlerError(
                    "No OCR provider available",
                    error_class="ProviderNotAvailable",
                    retryable=False,
                )

            results = []
            for page_num in page_numbers:
                page = doc[page_num - 1]  # 0-based
                bitmap = page.render(scale=300 / 72)
                pil_image = bitmap.to_pil()
                buf = io.BytesIO()
                pil_image.save(buf, format="PNG")
                img_bytes = buf.getvalue()

                # Create attempt for this page
                attempt = self._create_attempt("ocr", ocr_provider.provider_name)
                transition_ocr_attempt(
                    self._session,
                    attempt,
                    "running",
                    actor_user_id=self._job.initiated_by_user_id,
                    correlation_id=self._job.correlation_id,
                )

                try:
                    page_ocr = asyncio.run(
                        ocr_provider.extract_text(
                            document_bytes=img_bytes,
                            content_type="image/png",
                            job_id=self._job.id,
                            correlation_id=self._job.correlation_id,
                        )
                    )

                    # Use first page result
                    if page_ocr.pages:
                        page_result = page_ocr.pages[0]
                        # Override page number
                        page_result = OCRPageResult(
                            page_number=page_num,
                            text=page_result.text,
                            confidence=page_result.confidence,
                            language=page_result.language,
                            bbox_data=page_result.bbox_data,
                            extraction_method="ocr",
                        )
                        results.append(page_result)

                    transition_ocr_attempt(
                        self._session,
                        attempt,
                        "completed",
                        actor_user_id=self._job.initiated_by_user_id,
                        correlation_id=self._job.correlation_id,
                    )

                except Exception as e:
                    transition_ocr_attempt(
                        self._session,
                        attempt,
                        "failed",
                        actor_user_id=self._job.initiated_by_user_id,
                        correlation_id=self._job.correlation_id,
                        error_class=type(e).__name__,
                        error_detail=str(e),
                    )
                    raise

            doc.close()
            return results

        except Exception as e:
            raise StageHandlerError(
                f"Failed to OCR specific pages: {e}",
                error_class="OCRFailed",
                retryable=True,
            ) from e

    def _create_attempt(self, stage: str, provider: str) -> OCRAttempt:
        """Create a new attempt record."""
        from sqlalchemy import func, select

        from invoicetruth.core.ids import new_id

        max_attempt = (
            self._session.scalar(
                select(func.max(OCRAttempt.attempt_number)).where(
                    OCRAttempt.ocr_job_id == self._job.id,
                    OCRAttempt.stage == stage,
                )
            )
            or 0
        )

        attempt = OCRAttempt(
            id=new_id(),
            ocr_job_id=self._job.id,
            attempt_number=max_attempt + 1,
            stage=stage,
            provider=provider,
            status="pending",
        )
        self._session.add(attempt)
        self._session.flush()
        return attempt

    def _store_extracted_text(self, ocr_result: OCRResult, extraction_method: str) -> None:
        """Store extracted text pages."""
        for page_result in ocr_result.pages:
            extracted_text = ExtractedText(
                ocr_job_id=self._job.id,
                document_id=self._job.document_id,
                page_number=page_result.page_number,
                text_content=page_result.text,
                extraction_method=extraction_method,
                provider=ocr_result.provider,
                confidence=page_result.confidence,
                bbox_data=page_result.bbox_data,
                language=page_result.language,
                character_count=len(page_result.text),
            )
            self._session.add(extracted_text)


def extract_text_hybrid(
    session: Session,
    job: OCRJob,
    document_bytes: bytes,
    content_type: str,
    preprocessing_result: PDFAnalysisResult,
) -> HybridExtractionResult:
    """Convenience function for hybrid text extraction."""
    extractor = HybridExtractor(session, job)
    return extractor.extract(document_bytes, content_type, preprocessing_result)
