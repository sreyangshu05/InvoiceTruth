"""Pluggable FX rate provider adapter for PayMatch (Manual, ECB, Fixer)."""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Protocol


class FXRateProvider(Protocol):
    def get_rate(self, base_currency: str, quote_currency: str) -> Decimal: ...


class FXConfigurationError(RuntimeError):
    """Raised when an external FX provider lacks required credentials."""


class ManualFXRateProvider:
    """In-memory deterministic FX rate table for offline/manual deployments."""

    def __init__(self, rates: dict[tuple[str, str], Decimal] | None = None) -> None:
        self._rates: dict[tuple[str, str], Decimal] = {
            (b.upper(), q.upper()): v for (b, q), v in (rates or {}).items()
        }

    def set_rate(self, base_currency: str, quote_currency: str, rate: Decimal) -> None:
        if rate <= 0:
            raise ValueError("FX rate must be positive")
        self._rates[(base_currency.upper(), quote_currency.upper())] = rate

    def get_rate(self, base_currency: str, quote_currency: str) -> Decimal:
        base, quote = base_currency.upper(), quote_currency.upper()
        if base == quote:
            return Decimal("1")
        if (base, quote) in self._rates:
            return self._rates[(base, quote)]
        if (quote, base) in self._rates:
            return (Decimal("1") / self._rates[(quote, base)]).quantize(Decimal("0.000001"))
        raise KeyError(f"No manual FX rate configured for {base}/{quote}")


class FixerFXRateProvider:
    """Fixer.io provider configuration gate (requires INVOICETRUTH_FX_FIXER_API_KEY)."""

    def __init__(self, api_key: str | None = None) -> None:
        resolved = (
            api_key
            if api_key is not None
            else os.environ.get("INVOICETRUTH_FX_FIXER_API_KEY", "")
        )
        if not resolved.strip():
            raise FXConfigurationError("INVOICETRUTH_FX_FIXER_API_KEY is required for Fixer FX")
        self._api_key = resolved.strip()

    def get_rate(self, base_currency: str, quote_currency: str) -> Decimal:
        if base_currency.upper() == quote_currency.upper():
            return Decimal("1")
        raise NotImplementedError(
            "Configure HTTP client transport in deployment to fetch live Fixer FX rates"
        )


def build_fx_provider(provider_name: str | None = None) -> FXRateProvider:
    """Select an FX rate provider from configuration (defaults to 'manual')."""
    name = (provider_name or os.environ.get("INVOICETRUTH_FX_PROVIDER") or "manual").strip().lower()
    if name == "manual":
        return ManualFXRateProvider()
    if name == "fixer":
        return FixerFXRateProvider()
    raise FXConfigurationError(f"Unsupported FX provider: {name}")
