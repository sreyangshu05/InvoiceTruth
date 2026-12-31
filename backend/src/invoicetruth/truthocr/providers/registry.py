"""TruthOCR provider registry initialization.

P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture

STATUS: Implemented against the existing backend foundation.

Initializes the global provider registry based on configuration.
Registers explicitly configured providers. Missing providers remain unavailable.
"""

from __future__ import annotations

import logging
from typing import Any

from invoicetruth.truthocr.providers.base import provider_registry
from invoicetruth.truthocr.providers.config import get_provider_configs, validate_provider_config

_logger = logging.getLogger(__name__)

_initialized = False


def initialize_provider_registry() -> None:
    """Initialize the global provider registry from configuration.

    Called on first processing attempt. Only explicitly configured adapters
    are registered; this repository currently contains no real vendor adapter.

    Raises:
        RuntimeError: If called multiple times or configuration is invalid.
    """
    global _initialized
    if _initialized:
        raise RuntimeError("Provider registry already initialized")

    configs = get_provider_configs()

    _logger.info("Initializing TruthOCR provider registry", extra={"configs": list(configs.keys())})

    # Register providers from configuration
    for name, config in configs.items():
        errors = validate_provider_config(config)
        if errors:
            _logger.warning(
                "Provider configuration invalid, skipping",
                extra={"provider": name, "errors": errors},
            )
            continue

        _register_provider_from_config(config)

    _initialized = True
    _logger.info("TruthOCR provider registry initialized", extra={"stages": _list_stages()})


def _register_provider_from_config(config) -> None:
    """Register a provider instance from its configuration."""
    # Lazy imports to avoid circular dependencies
    if config.name == "aws_textract":
        _register_aws_textract(config)
    elif config.name == "azure_di":
        _register_azure_di(config)
    elif config.name == "google_dai":
        _register_google_dai(config)
    elif config.name == "tesseract":
        _register_tesseract(config)
    elif config.name == "pdf_text":
        _register_pdf_text(config)
    elif config.name in ("rule_based", "deterministic"):
        _register_rule_based(config)
    elif config.name == "mock":
        _logger.error("Mock providers must be registered explicitly by tests")
    else:
        # Custom/unknown provider - log warning
        _logger.warning("Unknown provider type, skipping", extra={"provider": config.name})


def _register_tesseract(config) -> None:
    """Register the explicitly configured local Tesseract OCR engine."""
    from invoicetruth.truthocr.providers.tesseract import TesseractOCRProvider

    provider = TesseractOCRProvider(
        executable=config.options["executable"],
        temp_directory=config.options["temp_directory"],
        language=config.options["language"],
        dpi=config.options["dpi"],
        max_pages=config.options["max_pages"],
        timeout_seconds=config.timeout_seconds,
    )
    provider_registry.register_ocr(provider)
    _logger.info("Registered local Tesseract OCR provider")


def _register_aws_textract(config) -> None:
    """Register AWS Textract OCR provider."""
    try:
        from invoicetruth.truthocr.providers.aws_textract import AWSTextractProvider

        provider = AWSTextractProvider(
            access_key_id=config.credentials["access_key_id"],
            secret_access_key=config.credentials["secret_access_key"],
            region=config.credentials["region"],
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_ocr(provider)
        _logger.info("Registered AWS Textract OCR provider")
    except ImportError:
        _logger.warning("AWS Textract provider not available (missing dependencies)")
    except Exception as e:
        _logger.error("Failed to register AWS Textract", extra={"error": str(e)})


def _register_azure_di(config) -> None:
    """Register Azure Document Intelligence provider."""
    try:
        from invoicetruth.truthocr.providers.azure_di import AzureDIProvider

        provider = AzureDIProvider(
            endpoint=config.credentials["endpoint"],
            api_key=config.credentials["api_key"],
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_ocr(provider)
        _logger.info("Registered Azure Document Intelligence provider")
    except ImportError:
        _logger.warning("Azure DI provider not available (missing dependencies)")
    except Exception as e:
        _logger.error("Failed to register Azure DI", extra={"error": str(e)})


def _register_google_dai(config) -> None:
    """Register Google Document AI provider."""
    try:
        from invoicetruth.truthocr.providers.google_dai import GoogleDAIProvider

        provider = GoogleDAIProvider(
            project_id=config.credentials["project_id"],
            location=config.credentials["location"],
            credentials_json=config.credentials["credentials_json"],
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_ocr(provider)
        _logger.info("Registered Google Document AI provider")
    except ImportError:
        _logger.warning("Google DAI provider not available (missing dependencies)")
    except Exception as e:
        _logger.error("Failed to register Google DAI", extra={"error": str(e)})


def _register_pdf_text(config) -> None:
    """Register PDF embedded text extraction provider."""
    try:
        from invoicetruth.truthocr.providers.pdf_text import PDFTextProvider

        provider = PDFTextProvider(
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_text_extraction(provider)
        _logger.info("Registered PDF text extraction provider")
    except ImportError:
        _logger.warning("PDF text provider not available (missing dependencies)")
    except Exception as e:
        _logger.error("Failed to register PDF text provider", extra={"error": str(e)})


def _register_rule_based(config) -> None:
    """Register deterministic rule-based classification/extraction providers."""
    from invoicetruth.truthocr.providers.rule_based import (
        RuleBasedClassificationProvider,
        RuleBasedExtractionProvider,
    )

    if config.stage == "classification":
        provider = RuleBasedClassificationProvider(
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_classification(provider)
        _logger.info("Registered rule-based classification provider")
    elif config.stage == "extraction":
        provider = RuleBasedExtractionProvider(
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            options=config.options,
        )
        provider_registry.register_extraction(provider)
        _logger.info("Registered rule-based extraction provider")
    else:
        _logger.warning(
            "Rule-based provider is not supported for stage",
            extra={"stage": config.stage},
        )


def _list_stages() -> dict[str, list[str]]:
    """List registered providers per stage for logging."""
    return {
        "ocr": list(provider_registry._ocr_providers.keys()),
        "text_extraction": list(provider_registry._text_providers.keys()),
        "classification": list(provider_registry._classification_providers.keys()),
        "extraction": list(provider_registry._extraction_providers.keys()),
        "layout": list(provider_registry._layout_providers.keys()),
    }


def get_provider_for_stage(
    stage: str,
    content_type: str | None = None,
    file_size_bytes: int | None = None,
    preferred: list[str] | None = None,
) -> Any | None:
    """Get a provider instance for a stage with optional selection criteria.

    Args:
        stage: Pipeline stage ('ocr', 'text_extraction', 'classification', 'extraction', 'layout')
        content_type: Document MIME type (for OCR stage)
        file_size_bytes: Document size in bytes (for OCR stage)
        preferred: Preferred provider names in order

    Returns:
        Provider instance or None if no suitable provider
    """
    if stage == "ocr":
        if content_type and file_size_bytes is not None:
            return provider_registry.select_ocr_provider(content_type, file_size_bytes, preferred)
        # Return first available
        return next(iter(provider_registry._ocr_providers.values()), None)

    providers_map = {
        "text_extraction": provider_registry._text_providers,
        "classification": provider_registry._classification_providers,
        "extraction": provider_registry._extraction_providers,
        "layout": provider_registry._layout_providers,
    }

    providers = providers_map.get(stage, {})
    if not providers:
        return None

    if preferred:
        for name in preferred:
            if name in providers:
                return providers[name]

    return next(iter(providers.values()))


def shutdown_provider_registry() -> None:
    """Shutdown the provider registry (cleanup connections, etc.)."""
    global _initialized
    if _initialized:
        _logger.info("Shutting down TruthOCR provider registry")
        _initialized = False
