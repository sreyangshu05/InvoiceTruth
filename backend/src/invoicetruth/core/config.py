from __future__ import annotations

import ipaddress
import os
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


PLACEHOLDER_VALUES = {
    "",
    "changeme",
    "change-me",
    "replace-me",
    "todo",
    "secret",
    "password",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INVOICETRUTH_",
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Environment
    service_name: str = "api"
    service_version: str = "0.0.1"
    log_level: str = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_public_base_url: str
    web_origin: str
    request_body_limit_bytes: int = Field(default=1_048_576, ge=1024, le=52_428_800)
    cors_allow_credentials: bool = True
    trusted_proxy_ips: str = ""
    allowed_client_ips: str = ""

    database_url: str
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_pool_timeout_seconds: int = Field(default=30, ge=1, le=120)

    queue_adapter: str = "postgres"
    worker_poll_interval_seconds: float = Field(default=1.0, ge=0.05, le=30)
    worker_concurrency: int = Field(default=2, ge=1, le=16)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_visibility_timeout_seconds: int = Field(default=60, ge=10, le=3600)

    object_storage_endpoint: str = ""
    object_storage_bucket: str = ""
    object_storage_backend: Literal["filesystem", "minio", "s3"] = "filesystem"
    object_storage_local_root: str = str(REPO_ROOT / ".local-data" / "objects")
    object_storage_region: str = "us-east-1"
    object_storage_access_key: str = ""
    object_storage_secret_key: str = ""
    object_storage_use_ssl: bool = False

    malware_scanner_enabled: bool = False
    malware_scanner_provider: Literal["clamav", "windows_defender"] = "clamav"
    malware_scanner_executable: str = ""
    malware_scanner_database_directory: str = ""
    malware_scanner_temp_directory: str = ""
    malware_scanner_max_signature_age_hours: int = Field(default=48, ge=1, le=720)
    malware_scanner_timeout_seconds: int = Field(default=30, ge=1, le=300)

    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    oidc_redirect_uri: str = "http://127.0.0.1:8000/api/v1/auth/oidc/callback"
    oidc_recovery_url: str = ""
    oidc_mfa_url: str = ""
    oidc_required_amr: str = ""
    platform_oidc_issuer: str = ""
    platform_oidc_client_id: str = ""
    platform_oidc_client_secret: str = ""
    platform_oidc_redirect_uri: str = "http://127.0.0.1:8000/api/v1/admin/auth/oidc/callback"
    platform_oidc_required_amr: str = "otp,mfa"

    email_provider: Literal["smtp", "smtp2go_api", "resend_api"] = "smtp"
    email_api_key: str = ""
    email_smtp_host: str = ""
    email_smtp_port: int = Field(default=587, ge=1, le=65535)
    email_smtp_username: str = ""
    email_smtp_password: str = ""
    email_from_address: str = ""
    email_smtp_starttls: bool = True
    security_alert_email_to: str = ""

    session_cookie_name: str = "invoicetruth_session"
    session_secret: str
    session_idle_minutes: int = Field(default=30, ge=5, le=1440)
    session_absolute_hours: int = Field(default=12, ge=1, le=168)
    platform_session_cookie_name: str = "invoicetruth_platform_session"
    platform_csrf_cookie_name: str = "invoicetruth_platform_csrf"
    platform_session_idle_minutes: int = Field(default=15, ge=5, le=60)
    platform_session_absolute_hours: int = Field(default=4, ge=1, le=12)

    otel_exporter_otlp_endpoint: str = ""
    otel_enabled: bool = False

    # TruthOCR Provider Configuration
    # No provider is enabled by default; all require explicit configuration.

    # OCR Providers
    ocr_aws_textract_enabled: bool = False
    ocr_aws_access_key_id: str = ""
    ocr_aws_secret_access_key: str = ""
    ocr_aws_region: str = "us-east-1"
    ocr_aws_rate_limit_rps: float | None = None

    ocr_azure_di_enabled: bool = False
    ocr_azure_endpoint: str = ""
    ocr_azure_api_key: str = ""
    ocr_azure_rate_limit_rps: float | None = None

    ocr_google_dai_enabled: bool = False
    ocr_google_project_id: str = ""
    ocr_google_location: str = "us"
    ocr_google_credentials_json: str = ""
    ocr_google_rate_limit_rps: float | None = None

    # Local, opt-in Tesseract OCR. Never enabled automatically in production.
    ocr_tesseract_enabled: bool = False
    ocr_tesseract_executable: str = ""
    ocr_tesseract_language: str = "eng"
    ocr_tesseract_dpi: int = Field(default=300, ge=100, le=600)
    ocr_tesseract_temp_directory: str = str(REPO_ROOT / ".local-data" / "truthocr-tmp")
    ocr_tesseract_max_pages: int = Field(default=100, ge=1, le=100)

    # Text Extraction (PDF embedded text)
    ocr_pdf_text_enabled: bool = False

    # Classification provider name; left blank until a real adapter is approved.
    ocr_classification_provider: str = ""

    # Extraction Provider
    ocr_extraction_provider: str = ""

    # Layout Analysis Provider (optional)
    ocr_layout_provider: str = ""

    # Provider Defaults
    ocr_provider_timeout_seconds: int = Field(default=120, ge=10, le=600)
    ocr_provider_max_retries: int = Field(default=3, ge=0, le=10)

    # Cost Controls
    ocr_cost_limit_per_document: str | None = None  # Decimal string, e.g., "1.00"
    ocr_cost_currency: str = "USD"

    # =============================================================================
    # INTEGRATION HUB PROVIDER CONFIGURATION
    # =============================================================================
    # All providers disabled by default; require explicit configuration.
    # Free tier / sandbox / test mode providers supported.

    # Plaid (Banking) - Free Sandbox
    integration_plaid_enabled: bool = False
    plaid_client_id: str = ""
    plaid_secret: str = ""
    plaid_environment: str = "sandbox"  # sandbox, development, production
    plaid_webhook_url: str = ""
    plaid_products: str = (
        "transactions"  # comma-separated: transactions,auth,identity,investments,liabilities,assets
    )
    plaid_country_codes: str = "US"  # comma-separated: US,CA,GB,FR,ES,IE,NL
    plaid_redirect_uri: str = ""

    # QuickBooks Online (Accounting) - Free Sandbox
    integration_quickbooks_enabled: bool = False
    quickbooks_client_id: str = ""
    quickbooks_client_secret: str = ""
    quickbooks_environment: str = "sandbox"  # sandbox, production
    quickbooks_redirect_uri: str = ""
    quickbooks_webhook_url: str = ""
    quickbooks_realm_id: str = ""

    # Xero (Accounting) - Free Demo Company
    integration_xero_enabled: bool = False
    xero_client_id: str = ""
    xero_client_secret: str = ""
    xero_redirect_uri: str = ""
    xero_webhook_url: str = ""
    xero_tenant_id: str = ""

    # Stripe (Payment Gateway) - Free Test Mode
    integration_stripe_enabled: bool = False
    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_api_version: str = "2024-04-10"

    # Razorpay (Payment Gateway) - Free Test Mode
    integration_razorpay_enabled: bool = False
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    razorpay_environment: str = "test"  # test, production

    @field_validator("database_url")
    @classmethod
    def database_must_be_postgres(cls, value: str) -> str:
        if not value.startswith("postgresql"):
            raise ValueError("INVOICETRUTH_DATABASE_URL must be a PostgreSQL URL")
        if "://" not in value:
            raise ValueError("INVOICETRUTH_DATABASE_URL is malformed")
        # Neon supplies the generic PostgreSQL URL scheme. This project uses
        # psycopg 3, so select SQLAlchemy's psycopg dialect explicitly.
        if value.startswith("postgresql://"):
            value = "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value

    @field_validator("web_origin")
    @classmethod
    def web_origin_is_normalized(cls, value: str) -> str:
        # Browser Origin headers never include a trailing slash. Normalize the
        # common dashboard configuration form so CORS and CSRF checks agree.
        return value.rstrip("/")

    @field_validator("queue_adapter")
    @classmethod
    def queue_adapter_allowed(cls, value: str) -> str:
        if value != "postgres":
            raise ValueError(
                "INVOICETRUTH_QUEUE_ADAPTER must be 'postgres' until a "
                "managed queue vendor is selected"
            )
        return value

    @field_validator("log_level")
    @classmethod
    def log_level_allowed(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "FATAL"}
        upper = value.upper()
        if upper not in allowed:
            raise ValueError(
                "INVOICETRUTH_LOG_LEVEL must be one of DEBUG, INFO, WARNING, ERROR, FATAL"
            )
        return upper

    @field_validator("trusted_proxy_ips")
    @classmethod
    def trusted_proxy_allowlist_valid(cls, value: str) -> str:
        entries = [entry.strip() for entry in value.split(",") if entry.strip()]
        if "*" in entries:
            raise ValueError("INVOICETRUTH_TRUSTED_PROXY_IPS must not trust every proxy")
        try:
            for entry in entries:
                ipaddress.ip_network(entry, strict=False)
        except ValueError as exc:
            raise ValueError(
                "INVOICETRUTH_TRUSTED_PROXY_IPS must contain comma-separated IPs or CIDRs"
            ) from exc
        return ",".join(entries)

    @property
    def trusted_proxy_ip_list(self) -> list[str]:
        return [entry for entry in self.trusted_proxy_ips.split(",") if entry]

    @field_validator("session_secret")
    @classmethod
    def session_secret_strength(cls, value: str) -> str:
        normalized = value.strip().lower()
        is_placeholder = normalized in PLACEHOLDER_VALUES or any(
            marker in normalized
            for marker in ("replace-with", "your-secret", "change-this", "example-secret")
        )
        if is_placeholder or len(value) < 32:
            raise ValueError(
                "INVOICETRUTH_SESSION_SECRET must be a unique value of at least 32 characters"
            )
        return value

    @model_validator(mode="after")
    def reject_production_local_defaults(self) -> Self:
        if (
            self.object_storage_backend == "filesystem"
            and not self.object_storage_local_root.strip()
        ):
            raise ValueError(
                "INVOICETRUTH_OBJECT_STORAGE_LOCAL_ROOT is required for filesystem storage"
            )
        if self.object_storage_backend in {"minio", "s3"} and not all(
            (
                self.object_storage_endpoint.strip(),
                self.object_storage_bucket.strip(),
                self.object_storage_access_key.strip(),
                self.object_storage_secret_key.strip(),
            )
        ):
            raise ValueError(
                "Endpoint, bucket, access key, and secret key are required for "
                "MinIO/S3 storage"
            )
        if self.ocr_tesseract_enabled and self.environment not in {
            Environment.DEVELOPMENT,
            Environment.TEST,
        }:
            raise ValueError("Tesseract OCR is only supported in local development and tests")
        if self.ocr_tesseract_enabled:
            if not self.ocr_tesseract_executable.strip():
                raise ValueError("INVOICETRUTH_OCR_TESSERACT_EXECUTABLE is required when enabled")
            if not self.ocr_tesseract_temp_directory.strip():
                raise ValueError(
                    "INVOICETRUTH_OCR_TESSERACT_TEMP_DIRECTORY is required when enabled"
                )
        if self.environment is Environment.PRODUCTION:
            forbidden_fragments = ("invoicetruth_dev_only", "127.0.0.1", "localhost")
            if any(fragment in self.database_url for fragment in forbidden_fragments):
                raise ValueError("Production must not use local development database credentials")
            if "invoicetruth_dev_only" in self.object_storage_secret_key:
                raise ValueError("Production must not use local object-storage credentials")
            if self.api_public_base_url.startswith("http://"):
                raise ValueError("Production API public base URL must use HTTPS")
            if self.web_origin.startswith("http://"):
                raise ValueError("Production web origin must use HTTPS")
            if not all((self.oidc_issuer, self.oidc_client_id, self.oidc_client_secret)):
                raise ValueError("Production must configure the approved OIDC provider")
            if self.oidc_issuer and not self.oidc_issuer.startswith("https://"):
                raise ValueError("Production OIDC issuer must use HTTPS")
            if self.oidc_redirect_uri.startswith("http://"):
                raise ValueError("Production OIDC redirect URI must use HTTPS")
            if not self.oidc_required_amr.strip():
                raise ValueError("Production must configure required OIDC MFA AMR values")
            if not all(
                (
                    self.platform_oidc_issuer,
                    self.platform_oidc_client_id,
                    self.platform_oidc_client_secret,
                )
            ):
                raise ValueError(
                    "Production must configure the separate platform staff OIDC client"
                )
            if not self.platform_oidc_issuer.startswith("https://"):
                raise ValueError("Platform staff OIDC issuer must use HTTPS in production")
            if self.platform_oidc_redirect_uri.startswith("http://"):
                raise ValueError("Platform staff OIDC redirect URI must use HTTPS in production")
            if not self.platform_oidc_required_amr.strip():
                raise ValueError("Production must configure platform staff MFA AMR values")
            email_transport_configured = bool(
                self.email_from_address
                and (
                    (self.email_provider == "smtp" and self.email_smtp_host)
                    or (
                        self.email_provider in {"smtp2go_api", "resend_api"}
                        and self.email_api_key
                    )
                )
            )
            if (
                self.email_provider == "resend_api"
                and self.email_from_address.lower().endswith("@resend.dev")
            ):
                raise ValueError(
                    "Production must use a verified email domain, not Resend's shared test sender"
                )
            if not email_transport_configured or not self.security_alert_email_to:
                raise ValueError(
                    "Production must configure email delivery and "
                    "INVOICETRUTH_SECURITY_ALERT_EMAIL_TO"
                )
        for name, value in (
            ("OIDC recovery URL", self.oidc_recovery_url),
            ("OIDC MFA URL", self.oidc_mfa_url),
        ):
            if value:
                parsed = urlparse(value)
                local_http = parsed.scheme == "http" and parsed.hostname in {
                    "127.0.0.1",
                    "localhost",
                }
                if not parsed.hostname or (parsed.scheme != "https" and not local_http):
                    raise ValueError(f"{name} must use HTTPS outside local development")
                if self.environment is Environment.PRODUCTION and parsed.scheme != "https":
                    raise ValueError(f"Production {name} must use HTTPS")
        return self

    @property
    def required_oidc_amr(self) -> frozenset[str]:
        return frozenset(
            value.strip() for value in self.oidc_required_amr.split(",") if value.strip()
        )

    @property
    def required_platform_oidc_amr(self) -> frozenset[str]:
        return frozenset(
            value.strip() for value in self.platform_oidc_required_amr.split(",") if value.strip()
        )

    @model_validator(mode="after")
    def oidc_configuration_must_be_complete(self) -> Self:
        configured = (self.oidc_issuer, self.oidc_client_id, self.oidc_client_secret)
        if any(configured) and not all(configured):
            raise ValueError(
                "OIDC issuer, client ID, and client secret must be configured together"
            )
        return self

    @model_validator(mode="after")
    def platform_oidc_configuration_must_be_complete(self) -> Self:
        configured = (
            self.platform_oidc_issuer,
            self.platform_oidc_client_id,
            self.platform_oidc_client_secret,
        )
        if any(configured) and not all(configured):
            raise ValueError(
                "Platform OIDC issuer, client ID, and client secret must be configured together"
            )
        return self

    @model_validator(mode="after")
    def malware_scanner_configuration_must_be_complete(self) -> Self:
        if self.malware_scanner_enabled:
            if (
                self.malware_scanner_provider == "clamav"
                and not self.malware_scanner_executable.strip()
            ):
                raise ValueError(
                    "INVOICETRUTH_MALWARE_SCANNER_EXECUTABLE is required when scanner is enabled"
                )
            if not self.malware_scanner_temp_directory.strip():
                raise ValueError(
                    "INVOICETRUTH_MALWARE_SCANNER_TEMP_DIRECTORY is required when "
                    "scanner is enabled"
                )
            if (
                self.malware_scanner_provider == "clamav"
                and not self.malware_scanner_database_directory.strip()
            ):
                raise ValueError(
                    "INVOICETRUTH_MALWARE_SCANNER_DATABASE_DIRECTORY is required when "
                    "scanner is enabled"
                )
            if self.malware_scanner_provider == "windows_defender" and os.name != "nt":
                raise ValueError("Windows Defender scanning is only available on Windows")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION

    @property
    def cookie_secure(self) -> bool:
        return self.environment in {Environment.STAGING, Environment.PRODUCTION}

    @property
    def docs_enabled(self) -> bool:
        return self.environment in {Environment.DEVELOPMENT, Environment.TEST}

    @property
    def allowed_client_ip_list(self) -> list[str]:
        return [item.strip() for item in self.allowed_client_ips.split(",") if item.strip()]


class ConfigurationError(RuntimeError):
    """Raised when process configuration is invalid."""


def format_config_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for error in exc.errors():
        location = ".".join(str(item) for item in error.get("loc", ()))
        env_name = f"INVOICETRUTH_{location.upper()}" if location else "configuration"
        parts.append(f"{env_name}: invalid or missing")
    return "Invalid configuration: " + "; ".join(parts)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise ConfigurationError(format_config_error(exc)) from exc


def load_settings() -> Settings:
    return get_settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()


def assert_not_production_destructive(action: str) -> None:
    environment = os.environ.get("INVOICETRUTH_ENVIRONMENT", "").lower()
    if environment == Environment.PRODUCTION:
        raise SystemExit(f"Refusing to run '{action}' against production.")
