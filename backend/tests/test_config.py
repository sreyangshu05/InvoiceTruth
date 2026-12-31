from __future__ import annotations

import pytest
from pydantic import ValidationError

from invoicetruth.core.config import Settings


def test_rejects_short_session_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="test",
            api_public_base_url="http://127.0.0.1:8000",
            web_origin="http://127.0.0.1:5173",
            database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
            object_storage_endpoint="http://127.0.0.1:9000",
            object_storage_bucket="bucket",
            object_storage_access_key="key",
            object_storage_secret_key="secret-value-not-used-in-prod",
            session_secret="short",
        )


def test_rejects_example_session_secret_placeholder() -> None:
    with pytest.raises(ValidationError, match="session_secret"):
        Settings(
            _env_file=None,
            environment="test",
            api_public_base_url="http://127.0.0.1:8000",
            web_origin="http://127.0.0.1:5173",
            database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
            object_storage_endpoint="http://127.0.0.1:9000",
            object_storage_bucket="bucket",
            object_storage_access_key="key",
            object_storage_secret_key="secret-value-not-used-in-prod",
            session_secret="replace-with-a-32-plus-character-dev-secret",
        )


def test_oidc_mfa_assurance_values_are_explicit_and_normalized() -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        api_public_base_url="http://127.0.0.1:8000",
        web_origin="http://127.0.0.1:5173",
        database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
        object_storage_endpoint="http://127.0.0.1:9000",
        object_storage_bucket="bucket",
        object_storage_access_key="key",
        object_storage_secret_key="secret-value-not-used-in-prod",
        session_secret="test-session-secret-must-be-at-least-32-chars",
        oidc_required_amr=" mfa, otp, ,",
    )
    assert settings.required_oidc_amr == frozenset({"mfa", "otp"})


def test_trusted_proxy_allowlist_accepts_only_explicit_ip_networks() -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        api_public_base_url="http://127.0.0.1:8000",
        web_origin="http://127.0.0.1:5173",
        database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
        object_storage_endpoint="http://127.0.0.1:9000",
        object_storage_bucket="bucket",
        object_storage_access_key="key",
        object_storage_secret_key="secret-value-not-used-in-prod",
        session_secret="test-session-secret-must-be-at-least-32-chars",
        trusted_proxy_ips="127.0.0.1,10.0.0.0/8",
    )
    assert settings.trusted_proxy_ip_list == ["127.0.0.1", "10.0.0.0/8"]


@pytest.mark.parametrize("value", ["*", "trusted-proxy", "10.0.0.1/99"])
def test_trusted_proxy_allowlist_rejects_wildcards_and_invalid_networks(value: str) -> None:
    with pytest.raises(ValidationError, match="TRUSTED_PROXY_IPS"):
        Settings(
            _env_file=None,
            environment="test",
            api_public_base_url="http://127.0.0.1:8000",
            web_origin="http://127.0.0.1:5173",
            database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
            object_storage_endpoint="http://127.0.0.1:9000",
            object_storage_bucket="bucket",
            object_storage_access_key="key",
            object_storage_secret_key="secret-value-not-used-in-prod",
            session_secret="test-session-secret-must-be-at-least-32-chars",
            trusted_proxy_ips=value,
        )


def test_production_requires_security_alert_smtp_destination() -> None:
    with pytest.raises(ValidationError, match="SECURITY_ALERT_EMAIL_TO"):
        Settings(
            _env_file=None,
            environment="production",
            api_public_base_url="https://api.example.com",
            web_origin="https://app.example.com",
            database_url="postgresql+psycopg://user:pass@db.example.com:5432/invoicetruth",
            object_storage_endpoint="https://storage.example.com",
            object_storage_bucket="production-bucket",
            object_storage_access_key="access-key-reference",
            object_storage_secret_key="non-local-secret-value",
            session_secret="production-session-secret-must-be-long-enough",
            oidc_issuer="https://id.example.com/realms/tenant",
            oidc_client_id="tenant-client",
            oidc_client_secret="tenant-secret",
            oidc_redirect_uri="https://api.example.com/api/v1/auth/oidc/callback",
            oidc_required_amr="otp",
            platform_oidc_issuer="https://id.example.com/realms/staff",
            platform_oidc_client_id="staff-client",
            platform_oidc_client_secret="staff-secret",
            platform_oidc_redirect_uri="https://api.example.com/api/v1/admin/auth/oidc/callback",
            platform_oidc_required_amr="otp",
        )


def test_enabled_malware_scanner_requires_executable_and_temp_directory() -> None:
    with pytest.raises(ValidationError, match="MALWARE_SCANNER_EXECUTABLE"):
        Settings(
            _env_file=None,
            environment="test",
            api_public_base_url="http://127.0.0.1:8000",
            web_origin="http://127.0.0.1:5173",
            database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
            object_storage_endpoint="http://127.0.0.1:9000",
            object_storage_bucket="bucket",
            object_storage_access_key="key",
            object_storage_secret_key="secret-value-not-used-in-prod",
            session_secret="test-session-secret-must-be-at-least-32-chars",
            malware_scanner_enabled=True,
            malware_scanner_temp_directory="D:\\InvoiceTruth\\.local-data\\scan-tmp",
        )


def test_windows_defender_scanner_does_not_require_clamav_paths() -> None:
    import os

    if os.name != "nt":
        pytest.skip("Windows Defender is only available on Windows")
    settings = Settings(
        _env_file=None,
        environment="test",
        api_public_base_url="http://127.0.0.1:8000",
        web_origin="http://127.0.0.1:5173",
        database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth_test",
        object_storage_endpoint="http://127.0.0.1:9000",
        object_storage_bucket="bucket",
        object_storage_access_key="key",
        object_storage_secret_key="secret-value-not-used-in-prod",
        session_secret="test-session-secret-must-be-at-least-32-chars",
        malware_scanner_enabled=True,
        malware_scanner_provider="windows_defender",
        malware_scanner_temp_directory="D:\\InvoiceTruth\\.local-data\\scan-tmp",
    )
    assert settings.malware_scanner_provider == "windows_defender"


def test_production_rejects_local_database() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            environment="production",
            api_public_base_url="https://api.example.com",
            web_origin="https://app.example.com",
            database_url="postgresql+psycopg://invoicetruth:invoicetruth_dev_only@127.0.0.1:5432/invoicetruth",
            object_storage_endpoint="https://storage.example.com",
            object_storage_bucket="prod",
            object_storage_access_key="key",
            object_storage_secret_key="not-local",
            session_secret="production-session-secret-must-be-long-enough",
        )


def test_production_requires_complete_oidc_configuration() -> None:
    with pytest.raises(ValidationError, match="approved OIDC provider"):
        Settings(
            _env_file=None,
            environment="production",
            api_public_base_url="https://api.example.com",
            web_origin="https://app.example.com",
            database_url="postgresql+psycopg://user:pass@db.example.com:5432/invoicetruth",
            object_storage_endpoint="https://storage.example.com",
            object_storage_bucket="production-bucket",
            object_storage_access_key="access-key-reference",
            object_storage_secret_key="non-local-secret-value",
            session_secret="production-session-secret-must-be-long-enough",
        )


def test_production_requires_an_explicit_oidc_mfa_assurance_policy() -> None:
    with pytest.raises(ValidationError, match="required OIDC MFA AMR"):
        Settings(
            _env_file=None,
            environment="production",
            api_public_base_url="https://api.example.com",
            web_origin="https://app.example.com",
            database_url="postgresql+psycopg://user:pass@db.example.com:5432/invoicetruth",
            object_storage_endpoint="https://storage.example.com",
            object_storage_bucket="production-bucket",
            object_storage_access_key="access-key-reference",
            object_storage_secret_key="non-local-secret-value",
            session_secret="production-session-secret-must-be-long-enough",
            oidc_issuer="https://id.example.com",
            oidc_client_id="client-id",
            oidc_client_secret="client-secret",
            oidc_redirect_uri="https://api.example.com/api/v1/auth/oidc/callback",
        )
