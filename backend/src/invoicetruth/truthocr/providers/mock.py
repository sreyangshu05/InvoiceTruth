"""Mock provider implementations for development and testing.

P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture

STATUS: Implemented against the existing backend foundation.

Provides deterministic mock implementations of all provider interfaces
for pipeline validation without external dependencies.

NOT FOR PRODUCTION USE. Production requires approved provider adapters.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import UUID

from invoicetruth.truthocr.providers.base import (
    ClassificationProvider,
    ClassificationResult,
    ExtractionProvider,
    ExtractionResult,
    LayoutAnalysisProvider,
    LayoutAnalysisResult,
    OCRPageResult,
    OCRProvider,
    OCRResult,
    ProviderCapability,
    ProviderError,
    ProviderHealth,
    TextExtractionPageResult,
    TextExtractionProvider,
    TextExtractionResult,
)


class MockOCRProvider(OCRProvider):
    """Mock OCR provider for development/testing.

    Returns deterministic mock results based on document content.
    """

    def __init__(
        self,
        *,
        delay_seconds: float = 0.1,
        fail_rate: float = 0.0,
        error_class: str | None = None,
    ) -> None:
        self._delay = delay_seconds
        self._fail_rate = fail_rate
        self._error_class = error_class
        self._call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock_ocr"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="mock_ocr",
            stage="ocr",
            supported_formats=frozenset(
                {
                    "application/pdf",
                    "image/jpeg",
                    "image/png",
                    "image/tiff",
                }
            ),
            max_file_size_bytes=50 * 1024 * 1024,  # 50 MB
            max_pages=100,
            supported_languages=frozenset({"en", "de", "fr", "es", "it"}),
            provides_bounding_boxes=True,
            provides_confidence=True,
            provides_layout_analysis=False,
            estimated_cost_per_page="0.001",
            cost_currency="USD",
        )

    async def extract_text(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> OCRResult:
        self._call_count += 1

        # Simulate processing delay
        await asyncio.sleep(self._delay)

        # Simulate failures if configured
        import random

        if self._fail_rate > 0 and random.random() < self._fail_rate:
            raise ProviderError(
                "Mock OCR failure",
                provider=self.provider_name,
                operation="extract_text",
                error_class=self._error_class or "MockFailure",
                retryable=True,
            )

        # Determine number of pages (mock: 1-3 pages based on file size)
        num_pages = min(max(1, len(document_bytes) // 10000), 3)

        pages = []
        for i in range(1, num_pages + 1):
            # Generate mock text based on page number
            mock_text = self._generate_mock_page_text(i, document_bytes)
            pages.append(
                OCRPageResult(
                    page_number=i,
                    text=mock_text,
                    confidence=0.92 + (i * 0.01),  # Slightly varying confidence
                    language="en",
                    bbox_data=self._generate_mock_bboxes(mock_text),
                    extraction_method="ocr",
                )
            )

        return OCRResult(
            pages=pages,
            provider=self.provider_name,
            model_version="mock-v1.0",
            total_pages=num_pages,
            processing_time_ms=int(self._delay * 1000),
            cost_estimate=str(num_pages * 0.001),
            cost_currency="USD",
            request_id=f"mock-req-{job_id.hex[:8]}",
            raw_response_ref=None,
        )

    def _generate_mock_page_text(self, page_num: int, document_bytes: bytes) -> str:
        """Generate deterministic mock text for a page."""
        # Use first few bytes as seed for deterministic content
        seed = sum(document_bytes[:100]) + page_num * 1000

        if page_num == 1:
            return f"""INVOICE

Invoice Number: INV-{seed:06d}
Date: 2026-01-15
Due Date: 2026-02-14

From: Acme Corporation
123 Business Ave
San Francisco, CA 94102
Tax ID: US12345678

To: Global Industries Inc.
456 Commerce Blvd
New York, NY 10001
Tax ID: US87654321

Description                    Qty    Unit Price    Amount
Professional Services          10     $150.00       $1,500.00
Software License               5      $299.00       $1,495.00
Support Package                1      $500.00       $500.00

Subtotal:                                             $3,495.00
Tax (8.5%):                                           $297.08
Total:                                               $3,792.08

Payment Terms: Net 30
"""
        elif page_num == 2:
            return f"""Page {page_num} - Additional Details

Purchase Order Reference: PO-{seed:06d}
Contract Reference: CT-{seed:06d}

Terms and Conditions:
1. Payment due within 30 days of invoice date
2. Late payments subject to 1.5% monthly interest
3. All disputes must be submitted in writing within 10 days

Contact: billing@acmecorp.com
Phone: +1-555-0123
"""
        else:
            return f"""Page {page_num} - Continuation

Additional line items or notes would appear here.
Document hash seed: {seed}
"""

    def _generate_mock_bboxes(self, text: str) -> dict[str, Any]:
        """Generate mock bounding box data."""
        lines = text.strip().split("\n")
        blocks = []
        y = 100
        for i, line in enumerate(lines):
            if line.strip():
                blocks.append(
                    {
                        "block_id": i,
                        "bbox": {"x": 100, "y": y, "width": 400, "height": 20},
                        "text": line,
                        "confidence": 0.92,
                    }
                )
                y += 25
        return {"blocks": blocks, "page_width": 612, "page_height": 792}

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=int(self._delay * 1000),
            error_rate=0.0,
            last_check=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            details={"call_count": self._call_count},
        )


class MockTextExtractionProvider(TextExtractionProvider):
    """Mock embedded PDF text extraction provider."""

    def __init__(self, *, delay_seconds: float = 0.05) -> None:
        self._delay = delay_seconds
        self._call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock_text_extraction"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="mock_text_extraction",
            stage="text_extraction",
            supported_formats=frozenset({"application/pdf"}),
            max_file_size_bytes=100 * 1024 * 1024,  # 100 MB
            max_pages=500,
            supported_languages=None,
            provides_bounding_boxes=False,
            provides_confidence=False,
            provides_layout_analysis=False,
            estimated_cost_per_page="0.0001",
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
        self._call_count += 1
        await asyncio.sleep(self._delay)

        # Mock: 50% chance PDF has embedded text
        import random

        has_text = random.random() > 0.5

        num_pages = min(max(1, len(pdf_bytes) // 10000), 3)
        pages = []

        for i in range(1, num_pages + 1):
            if has_text:
                text = f"[Embedded text from page {i}]\n" + self._generate_mock_embedded_text(i)
            else:
                text = ""

            pages.append(
                TextExtractionPageResult(
                    page_number=i,
                    text=text,
                    has_text=has_text and bool(text.strip()),
                    extraction_method="embedded",
                )
            )

        return TextExtractionResult(
            pages=pages,
            provider=self.provider_name,
            total_pages=num_pages,
            pages_with_text=sum(1 for p in pages if p.has_text),
            processing_time_ms=int(self._delay * 1000),
        )

    def _generate_mock_embedded_text(self, page_num: int) -> str:
        return f"""INVOICE INV-{page_num:06d}
Date: 2026-01-15
Total: $3,792.08
Vendor: Acme Corporation
"""

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=int(self._delay * 1000),
            error_rate=0.0,
            last_check=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            details={"call_count": self._call_count},
        )


class MockClassificationProvider(ClassificationProvider):
    """Mock document classification provider."""

    def __init__(self, *, delay_seconds: float = 0.05) -> None:
        self._delay = delay_seconds
        self._call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock_classification"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="mock_classification",
            stage="classification",
            supported_formats=frozenset({"text/plain"}),  # Operates on text
            max_file_size_bytes=10 * 1024 * 1024,
            max_pages=None,
            supported_languages=frozenset({"en", "de", "fr", "es"}),
            provides_bounding_boxes=False,
            provides_confidence=True,
            provides_layout_analysis=False,
            estimated_cost_per_page="0.0005",
            cost_currency="USD",
        )

    async def classify(
        self,
        text_pages: list[str],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ClassificationResult:
        self._call_count += 1
        await asyncio.sleep(self._delay)

        # Simple keyword-based classification
        full_text = "\n".join(text_pages).lower()

        if "invoice" in full_text and "total" in full_text:
            predicted_type = "sales_invoice"
            confidence = 0.95
            signals = {"keywords": ["invoice", "total", "subtotal", "tax"]}
        elif "purchase order" in full_text or "po number" in full_text:
            predicted_type = "purchase_order"
            confidence = 0.90
            signals = {"keywords": ["purchase order", "po number"]}
        elif "receipt" in full_text and "payment" in full_text:
            predicted_type = "receipt"
            confidence = 0.88
            signals = {"keywords": ["receipt", "payment", "paid"]}
        elif "bank statement" in full_text or "account statement" in full_text:
            predicted_type = "bank_statement"
            confidence = 0.92
            signals = {"keywords": ["bank statement", "account", "balance"]}
        else:
            predicted_type = "unknown"
            confidence = 0.30
            signals = {"keywords": []}

        return ClassificationResult(
            predicted_type=predicted_type,
            confidence=confidence,
            signals=signals,
            provider=self.provider_name,
            model_version="mock-v1.0",
            processing_time_ms=int(self._delay * 1000),
            request_id=f"mock-classify-{job_id.hex[:8]}",
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=int(self._delay * 1000),
            error_rate=0.0,
            last_check=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            details={"call_count": self._call_count},
        )


class MockExtractionProvider(ExtractionProvider):
    """Mock structured field extraction provider."""

    def __init__(self, *, delay_seconds: float = 0.1) -> None:
        self._delay = delay_seconds
        self._call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock_extraction"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="mock_extraction",
            stage="extraction",
            supported_formats=frozenset({"text/plain"}),
            max_file_size_bytes=10 * 1024 * 1024,
            max_pages=None,
            supported_languages=frozenset({"en"}),
            provides_bounding_boxes=True,
            provides_confidence=True,
            provides_layout_analysis=False,
            estimated_cost_per_page="0.002",
            cost_currency="USD",
        )

    async def extract(
        self,
        text_pages: list[str],
        schema: dict[str, Any],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ExtractionResult:
        self._call_count += 1
        await asyncio.sleep(self._delay)

        full_text = "\n".join(text_pages)

        # Extract based on schema properties (simplified)
        schema_name = schema.get("title", "unknown")
        extraction_data = self._mock_extract(full_text, schema_name)

        # Generate field provenance
        field_provenance = {}
        for field_name in extraction_data.keys():
            field_provenance[field_name] = {
                "page": 1,
                "bbox": {"x": 100, "y": 200, "width": 300, "height": 20},
                "snippet": self._find_snippet(full_text, field_name),
                "confidence": 0.90,
            }

        return ExtractionResult(
            extraction_data=extraction_data,
            field_provenance=field_provenance,
            provider=self.provider_name,
            model_version="mock-v1.0",
            processing_time_ms=int(self._delay * 1000),
            cost_estimate="0.005",
            cost_currency="USD",
            request_id=f"mock-extract-{job_id.hex[:8]}",
            raw_response_ref=None,
        )

    def _mock_extract(self, text: str, schema_name: str) -> dict[str, Any]:
        """Generate mock extraction based on schema."""
        if "invoice" in schema_name.lower():
            return {
                "invoice_number": "INV-123456",
                "invoice_date": "2026-01-15",
                "due_date": "2026-02-14",
                "supplier_name": "Acme Corporation",
                "supplier_address": "123 Business Ave, San Francisco, CA 94102",
                "supplier_tax_id": "US12345678",
                "customer_name": "Global Industries Inc.",
                "customer_address": "456 Commerce Blvd, New York, NY 10001",
                "customer_tax_id": "US87654321",
                "currency": "USD",
                "line_items": [
                    {
                        "description": "Professional Services",
                        "quantity": "10",
                        "unit": "hours",
                        "unit_price": "150.00",
                        "tax_rate": "0.085",
                        "line_total": "1500.00",
                    },
                    {
                        "description": "Software License",
                        "quantity": "5",
                        "unit": "licenses",
                        "unit_price": "299.00",
                        "tax_rate": "0.085",
                        "line_total": "1495.00",
                    },
                    {
                        "description": "Support Package",
                        "quantity": "1",
                        "unit": "year",
                        "unit_price": "500.00",
                        "tax_rate": "0.085",
                        "line_total": "500.00",
                    },
                ],
                "subtotal": "3495.00",
                "tax_amount": "297.08",
                "total": "3792.08",
                "payment_terms": "Net 30",
                "purchase_order_reference": "PO-789012",
            }
        elif "purchase_order" in schema_name.lower():
            return {
                "po_number": "PO-789012",
                "po_date": "2026-01-10",
                "supplier_name": "Acme Corporation",
                "buyer_name": "Global Industries Inc.",
                "currency": "USD",
                "line_items": [
                    {
                        "description": "Professional Services",
                        "quantity": "10",
                        "unit": "hours",
                        "unit_price": "150.00",
                        "line_total": "1500.00",
                    }
                ],
                "total": "1500.00",
            }
        else:
            return {"document_type": schema_name, "raw_text_length": len(text)}

    def _find_snippet(self, text: str, field_name: str) -> str:
        """Find a text snippet near the field value."""
        # Simplified: return first 100 chars
        return text[:100] + "..." if len(text) > 100 else text

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=int(self._delay * 1000),
            error_rate=0.0,
            last_check=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            details={"call_count": self._call_count},
        )


class MockLayoutProvider(LayoutAnalysisProvider):
    """Mock layout analysis provider."""

    def __init__(self, *, delay_seconds: float = 0.05) -> None:
        self._delay = delay_seconds
        self._call_count = 0

    @property
    def provider_name(self) -> str:
        return "mock_layout"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name="mock_layout",
            stage="layout",
            supported_formats=frozenset(
                {"application/pdf", "image/jpeg", "image/png", "image/tiff"}
            ),
            max_file_size_bytes=50 * 1024 * 1024,
            max_pages=100,
            supported_languages=None,
            provides_bounding_boxes=True,
            provides_confidence=False,
            provides_layout_analysis=True,
            estimated_cost_per_page="0.001",
            cost_currency="USD",
        )

    async def analyze_layout(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> LayoutAnalysisResult:
        self._call_count += 1
        await asyncio.sleep(self._delay)

        num_pages = min(max(1, len(document_bytes) // 10000), 3)
        pages = []

        for i in range(1, num_pages + 1):
            pages.append(
                {
                    "page_number": i,
                    "tables": [
                        {
                            "table_id": 1,
                            "bbox": {"x": 100, "y": 300, "width": 400, "height": 200},
                            "rows": 4,
                            "columns": 5,
                            "has_header": True,
                        }
                    ],
                    "columns": 1,
                    "reading_order": ["top_to_bottom", "left_to_right"],
                }
            )

        return LayoutAnalysisResult(
            pages=pages,
            provider=self.provider_name,
            model_version="mock-v1.0",
            processing_time_ms=int(self._delay * 1000),
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=int(self._delay * 1000),
            error_rate=0.0,
            last_check=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            details={"call_count": self._call_count},
        )


def register_mock_providers() -> None:
    """Register all mock providers in the global registry."""
    from invoicetruth.truthocr.providers.base import provider_registry

    provider_registry.register_ocr(MockOCRProvider())
    provider_registry.register_text_extraction(MockTextExtractionProvider())
    provider_registry.register_classification(MockClassificationProvider())
    provider_registry.register_extraction(MockExtractionProvider())
    provider_registry.register_layout(MockLayoutProvider())
