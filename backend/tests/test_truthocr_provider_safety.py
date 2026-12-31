from __future__ import annotations

from invoicetruth.core.config import Settings, get_settings
from invoicetruth.truthocr.providers.base import ProviderRegistry
from invoicetruth.truthocr.providers.config import get_provider_configs


def test_unconfigured_truthocr_providers_are_not_synthesized(monkeypatch) -> None:
    from invoicetruth.core.config import reset_settings_cache

    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.delenv("INVOICETRUTH_OCR_AWS_TEXTRACT_ENABLED", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_AZURE_DI_ENABLED", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_GOOGLE_DAI_ENABLED", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_PDF_TEXT_ENABLED", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_TESSERACT_ENABLED", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_EXTRACTION_PROVIDER", raising=False)
    monkeypatch.delenv("INVOICETRUTH_OCR_LAYOUT_PROVIDER", raising=False)
    monkeypatch.setenv("INVOICETRUTH_ENVIRONMENT", "test")
    monkeypatch.setenv("INVOICETRUTH_API_PUBLIC_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("INVOICETRUTH_WEB_ORIGIN", "http://127.0.0.1:5173")
    monkeypatch.setenv(
        "INVOICETRUTH_DATABASE_URL",
        "postgresql+psycopg://test:test@127.0.0.1:5432/invoicetruth_test",
    )
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_ENDPOINT", "http://127.0.0.1:9000")
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_BUCKET", "invoicetruth-test")
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_ACCESS_KEY", "test-access-key")
    monkeypatch.setenv("INVOICETRUTH_OBJECT_STORAGE_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv(
        "INVOICETRUTH_SESSION_SECRET", "test-session-secret-must-be-at-least-32-chars"
    )
    reset_settings_cache()

    settings = get_settings()
    assert settings.ocr_pdf_text_enabled is False
    assert settings.ocr_classification_provider == ""
    assert settings.ocr_extraction_provider == ""
    assert settings.ocr_layout_provider == ""
    assert get_provider_configs() == {}


def test_provider_registry_without_configuration_has_no_mock_fallback(monkeypatch) -> None:
    import invoicetruth.truthocr.providers.registry as registry

    isolated_registry = ProviderRegistry()
    monkeypatch.setattr(registry, "provider_registry", isolated_registry)
    monkeypatch.setattr(registry, "get_provider_configs", lambda: {})
    monkeypatch.setattr(registry, "_initialized", False)

    registry.initialize_provider_registry()

    assert registry.get_provider_for_stage("ocr") is None
    assert registry.get_provider_for_stage("text_extraction") is None
    assert registry.get_provider_for_stage("classification") is None
    assert registry.get_provider_for_stage("extraction") is None
    assert registry.get_provider_for_stage("layout") is None
