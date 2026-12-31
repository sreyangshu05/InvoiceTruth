"""TruthOCR providers package.

P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture

STATUS: Implemented against the existing backend foundation.

Public exports for provider interfaces, registry, configuration, and mock implementations.
"""

from __future__ import annotations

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
    ProviderConfigurationError,
    ProviderError,
    ProviderHealth,
    ProviderRateLimitError,
    ProviderRegistry,
    ProviderTimeoutError,
    ProviderUnavailableError,
    TextExtractionPageResult,
    TextExtractionProvider,
    TextExtractionResult,
    provider_registry,
)
from invoicetruth.truthocr.providers.config import (
    ProviderConfig,
    get_provider_configs,
    validate_provider_config,
)
from invoicetruth.truthocr.providers.mock import (
    MockClassificationProvider,
    MockExtractionProvider,
    MockLayoutProvider,
    MockOCRProvider,
    MockTextExtractionProvider,
    register_mock_providers,
)

__all__ = [
    # Base interfaces
    "OCRProvider",
    "TextExtractionProvider",
    "ClassificationProvider",
    "ExtractionProvider",
    "LayoutAnalysisProvider",
    "ProviderCapability",
    "ProviderHealth",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderTimeoutError",
    "ProviderConfigurationError",
    "ProviderUnavailableError",
    # Result types
    "OCRResult",
    "OCRPageResult",
    "TextExtractionResult",
    "TextExtractionPageResult",
    "ClassificationResult",
    "ExtractionResult",
    "LayoutAnalysisResult",
    # Registry
    "ProviderRegistry",
    "provider_registry",
    # Configuration
    "ProviderConfig",
    "get_provider_configs",
    "validate_provider_config",
    # Mock implementations
    "MockOCRProvider",
    "MockTextExtractionProvider",
    "MockClassificationProvider",
    "MockExtractionProvider",
    "MockLayoutProvider",
    "register_mock_providers",
]
