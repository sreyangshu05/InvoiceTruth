"""IntegrationHub Provider Registry.

P16-005 — Integration Capability Registry & Provider Discovery.

Central registry for provider discovery, capability lookup, and provider selection.
"""

from __future__ import annotations

import logging

from invoicetruth.integrationhub.sdk.base import (
    ProviderAdapter,
    ProviderCapability,
)

_logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Extended provider registry with capability-based discovery."""

    def __init__(self) -> None:
        self._adapters: dict[str, ProviderAdapter] = {}
        self._capabilities: dict[str, ProviderCapability] = {}

    def register_adapter(self, adapter: ProviderAdapter) -> None:
        """Register a complete provider adapter."""
        name = adapter.provider_name

        if name in self._adapters:
            _logger.warning(
                "Provider adapter already registered, replacing", extra={"provider": name}
            )

        self._adapters[name] = adapter
        self._capabilities[name] = adapter.capability

        _logger.info(
            "Registered provider adapter",
            extra={"provider": name, "capabilities": adapter.supported_capabilities},
        )

    def unregister_adapter(self, name: str) -> bool:
        """Unregister a provider adapter."""
        if name not in self._adapters:
            return False

        self._adapters[name]
        del self._adapters[name]
        del self._capabilities[name]

        # Note: Base registry doesn't support unregistration easily
        # In production, would need to rebuild or track registrations
        _logger.info("Unregistered provider adapter", extra={"provider": name})
        return True

    def get_adapter(self, name: str) -> ProviderAdapter | None:
        """Get adapter by name."""
        return self._adapters.get(name)

    def get_capability(self, name: str) -> ProviderCapability | None:
        """Get provider capability by name."""
        return self._capabilities.get(name)

    def list_adapters(self) -> list[str]:
        """List all registered adapter names."""
        return list(self._adapters.keys())

    def list_capabilities(self) -> list[ProviderCapability]:
        """List all registered provider capabilities."""
        return list(self._capabilities.values())

    def find_providers_by_category(self, category: str) -> list[ProviderCapability]:
        """Find providers by category."""
        return [cap for cap in self._capabilities.values() if cap.category == category]

    def find_providers_by_country(self, country_code: str) -> list[ProviderCapability]:
        """Find providers supporting a specific country."""
        return [
            cap for cap in self._capabilities.values() if country_code in cap.supported_countries
        ]

    def find_providers_by_currency(self, currency_code: str) -> list[ProviderCapability]:
        """Find providers supporting a specific currency."""
        return [
            cap for cap in self._capabilities.values() if currency_code in cap.supported_currencies
        ]

    def find_providers_by_resource(self, resource_type: str) -> list[ProviderCapability]:
        """Find providers supporting a specific resource type."""
        return [
            cap for cap in self._capabilities.values() if resource_type in cap.supported_resources
        ]

    def find_providers_by_capability(self, capability: str) -> list[ProviderCapability]:
        """Find providers with a specific capability."""
        providers = []
        for _name, adapter in self._adapters.items():
            if capability in adapter.supported_capabilities:
                providers.append(adapter.capability)
        return providers

    def select_provider(
        self,
        category: str | None = None,
        country_code: str | None = None,
        currency_code: str | None = None,
        resource_type: str | None = None,
        required_capabilities: list[str] | None = None,
        preferred: list[str] | None = None,
    ) -> ProviderAdapter | None:
        """Select best provider based on criteria.

        Args:
            category: Provider category filter
            country_code: Required country support
            currency_code: Required currency support
            resource_type: Required resource type support
            required_capabilities: Required capability codes
            preferred: Preferred provider names in order

        Returns:
            Selected provider adapter or None if none suitable
        """
        candidates = list(self._adapters.values())

        # Filter by category
        if category:
            candidates = [a for a in candidates if a.capability.category == category]

        # Filter by country
        if country_code:
            candidates = [a for a in candidates if country_code in a.capability.supported_countries]

        # Filter by currency
        if currency_code:
            candidates = [
                a for a in candidates if currency_code in a.capability.supported_currencies
            ]

        # Filter by resource type
        if resource_type:
            candidates = [
                a for a in candidates if resource_type in a.capability.supported_resources
            ]

        # Filter by required capabilities
        if required_capabilities:
            candidates = [
                a
                for a in candidates
                if all(c in a.supported_capabilities for c in required_capabilities)
            ]

        if not candidates:
            return None

        # Check preferred providers first
        if preferred:
            for name in preferred:
                for adapter in candidates:
                    if adapter.provider_name == name:
                        return adapter

        # Select based on criteria (prefer sandbox for dev, lower cost, higher rate limits)
        def score_adapter(adapter: ProviderAdapter) -> tuple:
            cap = adapter.capability
            score = 0

            # Prefer providers with more capabilities
            score += len(adapter.supported_capabilities)

            # Prefer sandbox available (for development)
            if cap.sandbox_available:
                score += 10

            # Prefer lower cost
            if cap.estimated_cost_per_sync:
                try:
                    cost = float(cap.estimated_cost_per_sync)
                    score -= cost * 100  # Lower cost = higher score
                except ValueError:
                    pass

            # Prefer higher rate limits
            if cap.rate_limit_rpm:
                score += min(cap.rate_limit_rpm / 100, 50)

            # Prefer webhook support
            if cap.supports_webhooks:
                score += 5

            return (-score, adapter.provider_name)  # Negative for ascending sort

        candidates.sort(key=score_adapter)
        return candidates[0] if candidates else None


# Global registry instance
provider_registry = ProviderRegistry()


def register_provider(adapter: ProviderAdapter) -> None:
    """Register a provider adapter in the global registry."""
    provider_registry.register_adapter(adapter)


def get_provider(name: str) -> ProviderAdapter | None:
    """Get a provider adapter by name."""
    return provider_registry.get_adapter(name)


def get_provider_capability(name: str) -> ProviderCapability | None:
    """Get provider capability by name."""
    return provider_registry.get_capability(name)


def list_providers() -> list[str]:
    """List all registered provider names."""
    return provider_registry.list_adapters()


def list_provider_capabilities() -> list[ProviderCapability]:
    """List all registered provider capabilities."""
    return provider_registry.list_capabilities()


def select_provider(
    category: str | None = None,
    country_code: str | None = None,
    currency_code: str | None = None,
    resource_type: str | None = None,
    required_capabilities: list[str] | None = None,
    preferred: list[str] | None = None,
) -> ProviderAdapter | None:
    """Select best provider based on criteria."""
    return provider_registry.select_provider(
        category=category,
        country_code=country_code,
        currency_code=currency_code,
        resource_type=resource_type,
        required_capabilities=required_capabilities,
        preferred=preferred,
    )


def find_providers_by_category(category: str) -> list[ProviderCapability]:
    """Find providers by category."""
    return provider_registry.find_providers_by_category(category)


def find_providers_by_country(country_code: str) -> list[ProviderCapability]:
    """Find providers supporting a specific country."""
    return provider_registry.find_providers_by_country(country_code)


def find_providers_by_currency(currency_code: str) -> list[ProviderCapability]:
    """Find providers supporting a specific currency."""
    return provider_registry.find_providers_by_currency(currency_code)


def find_providers_by_resource(resource_type: str) -> list[ProviderCapability]:
    """Find providers supporting a specific resource type."""
    return provider_registry.find_providers_by_resource(resource_type)


def find_providers_by_capability(capability: str) -> list[ProviderCapability]:
    """Find providers with a specific capability."""
    return provider_registry.find_providers_by_capability(capability)
