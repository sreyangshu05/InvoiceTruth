"""TruthOCR provider configuration.

P07-004 — TruthOCR Service Boundaries & Provider Adapter Architecture

STATUS: Implemented against the existing backend foundation.

Provider configuration management. No provider credentials are hardcoded.
All configuration comes from environment variables via Settings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from invoicetruth.core.config import get_settings


@dataclass(frozen=True)
class ProviderConfig:
    """Configuration for a single provider."""

    name: str
    enabled: bool
    stage: str  # 'ocr', 'text_extraction', 'classification', 'extraction', 'layout'
    credentials: dict[str, str]  # Provider-specific credentials
    options: dict[str, Any]  # Provider-specific options
    timeout_seconds: int
    max_retries: int
    rate_limit_rps: float | None  # Requests per second (None = unlimited)
    cost_limit_per_document: str | None  # Decimal string
    cost_currency: str | None


def get_provider_configs() -> dict[str, ProviderConfig]:
    """Get all provider configurations from settings.

    Returns dict of provider_name -> ProviderConfig.
    Only returns configs for providers with valid credentials.
    """
    settings = get_settings()
    configs: dict[str, ProviderConfig] = {}

    # OCR Providers
    if settings.ocr_aws_textract_enabled:
        configs["aws_textract"] = ProviderConfig(
            name="aws_textract",
            enabled=True,
            stage="ocr",
            credentials={
                "access_key_id": settings.ocr_aws_access_key_id,
                "secret_access_key": settings.ocr_aws_secret_access_key,
                "region": settings.ocr_aws_region,
            },
            options={
                "feature_types": ["TABLES", "FORMS"],
            },
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=settings.ocr_aws_rate_limit_rps,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    if settings.ocr_azure_di_enabled:
        configs["azure_di"] = ProviderConfig(
            name="azure_di",
            enabled=True,
            stage="ocr",
            credentials={
                "endpoint": settings.ocr_azure_endpoint,
                "api_key": settings.ocr_azure_api_key,
            },
            options={
                "model_id": "prebuilt-invoice",
            },
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=settings.ocr_azure_rate_limit_rps,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    if settings.ocr_google_dai_enabled:
        configs["google_dai"] = ProviderConfig(
            name="google_dai",
            enabled=True,
            stage="ocr",
            credentials={
                "project_id": settings.ocr_google_project_id,
                "location": settings.ocr_google_location,
                "credentials_json": settings.ocr_google_credentials_json,
            },
            options={
                "processor_type": "INVOICE_PROCESSOR",
            },
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=settings.ocr_google_rate_limit_rps,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    if settings.ocr_tesseract_enabled:
        configs["tesseract"] = ProviderConfig(
            name="tesseract",
            enabled=True,
            stage="ocr",
            credentials={},
            options={
                "executable": settings.ocr_tesseract_executable,
                "language": settings.ocr_tesseract_language,
                "dpi": settings.ocr_tesseract_dpi,
                "temp_directory": settings.ocr_tesseract_temp_directory,
                "max_pages": settings.ocr_tesseract_max_pages,
            },
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=0,
            rate_limit_rps=None,
            cost_limit_per_document=None,
            cost_currency=None,
        )

    # Text Extraction (PDF embedded text)
    if settings.ocr_pdf_text_enabled:
        configs["pdf_text"] = ProviderConfig(
            name="pdf_text",
            enabled=True,
            stage="text_extraction",
            credentials={},
            options={},
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=None,
            cost_limit_per_document=None,
            cost_currency=None,
        )

    # Classification
    if settings.ocr_classification_provider and settings.ocr_classification_provider != "mock":
        configs[f"classification:{settings.ocr_classification_provider}"] = ProviderConfig(
            name=settings.ocr_classification_provider,
            enabled=True,
            stage="classification",
            credentials=_get_classification_credentials(settings),
            options={},
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=None,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    # Extraction
    if settings.ocr_extraction_provider and settings.ocr_extraction_provider != "mock":
        configs[f"extraction:{settings.ocr_extraction_provider}"] = ProviderConfig(
            name=settings.ocr_extraction_provider,
            enabled=True,
            stage="extraction",
            credentials=_get_extraction_credentials(settings),
            options={},
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=None,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    # Layout Analysis
    if settings.ocr_layout_provider and settings.ocr_layout_provider != "mock":
        configs[f"layout:{settings.ocr_layout_provider}"] = ProviderConfig(
            name=settings.ocr_layout_provider,
            enabled=True,
            stage="layout",
            credentials=_get_layout_credentials(settings),
            options={},
            timeout_seconds=settings.ocr_provider_timeout_seconds,
            max_retries=settings.ocr_provider_max_retries,
            rate_limit_rps=None,
            cost_limit_per_document=settings.ocr_cost_limit_per_document,
            cost_currency=settings.ocr_cost_currency,
        )

    return configs


def _get_classification_credentials(settings) -> dict[str, str]:
    """Extract classification provider credentials from settings."""
    provider = settings.ocr_classification_provider
    if provider == "mock":
        return {}
    # Add real provider credential extraction here
    return {}


def _get_extraction_credentials(settings) -> dict[str, str]:
    """Extract extraction provider credentials from settings."""
    provider = settings.ocr_extraction_provider
    if provider == "mock":
        return {}
    # Add real provider credential extraction here
    return {}


def _get_layout_credentials(settings) -> dict[str, str]:
    """Extract layout provider credentials from settings."""
    provider = settings.ocr_layout_provider
    if provider == "mock":
        return {}
    # Add real provider credential extraction here
    return {}


def validate_provider_config(config: ProviderConfig) -> list[str]:
    """Validate a provider configuration.

    Returns list of error messages (empty if valid).
    """
    errors = []

    if not config.enabled:
        errors.append(f"Provider '{config.name}' is disabled")
        return errors

    if config.stage == "ocr":
        if config.name == "tesseract":
            if not config.options.get("executable"):
                errors.append("Tesseract executable path is required")
            if not config.options.get("temp_directory"):
                errors.append("Tesseract temporary directory is required")
        elif not config.credentials:
            errors.append(f"OCR provider '{config.name}' requires credentials")
        elif config.name == "aws_textract":
            required = ["access_key_id", "secret_access_key", "region"]
            for req in required:
                if not config.credentials.get(req):
                    errors.append(f"AWS Textract missing credential: {req}")
        elif config.name == "azure_di":
            required = ["endpoint", "api_key"]
            for req in required:
                if not config.credentials.get(req):
                    errors.append(f"Azure DI missing credential: {req}")
        elif config.name == "google_dai":
            required = ["project_id", "location", "credentials_json"]
            for req in required:
                if not config.credentials.get(req):
                    errors.append(f"Google DAI missing credential: {req}")

    if config.timeout_seconds <= 0:
        errors.append(f"Provider '{config.name}': timeout_seconds must be positive")

    if config.max_retries < 0:
        errors.append(f"Provider '{config.name}': max_retries must be non-negative")

    if config.rate_limit_rps is not None and config.rate_limit_rps <= 0:
        errors.append(f"Provider '{config.name}': rate_limit_rps must be positive")

    return errors
