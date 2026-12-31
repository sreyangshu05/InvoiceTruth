"""PDF embedded text extraction provider backed by PDFium."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from invoicetruth.truthocr.preprocessing.pdf import (
    PDFIUM_AVAILABLE,
    extract_pdf_embedded_text,
)
from invoicetruth.truthocr.providers.base import (
    ProviderCapability,
    ProviderConfigurationError,
    ProviderError,
    ProviderHealth,
    TextExtractionPageResult,
    TextExtractionProvider,
    TextExtractionResult,
)


class PDFTextProvider(TextExtractionProvider):
    """Extract selectable embedded text from PDF documents using PDFium."""

    def __init__(
        self,
        *,
        timeout_seconds: int = 120,
        max_retries: int = 0,
        options: dict[str, Any] | None = None,
    ) -> None:
        if not PDFIUM_AVAILABLE:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initialize",
                details={"reason": "pypdfium2 dependency is unavailable"},
            )
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._options = options or {}

    @property
    def provider_name(self) -> str:
        return "pdf_text"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name=self.provider_name,
            stage="text_extraction",
            supported_formats=frozenset({"application/pdf"}),
            max_file_size_bytes=50 * 1024 * 1024,
            max_pages=200,
            supported_languages=frozenset({"en"}),
            provides_bounding_boxes=False,
            provides_confidence=False,
            provides_layout_analysis=False,
            estimated_cost_per_page="0",
            cost_currency="USD",
        )

    async def extract_embedded_text(
        self,
        pdf_bytes: bytes,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> TextExtractionResult:
        started = time.monotonic()
        try:
            raw_pages = extract_pdf_embedded_text(pdf_bytes)
        except Exception as exc:
            raise ProviderError(
                f"Embedded PDF text extraction failed: {exc}",
                provider=self.provider_name,
                operation="extract_embedded_text",
                error_class=type(exc).__name__,
                retryable=False,
            ) from exc

        pages = [
            TextExtractionPageResult(
                page_number=page_number,
                text=page_text,
                has_text=bool(page_text and page_text.strip()),
                extraction_method="embedded",
            )
            for page_number, page_text in raw_pages
        ]
        return TextExtractionResult(
            pages=pages,
            provider=self.provider_name,
            total_pages=len(pages),
            pages_with_text=sum(1 for p in pages if p.has_text),
            processing_time_ms=int((time.monotonic() - started) * 1000),
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=PDFIUM_AVAILABLE,
            latency_ms=0,
            error_rate=0.0,
            last_check=datetime.now(UTC).isoformat(),
            details={"pdfium_available": PDFIUM_AVAILABLE},
        )
