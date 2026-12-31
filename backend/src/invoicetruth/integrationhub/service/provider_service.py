"""IntegrationHub Provider Service.

P16-005 — Integration Capability Registry & Provider Discovery.

Manages the provider registry, capability discovery, and provider metadata.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    IntegrationAuditEvent,
    IntegrationDefinition,
    IntegrationProvider,
)
from invoicetruth.integrationhub.sdk.registry import provider_registry


class ProviderService:
    """Provider registry and capability management service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # PROVIDER REGISTRY (Admin only)
    # =========================================================================

    def create_provider(
        self,
        organization_id: UUID,
        user_id: UUID,
        name: str,
        display_name: str,
        category: str,
        auth_method: str,
        description: str | None = None,
        website_url: str | None = None,
        documentation_url: str | None = None,
        logo_url: str | None = None,
        oauth2_config: dict[str, Any] | None = None,
        api_key_config: dict[str, Any] | None = None,
        supported_countries: list[str] | None = None,
        supported_currencies: list[str] | None = None,
        supported_resources: list[str] | None = None,
        webhook_support: bool = False,
        webhook_events: list[str] | None = None,
        historical_data_access: bool = False,
        max_historical_days: int | None = None,
        rate_limit_rpm: int | None = None,
        rate_limit_rpd: int | None = None,
        sandbox_available: bool = False,
        known_restrictions: str | None = None,
        compliance_notes: str | None = None,
    ) -> IntegrationProvider:
        """Create a new integration provider (admin only)."""
        # Check admin capability
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integration providers",
            )

        # Validate category
        valid_categories = ["banking", "accounting", "payment_gateway", "erp", "business_app"]
        if category not in valid_categories:
            raise AppError(
                status=400,
                code="invalid_category",
                title="Invalid category",
                detail=f"Category must be one of: {', '.join(valid_categories)}",
            )

        # Validate auth method
        valid_auth_methods = ["oauth2", "api_key", "basic", "certificate", "custom"]
        if auth_method not in valid_auth_methods:
            raise AppError(
                status=400,
                code="invalid_auth_method",
                title="Invalid auth method",
                detail=f"Auth method must be one of: {', '.join(valid_auth_methods)}",
            )

        provider = IntegrationProvider(
            name=name,
            display_name=display_name,
            category=category,
            auth_method=auth_method,
            description=description,
            website_url=website_url,
            documentation_url=documentation_url,
            logo_url=logo_url,
            oauth2_config=oauth2_config,
            api_key_config=api_key_config,
            supported_countries=supported_countries or [],
            supported_currencies=supported_currencies or [],
            supported_resources=supported_resources or [],
            webhook_support=webhook_support,
            webhook_events=webhook_events,
            historical_data_access=historical_data_access,
            max_historical_days=max_historical_days,
            rate_limit_requests_per_minute=rate_limit_rpm,
            rate_limit_requests_per_day=rate_limit_rpd,
            sandbox_available=sandbox_available,
            known_restrictions=known_restrictions,
            compliance_notes=compliance_notes,
        )

        self._session.add(provider)
        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=None,
            event_type="provider.created",
            outcome="success",
            actor_user_id=user_id,
            resource_type="integration_provider",
            resource_id=provider.id,
            details={"name": name, "category": category},
        )

        return provider

    def get_provider(self, provider_id: UUID) -> IntegrationProvider:
        """Get provider by ID."""
        provider = self._session.get(IntegrationProvider, provider_id)
        if not provider:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail="Integration provider not found",
            )
        return provider

    def list_providers(
        self,
        category: str | None = None,
        status: str | None = None,
        country: str | None = None,
        currency: str | None = None,
    ) -> list[IntegrationProvider]:
        """List integration providers."""
        query = select(IntegrationProvider)

        if category:
            query = query.where(IntegrationProvider.category == category)
        if status:
            query = query.where(IntegrationProvider.status == status)
        if country:
            query = query.where(IntegrationProvider.supported_countries.contains([country]))
        # Currency filter would need JSONB contains

        query = query.order_by(IntegrationProvider.category, IntegrationProvider.display_name)
        return list(self._session.scalars(query).all())

    def update_provider(
        self,
        organization_id: UUID,
        user_id: UUID,
        provider_id: UUID,
        **kwargs,
    ) -> IntegrationProvider:
        """Update provider metadata (admin only)."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update integration providers",
            )

        provider = self._session.get(IntegrationProvider, provider_id)
        if not provider:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail="Integration provider not found",
            )

        allowed_fields = {
            "display_name",
            "description",
            "website_url",
            "documentation_url",
            "logo_url",
            "oauth2_config",
            "api_key_config",
            "supported_countries",
            "supported_currencies",
            "supported_resources",
            "webhook_support",
            "webhook_events",
            "historical_data_access",
            "max_historical_days",
            "rate_limit_requests_per_minute",
            "rate_limit_requests_per_day",
            "sandbox_available",
            "known_restrictions",
            "compliance_notes",
            "status",
            "version",
        }

        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(provider, key, value)

        provider.updated_at = datetime.now(UTC)
        self._session.flush()

        return provider

    def delete_provider(
        self,
        organization_id: UUID,
        user_id: UUID,
        provider_id: UUID,
    ) -> None:
        """Delete a provider (admin only)."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete integration providers",
            )

        provider = self._session.get(IntegrationProvider, provider_id)
        if not provider:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail="Integration provider not found",
            )

        # Check for existing definitions
        from invoicetruth.integrationhub.domain.models import IntegrationDefinition

        definitions_count = self._session.scalar(
            select(func.count(IntegrationDefinition.id)).where(
                IntegrationDefinition.provider_id == provider_id,
            )
        )

        if definitions_count > 0:
            raise AppError(
                status=400,
                code="provider_has_definitions",
                title="Provider has definitions",
                detail="Cannot delete provider with existing integration definitions",
            )

        self._session.delete(provider)
        self._session.flush()

    # =========================================================================
    # PROVIDER DEFINITIONS
    # =========================================================================

    def create_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        provider_id: UUID,
        code: str,
        name: str,
        description: str | None,
        connection_type: str,
        sync_direction: str = "pull",
        default_sync_interval_minutes: int = 60,
        supported_sync_strategies: list[str] | None = None,
        required_scopes: list[str] | None = None,
        optional_scopes: list[str] | None = None,
        resource_mappings: dict[str, Any] | None = None,
        default_field_mappings: dict[str, Any] | None = None,
        status_mappings: dict[str, Any] | None = None,
        webhook_config: dict[str, Any] | None = None,
        supports_incremental_sync: bool = True,
        supports_full_sync: bool = True,
        supports_real_time: bool = False,
    ) -> IntegrationDefinition:
        """Create an integration definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create integration definitions",
            )

        provider = self._session.get(IntegrationProvider, provider_id)
        if not provider:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail="Integration provider not found",
            )

        # Validate connection type
        valid_types = ["oauth2", "api_key", "webhook_only", "hybrid"]
        if connection_type not in valid_types:
            raise AppError(
                status=400,
                code="invalid_connection_type",
                title="Invalid connection type",
                detail=f"Connection type must be one of: {', '.join(valid_types)}",
            )

        valid_directions = ["pull", "push", "bidirectional"]
        if sync_direction not in valid_directions:
            raise AppError(
                status=400,
                code="invalid_sync_direction",
                title="Invalid sync direction",
                detail=f"Sync direction must be one of: {', '.join(valid_directions)}",
            )

        # Check code uniqueness
        existing = self._session.scalar(
            select(IntegrationDefinition).where(
                IntegrationDefinition.provider_id == provider_id,
                IntegrationDefinition.code == code,
            )
        )
        if existing:
            raise AppError(
                status=409,
                code="definition_code_exists",
                title="Definition code exists",
                detail="A definition with this code already exists for this provider",
            )

        definition = IntegrationDefinition(
            provider_id=provider_id,
            code=code,
            name=name,
            description=description,
            connection_type=connection_type,
            sync_direction=sync_direction,
            default_sync_interval_minutes=default_sync_interval_minutes,
            supported_sync_strategies=supported_sync_strategies or ["incremental", "full"],
            required_scopes=required_scopes,
            optional_scopes=optional_scopes,
            resource_mappings=resource_mappings,
            default_field_mappings=default_field_mappings,
            status_mappings=status_mappings,
            webhook_config=webhook_config,
            supports_incremental_sync=supports_incremental_sync,
            supports_full_sync=supports_full_sync,
            supports_real_time=supports_real_time,
            created_by_user_id=user_id,
        )

        self._session.add(definition)
        self._session.flush()

        return definition

    def get_definition(self, definition_id: UUID) -> IntegrationDefinition:
        """Get integration definition by ID."""
        definition = self._session.get(IntegrationDefinition, definition_id)
        if not definition:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Integration definition not found",
            )
        return definition

    def list_definitions(
        self,
        provider_id: UUID | None = None,
        is_active: bool | None = None,
    ) -> list[IntegrationDefinition]:
        """List integration definitions."""
        query = select(IntegrationDefinition)
        if provider_id:
            query = query.where(IntegrationDefinition.provider_id == provider_id)
        if is_active is not None:
            query = query.where(IntegrationDefinition.is_active == is_active)
        query = query.order_by(IntegrationDefinition.provider_id, IntegrationDefinition.name)
        return list(self._session.scalars(query).all())

    def update_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        definition_id: UUID,
        **kwargs,
    ) -> IntegrationDefinition:
        """Update integration definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update integration definitions",
            )

        definition = self._session.get(IntegrationDefinition, definition_id)
        if not definition:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Integration definition not found",
            )

        allowed_fields = {
            "name",
            "description",
            "connection_type",
            "sync_direction",
            "default_sync_interval_minutes",
            "supported_sync_strategies",
            "required_scopes",
            "optional_scopes",
            "resource_mappings",
            "default_field_mappings",
            "status_mappings",
            "webhook_config",
            "supports_incremental_sync",
            "supports_full_sync",
            "supports_real_time",
            "is_active",
            "version",
        }

        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(definition, key, value)

        definition.updated_at = datetime.now(UTC)
        self._session.flush()

        return definition

    def delete_definition(
        self,
        organization_id: UUID,
        user_id: UUID,
        definition_id: UUID,
    ) -> None:
        """Delete integration definition."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.provider.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete integration definitions",
            )

        definition = self._session.get(IntegrationDefinition, definition_id)
        if not definition:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Integration definition not found",
            )

        # Check for existing connections
        from invoicetruth.integrationhub.domain.models import IntegrationConnection

        connections_count = self._session.scalar(
            select(func.count(IntegrationConnection.id)).where(
                IntegrationConnection.definition_id == definition_id,
            )
        )

        if connections_count > 0:
            raise AppError(
                status=400,
                code="definition_has_connections",
                title="Definition has connections",
                detail="Cannot delete definition with existing connections",
            )

        self._session.delete(definition)
        self._session.flush()

    # =========================================================================
    # CAPABILITY REGISTRY (SDK)
    # =========================================================================

    def get_capability_matrix(self) -> dict[str, Any]:
        """Get full capability matrix for all registered providers."""

        return {
            "providers": [
                {
                    "name": cap.provider_name,
                    "category": cap.category,
                    "auth_methods": list(cap.auth_methods),
                    "supported_countries": list(cap.supported_countries),
                    "supported_currencies": list(cap.supported_currencies),
                    "supported_resources": list(cap.supported_resources),
                    "supports_webhooks": cap.supports_webhooks,
                    "supported_webhook_events": list(cap.supported_webhook_events)
                    if cap.supported_webhook_events
                    else [],
                    "supports_historical_sync": cap.supports_historical_sync,
                    "max_historical_days": cap.max_historical_days,
                    "rate_limit_rpm": cap.rate_limit_rpm,
                    "rate_limit_rpd": cap.rate_limit_rpd,
                    "sandbox_available": cap.sandbox_available,
                    "estimated_cost_per_sync": cap.estimated_cost_per_sync,
                    "cost_currency": cap.cost_currency,
                }
                for cap in provider_registry.list_capabilities()
            ],
            "categories": list(set(cap.category for cap in provider_registry.list_capabilities())),
        }

    def find_providers(
        self,
        category: str | None = None,
        country: str | None = None,
        currency: str | None = None,
        resource: str | None = None,
        capability: str | None = None,
    ) -> list[dict[str, Any]]:
        """Find providers matching criteria."""

        providers = provider_registry.select_provider(
            category=category,
            country_code=country,
            currency_code=currency,
            resource_type=resource,
            required_capabilities=[capability] if capability else None,
        )

        if providers:
            cap = providers.capability
            return [
                {
                    "name": cap.provider_name,
                    "category": cap.category,
                    "auth_methods": list(cap.auth_methods),
                    "supported_countries": list(cap.supported_countries),
                    "supported_currencies": list(cap.supported_currencies),
                    "supported_resources": list(cap.supported_resources),
                    "supports_webhooks": cap.supports_webhooks,
                    "supported_webhook_events": list(cap.supported_webhook_events)
                    if cap.supported_webhook_events
                    else [],
                    "supports_historical_sync": cap.supports_historical_sync,
                    "max_historical_days": cap.max_historical_days,
                    "rate_limit_rpm": cap.rate_limit_rpm,
                    "rate_limit_rpd": cap.rate_limit_rpd,
                    "sandbox_available": cap.sandbox_available,
                }
            ]

        return []

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _audit_log(
        self,
        organization_id: UUID,
        connection_id: UUID | None,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        event = IntegrationAuditEvent(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=actor_user_id,
            actor_type="user",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"provider-{resource_id or 'new'}",
        )
        self._session.add(event)
