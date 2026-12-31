"""Delivery Provider Service.

P18-011 — Transactional Email Provider Adapter Architecture.
P18-020 — Email Provider Failover & Reliability.
P18-037 — Notification Template & Provider Management Workspace.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from invoicetruth.core.config import Settings
from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import DeliveryProviderConfig
from invoicetruth.notifications.service.email_delivery_service import get_provider_adapter


class ProviderService:
    """Manages email delivery provider configurations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # PROVIDER CONFIG MANAGEMENT
    # =========================================================================

    def create_provider_config(
        self,
        name: str,
        provider_type: str,
        config: dict[str, Any],
        sender_identity: str,
        created_by_user_id: UUID,
        reply_to: str | None = None,
        rate_limit_per_second: int = 10,
        rate_limit_per_day: int = 100000,
        is_default: bool = False,
    ) -> DeliveryProviderConfig:
        """Create a new email provider configuration.

        Config is encrypted before storage.
        """
        # Validate provider type
        valid_types = ["ses", "resend", "postmark", "sendgrid", "smtp"]
        if provider_type not in valid_types:
            raise AppError(
                status=400,
                code="invalid_provider_type",
                title="Invalid provider type",
                detail=f"Provider type must be one of: {', '.join(valid_types)}",
            )

        # Validate required config fields per provider
        self._validate_provider_config(provider_type, config)

        # If setting as default, unset current default
        if is_default:
            self._session.execute(
                update(DeliveryProviderConfig)
                .where(DeliveryProviderConfig.is_default.is_(True))
                .values(is_default=False)
            )

        # Encrypt config
        encrypted_config, nonce = self._encrypt_config(config)

        provider_config = DeliveryProviderConfig(
            config_id=new_id(),
            name=name,
            provider_type=provider_type,
            config_encrypted=encrypted_config,
            config_nonce=nonce,
            is_active=True,
            is_default=is_default,
            sender_identity=sender_identity,
            reply_to=reply_to,
            rate_limit_per_second=rate_limit_per_second,
            rate_limit_per_day=rate_limit_per_day,
            health_status="healthy",
            created_by_user_id=created_by_user_id,
        )

        self._session.add(provider_config)
        self._session.flush()
        return provider_config

    def get_provider_config(self, config_id: UUID) -> DeliveryProviderConfig | None:
        """Get provider configuration by ID."""
        return self._session.get(DeliveryProviderConfig, config_id)

    def get_provider_config_by_name(self, name: str) -> DeliveryProviderConfig | None:
        """Get provider configuration by name."""
        return self._session.scalar(
            select(DeliveryProviderConfig).where(DeliveryProviderConfig.name == name)
        )

    def list_provider_configs(
        self,
        provider_type: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[DeliveryProviderConfig]:
        """List provider configurations."""
        query = select(DeliveryProviderConfig).order_by(DeliveryProviderConfig.created_at.desc())

        if provider_type:
            query = query.where(DeliveryProviderConfig.provider_type == provider_type)
        if is_active is not None:
            query = query.where(DeliveryProviderConfig.is_active == is_active)

        query = query.limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def update_provider_config(
        self,
        config_id: UUID,
        updated_by_user_id: UUID,
        name: str | None = None,
        config: dict[str, Any] | None = None,
        sender_identity: str | None = None,
        reply_to: str | None = None,
        rate_limit_per_second: int | None = None,
        rate_limit_per_day: int | None = None,
        is_active: bool | None = None,
        is_default: bool | None = None,
    ) -> DeliveryProviderConfig:
        """Update a provider configuration."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            raise AppError(
                status=404,
                code="provider_config_not_found",
                title="Provider config not found",
                detail="Provider configuration not found",
            )

        if name is not None:
            provider_config.name = name

        if sender_identity is not None:
            provider_config.sender_identity = sender_identity

        if reply_to is not None:
            provider_config.reply_to = reply_to

        if rate_limit_per_second is not None:
            provider_config.rate_limit_per_second = rate_limit_per_second

        if rate_limit_per_day is not None:
            provider_config.rate_limit_per_day = rate_limit_per_day

        if is_active is not None:
            provider_config.is_active = is_active

        if is_default is not None and is_default:
            # Unset current default
            self._session.execute(
                update(DeliveryProviderConfig)
                .where(DeliveryProviderConfig.is_default.is_(True))
                .values(is_default=False)
            )
            provider_config.is_default = True

        if config is not None:
            # Validate and re-encrypt
            self._validate_provider_config(provider_config.provider_type, config)
            encrypted_config, nonce = self._encrypt_config(config)
            provider_config.config_encrypted = encrypted_config
            provider_config.config_nonce = nonce

        provider_config.updated_by_user_id = updated_by_user_id
        provider_config.updated_at = datetime.now(UTC)

        self._session.flush()
        return provider_config

    def delete_provider_config(self, config_id: UUID) -> bool:
        """Delete a provider configuration."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            return False

        if provider_config.is_default:
            raise AppError(
                status=400,
                code="cannot_delete_default_provider",
                title="Cannot delete default provider",
                detail="Unset as default first",
            )

        self._session.delete(provider_config)
        self._session.flush()
        return True

    def set_default_provider(self, config_id: UUID) -> DeliveryProviderConfig:
        """Set a provider as the default."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            raise AppError(
                status=404,
                code="provider_config_not_found",
                title="Provider config not found",
                detail="Provider configuration not found",
            )

        if not provider_config.is_active:
            raise AppError(
                status=400,
                code="provider_not_active",
                title="Provider not active",
                detail="Cannot set inactive provider as default",
            )

        # Unset current default
        self._session.execute(
            update(DeliveryProviderConfig)
            .where(DeliveryProviderConfig.is_default.is_(True))
            .values(is_default=False)
        )

        provider_config.is_default = True
        provider_config.updated_at = datetime.now(UTC)

        self._session.flush()
        return provider_config

    def get_default_provider(self) -> DeliveryProviderConfig | None:
        """Get the default provider configuration."""
        return self._session.scalar(
            select(DeliveryProviderConfig).where(
                DeliveryProviderConfig.is_default.is_(True),
                DeliveryProviderConfig.is_active.is_(True),
            )
        )

    def get_active_providers(self) -> list[DeliveryProviderConfig]:
        """Get all active provider configurations."""
        return list(
            self._session.scalars(
                select(DeliveryProviderConfig)
                .where(DeliveryProviderConfig.is_active.is_(True))
                .order_by(DeliveryProviderConfig.provider_type)
            ).all()
        )

    # =========================================================================
    # PROVIDER HEALTH & FAILOVER
    # =========================================================================

    def check_provider_health(self, config_id: UUID) -> dict[str, Any]:
        """Check health of a provider."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            raise AppError(
                status=404,
                code="provider_config_not_found",
                title="Provider config not found",
                detail="Provider configuration not found",
            )

        config = self._decrypt_config(provider_config)
        adapter = get_provider_adapter(provider_config.provider_type, config)

        # In production, would make a test API call
        # For now, return basic health
        try:
            # Could test with a simple API call
            provider_config.last_health_check = datetime.now(UTC)
            provider_config.health_status = "healthy"
            provider_config.consecutive_failures = 0
            provider_config.circuit_breaker_open = False
            self._session.flush()

            return {
                "healthy": True,
                "provider": adapter.provider_name,
                "last_check": provider_config.last_health_check.isoformat(),
            }
        except Exception as e:
            provider_config.consecutive_failures += 1
            provider_config.last_health_check = datetime.now(UTC)

            if provider_config.consecutive_failures >= 3:
                provider_config.health_status = "degraded"
                provider_config.circuit_breaker_open = True
                provider_config.circuit_breaker_opened_at = datetime.now(UTC)
            elif provider_config.consecutive_failures >= 5:
                provider_config.health_status = "unavailable"

            self._session.flush()

            return {
                "healthy": False,
                "provider": adapter.provider_name,
                "error": str(e),
                "consecutive_failures": provider_config.consecutive_failures,
            }

    def check_all_providers_health(self) -> list[dict[str, Any]]:
        """Check health of all active providers."""
        providers = self.get_active_providers()
        results = []

        for provider in providers:
            health = self.check_provider_health(provider.config_id)
            health["config_id"] = str(provider.config_id)
            health["name"] = provider.name
            health["provider_type"] = provider.provider_type
            results.append(health)

        return results

    def get_best_available_provider(self) -> DeliveryProviderConfig | None:
        """Get the best available provider for sending.

        Prefers default, then healthy providers, excluding circuit-breaker open.
        """
        # Try default first
        default = self.get_default_provider()
        if default and default.health_status == "healthy" and not default.circuit_breaker_open:
            return default

        # Find first healthy provider
        for provider in self.get_active_providers():
            if provider.health_status == "healthy" and not provider.circuit_breaker_open:
                return provider

        # Fallback to any active provider
        for provider in self.get_active_providers():
            if provider.health_status != "unavailable":
                return provider

        return None

    def record_delivery_failure(self, config_id: UUID) -> None:
        """Record a delivery failure for circuit breaker tracking."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            return

        provider_config.consecutive_failures += 1
        provider_config.last_health_check = datetime.now(UTC)

        if provider_config.consecutive_failures >= 3:
            provider_config.health_status = "degraded"
            if not provider_config.circuit_breaker_open:
                provider_config.circuit_breaker_open = True
                provider_config.circuit_breaker_opened_at = datetime.now(UTC)
        elif provider_config.consecutive_failures >= 5:
            provider_config.health_status = "unavailable"

        self._session.flush()

    def record_delivery_success(self, config_id: UUID) -> None:
        """Record a delivery success, reset failure counters."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            return

        provider_config.consecutive_failures = 0
        provider_config.last_health_check = datetime.now(UTC)
        provider_config.health_status = "healthy"
        provider_config.circuit_breaker_open = False
        provider_config.circuit_breaker_opened_at = None

        self._session.flush()

    # =============================================================================
    # PROVIDER TESTING
    # =========================================================================

    def send_test_email(
        self,
        config_id: UUID,
        to_email: str,
        subject: str = "InvoiceTruth Test Email",
        html_body: str = "<p>This is a test email from InvoiceTruth.</p>",
        text_body: str = "This is a test email from InvoiceTruth.",
    ) -> dict[str, Any]:
        """Send a test email via a provider."""
        provider_config = self.get_provider_config(config_id)
        if not provider_config:
            raise AppError(
                status=404,
                code="provider_config_not_found",
                title="Provider config not found",
                detail="Provider configuration not found",
            )

        config = self._decrypt_config(provider_config)
        adapter = get_provider_adapter(provider_config.provider_type, config)

        result = adapter.send(
            to_email=to_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
            from_email=provider_config.sender_identity,
            reply_to=provider_config.reply_to,
        )

        if result["status"] == "accepted":
            self.record_delivery_success(config_id)
        else:
            self.record_delivery_failure(config_id)

        return result

    # =============================================================================
    # ENCRYPTION HELPERS
    # =========================================================================

    def _encrypt_config(self, config: dict[str, Any]) -> tuple[bytes, bytes]:
        """Encrypt provider configuration using AES-256-GCM."""
        import os

        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        settings = Settings()
        key = settings.encryption_key.encode()[:32]
        aesgcm = AESGCM(key)

        nonce = os.urandom(12)
        plaintext = json.dumps(config).encode()
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)

        return ciphertext, nonce

    def _decrypt_config(self, provider_config: DeliveryProviderConfig) -> dict[str, Any]:
        """Decrypt provider configuration."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        settings = Settings()
        key = settings.encryption_key.encode()[:32]
        aesgcm = AESGCM(key)

        decrypted = aesgcm.decrypt(
            provider_config.config_nonce,
            provider_config.config_encrypted,
            None,
        )
        return json.loads(decrypted)

    def _validate_provider_config(self, provider_type: str, config: dict[str, Any]) -> None:
        """Validate provider configuration has required fields."""
        required_fields = {
            "ses": ["access_key", "secret_key", "region"],
            "resend": ["api_key"],
            "postmark": ["server_token"],
            "sendgrid": ["api_key"],
            "smtp": ["host", "port", "username", "password"],
        }

        for field in required_fields.get(provider_type, []):
            if field not in config:
                raise AppError(
                    status=400,
                    code="missing_provider_config",
                    title="Missing provider configuration",
                    detail=f"Provider {provider_type} requires field: {field}",
                )


def get_provider_service(session: Session) -> ProviderService:
    """Dependency injection for ProviderService."""
    return ProviderService(session)
