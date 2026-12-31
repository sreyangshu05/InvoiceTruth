"""TruthOCR provider adapter base interfaces.

P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture

STATUS: Implemented against the existing backend foundation.

Defines abstract interfaces for OCR and document intelligence providers.
Core business logic operates through these interfaces; provider implementations
can be replaced without rewriting the domain.

Interfaces:
- OCRProvider: Text extraction from images/PDFs
- TextExtractionProvider: Embedded PDF text extraction
- ClassificationProvider: Document type classification
- ExtractionProvider: Structured field extraction
- LayoutAnalysisProvider: Optional table/layout detection

Provider-neutral configuration, capability discovery, timeout handling,
error mapping, retry eligibility, provider health reporting, safe fallback.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class ProviderCapability:
    """Describes a provider's capabilities for a specific stage."""

    provider_name: str
    stage: str  # 'ocr', 'text_extraction', 'classification', 'extraction', 'layout'
    supported_formats: frozenset[str]  # MIME types
    max_file_size_bytes: int
    max_pages: int | None
    supported_languages: frozenset[str] | None
    provides_bounding_boxes: bool
    provides_confidence: bool
    provides_layout_analysis: bool
    estimated_cost_per_page: str | None  # Decimal string
    cost_currency: str | None


@dataclass(frozen=True)
class ProviderHealth:
    """Provider health status."""

    provider_name: str
    healthy: bool
    latency_ms: int | None
    error_rate: float | None
    last_check: str  # ISO timestamp
    details: dict[str, Any] | None


class ProviderError(Exception):
    """Base exception for provider errors."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        operation: str,
        error_class: str,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.operation = operation
        self.error_class = error_class
        self.retryable = retryable
        self.details = details or {}


class ProviderRateLimitError(ProviderError):
    """Raised when provider rate limit is exceeded."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider rate limit exceeded",
            provider=provider,
            operation=operation,
            error_class="RateLimitExceeded",
            retryable=True,
            details=details or {"retry_after_seconds": retry_after_seconds},
        )
        self.retry_after_seconds = retry_after_seconds


class ProviderTimeoutError(ProviderError):
    """Raised when provider request times out."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        timeout_seconds: int,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            f"Provider {operation} timed out after {timeout_seconds}s",
            provider=provider,
            operation=operation,
            error_class="Timeout",
            retryable=True,
            details=details or {"timeout_seconds": timeout_seconds},
        )
        self.timeout_seconds = timeout_seconds


class ProviderConfigurationError(ProviderError):
    """Raised when provider configuration is invalid."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider configuration error",
            provider=provider,
            operation=operation,
            error_class="ConfigurationError",
            retryable=False,
            details=details,
        )


class ProviderUnavailableError(ProviderError):
    """Raised when provider is temporarily unavailable."""

    def __init__(
        self,
        *,
        provider: str,
        operation: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            "Provider temporarily unavailable",
            provider=provider,
            operation=operation,
            error_class="Unavailable",
            retryable=True,
            details=details,
        )


@dataclass(frozen=True)
class OCRPageResult:
    """Result of OCR on a single page."""

    page_number: int
    text: str
    confidence: float | None  # 0.0-1.0
    language: str | None
    bbox_data: dict[str, Any] | None  # blocks, paragraphs, lines, words with bboxes
    extraction_method: str  # 'ocr' (only for OCR provider)


@dataclass(frozen=True)
class OCRResult:
    """Complete OCR result for a document."""

    pages: list[OCRPageResult]
    provider: str
    model_version: str | None
    total_pages: int
    processing_time_ms: int
    cost_estimate: str | None
    cost_currency: str | None
    request_id: str | None
    raw_response_ref: str | None


@dataclass(frozen=True)
class TextExtractionPageResult:
    """Result of embedded text extraction on a single page."""

    page_number: int
    text: str
    has_text: bool  # True if page had extractable text
    extraction_method: str  # 'embedded'


@dataclass(frozen=True)
class TextExtractionResult:
    """Complete embedded text extraction result."""

    pages: list[TextExtractionPageResult]
    provider: str
    total_pages: int
    pages_with_text: int
    processing_time_ms: int


@dataclass(frozen=True)
class ClassificationResult:
    """Document classification result."""

    predicted_type: str
    confidence: float | None  # 0.0-1.0
    signals: dict[str, Any] | None  # keywords, layout features, etc.
    provider: str
    model_version: str | None
    processing_time_ms: int
    request_id: str | None
    provider_metadata: dict[str, Any] | None = None


@dataclass(frozen=True)
class ExtractionResult:
    """Structured field extraction result."""

    extraction_data: dict[str, Any]  # Conforms to schema
    field_provenance: dict[str, dict[str, Any]]  # field_name -> {page, bbox, snippet, confidence}
    provider: str
    model_version: str | None
    processing_time_ms: int
    cost_estimate: str | None
    cost_currency: str | None
    request_id: str | None
    raw_response_ref: str | None


@dataclass(frozen=True)
class LayoutAnalysisResult:
    """Document layout analysis result."""

    pages: list[dict[str, Any]]  # Per-page layout: tables, columns, reading order
    provider: str
    model_version: str | None
    processing_time_ms: int


class OCRProvider(ABC):
    """Interface for OCR text extraction providers.

    Extracts text from image-based documents (scanned PDFs, images).
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier (e.g., 'aws_textract', 'azure_di', 'mock')."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities for OCR stage."""
        ...

    @abstractmethod
    async def extract_text(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> OCRResult:
        """Extract text from document using OCR.

        Args:
            document_bytes: Raw document bytes
            content_type: MIME type of document
            job_id: Orchestration job ID for tracing
            correlation_id: Request correlation ID
            options: Provider-specific options (language hints, etc.)

        Returns:
            OCRResult with per-page text, confidence, bounding boxes

        Raises:
            ProviderError: On provider failure
            ProviderRateLimitError: On rate limit
            ProviderTimeoutError: On timeout
        """
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health and availability."""
        ...


class TextExtractionProvider(ABC):
    """Interface for embedded PDF text extraction providers.

    Extracts selectable text from PDFs without OCR.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities for text extraction stage."""
        ...

    @abstractmethod
    async def extract_embedded_text(
        self,
        pdf_bytes: bytes,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> TextExtractionResult:
        """Extract embedded text from PDF.

        Args:
            pdf_bytes: Raw PDF bytes
            job_id: Orchestration job ID for tracing
            correlation_id: Request correlation ID
            options: Provider-specific options

        Returns:
            TextExtractionResult with per-page text

        Raises:
            ProviderError: On provider failure
        """
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health and availability."""
        ...


class ClassificationProvider(ABC):
    """Interface for document classification providers.

    Classifies document type from extracted text and/or layout.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities for classification stage."""
        ...

    @abstractmethod
    async def classify(
        self,
        text_pages: list[str],  # Per-page extracted text
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ClassificationResult:
        """Classify document type.

        Args:
            text_pages: List of extracted text per page
            job_id: Orchestration job ID for tracing
            correlation_id: Request correlation ID
            layout_hints: Optional layout information (tables, columns, etc.)
            options: Provider-specific options

        Returns:
            ClassificationResult with predicted type and confidence

        Raises:
            ProviderError: On provider failure
        """
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health and availability."""
        ...


class ExtractionProvider(ABC):
    """Interface for structured field extraction providers.

    Extracts structured financial data from document text using a schema.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities for extraction stage."""
        ...

    @abstractmethod
    async def extract(
        self,
        text_pages: list[str],
        schema: dict[str, Any],  # JSON Schema for extraction
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ExtractionResult:
        """Extract structured fields from document text.

        Args:
            text_pages: List of extracted text per page
            schema: JSON Schema defining expected output structure
            job_id: Orchestration job ID for tracing
            correlation_id: Request correlation ID
            layout_hints: Optional layout information
            options: Provider-specific options

        Returns:
            ExtractionResult with structured data and field provenance

        Raises:
            ProviderError: On provider failure
        """
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health and availability."""
        ...


class LayoutAnalysisProvider(ABC):
    """Interface for document layout analysis providers (optional).

    Detects tables, columns, reading order, and other layout structures.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        ...

    @property
    @abstractmethod
    def capability(self) -> ProviderCapability:
        """Provider capabilities for layout analysis stage."""
        ...

    @abstractmethod
    async def analyze_layout(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> LayoutAnalysisResult:
        """Analyze document layout.

        Args:
            document_bytes: Raw document bytes
            content_type: MIME type
            job_id: Orchestration job ID for tracing
            correlation_id: Request correlation ID
            options: Provider-specific options

        Returns:
            LayoutAnalysisResult with per-page layout structures

        Raises:
            ProviderError: On provider failure
        """
        ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Check provider health and availability."""
        ...


# Provider registry for capability discovery and selection
class ProviderRegistry:
    """Registry for provider discovery and selection.

    Maintains available providers per stage, their capabilities,
    and handles provider selection with fallback logic.
    """

    def __init__(self) -> None:
        self._ocr_providers: dict[str, OCRProvider] = {}
        self._text_providers: dict[str, TextExtractionProvider] = {}
        self._classification_providers: dict[str, ClassificationProvider] = {}
        self._extraction_providers: dict[str, ExtractionProvider] = {}
        self._layout_providers: dict[str, LayoutAnalysisProvider] = {}

    def register_ocr(self, provider: OCRProvider) -> None:
        """Register an OCR provider."""
        self._ocr_providers[provider.provider_name] = provider

    def register_text_extraction(self, provider: TextExtractionProvider) -> None:
        """Register a text extraction provider."""
        self._text_providers[provider.provider_name] = provider

    def register_classification(self, provider: ClassificationProvider) -> None:
        """Register a classification provider."""
        self._classification_providers[provider.provider_name] = provider

    def register_extraction(self, provider: ExtractionProvider) -> None:
        """Register an extraction provider."""
        self._extraction_providers[provider.provider_name] = provider

    def register_layout(self, provider: LayoutAnalysisProvider) -> None:
        """Register a layout analysis provider."""
        self._layout_providers[provider.provider_name] = provider

    def get_ocr_provider(self, name: str) -> OCRProvider | None:
        """Get OCR provider by name."""
        return self._ocr_providers.get(name)

    def get_text_provider(self, name: str) -> TextExtractionProvider | None:
        """Get text extraction provider by name."""
        return self._text_providers.get(name)

    def get_classification_provider(self, name: str) -> ClassificationProvider | None:
        """Get classification provider by name."""
        return self._classification_providers.get(name)

    def get_extraction_provider(self, name: str) -> ExtractionProvider | None:
        """Get extraction provider by name."""
        return self._extraction_providers.get(name)

    def get_layout_provider(self, name: str) -> LayoutAnalysisProvider | None:
        """Get layout analysis provider by name."""
        return self._layout_providers.get(name)

    def list_ocr_providers(self) -> list[ProviderCapability]:
        """List all registered OCR providers with capabilities."""
        return [p.capability for p in self._ocr_providers.values()]

    def list_text_providers(self) -> list[ProviderCapability]:
        """List all registered text extraction providers."""
        return [p.capability for p in self._text_providers.values()]

    def list_classification_providers(self) -> list[ProviderCapability]:
        """List all registered classification providers."""
        return [p.capability for p in self._classification_providers.values()]

    def list_extraction_providers(self) -> list[ProviderCapability]:
        """List all registered extraction providers."""
        return [p.capability for p in self._extraction_providers.values()]

    def list_layout_providers(self) -> list[ProviderCapability]:
        """List all registered layout analysis providers."""
        return [p.capability for p in self._layout_providers.values()]

    def select_ocr_provider(
        self,
        content_type: str,
        file_size_bytes: int,
        preferred: list[str] | None = None,
    ) -> OCRProvider | None:
        """Select best OCR provider for given document.

        Args:
            content_type: Document MIME type
            file_size_bytes: Document size
            preferred: Preferred provider names in order

        Returns:
            Selected provider or None if none suitable
        """
        candidates = []

        # Check preferred providers first
        if preferred:
            for name in preferred:
                provider = self._ocr_providers.get(name)
                if provider and self._provider_supports(provider, content_type, file_size_bytes):
                    return provider

        # Fall back to any capable provider
        for provider in self._ocr_providers.values():
            if self._provider_supports(provider, content_type, file_size_bytes):
                candidates.append(provider)

        if not candidates:
            return None

        # Select lowest cost estimate (simplified)
        return min(candidates, key=lambda p: self._estimate_cost(p.capability))

    def _provider_supports(
        self, provider: OCRProvider, content_type: str, file_size_bytes: int
    ) -> bool:
        cap = provider.capability
        if content_type not in cap.supported_formats:
            return False
        if file_size_bytes > cap.max_file_size_bytes:
            return False
        return True

    def _estimate_cost(self, capability: ProviderCapability) -> float:
        if capability.estimated_cost_per_page is None:
            return float("inf")
        try:
            return float(capability.estimated_cost_per_page)
        except ValueError:
            return float("inf")


# Global registry instance (populated at startup)
provider_registry = ProviderRegistry()
