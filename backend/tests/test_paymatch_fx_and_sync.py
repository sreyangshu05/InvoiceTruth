"""Tests for PayMatch FX provider adapter and EntityLink merge sync handler."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from invoicetruth.paymatch.entitylink_sync import handle_entity_merge_event
from invoicetruth.paymatch.fx_provider import (
    FXConfigurationError,
    ManualFXRateProvider,
    build_fx_provider,
)


def test_manual_fx_rate_provider_supports_identity_direct_and_inverse() -> None:
    provider = ManualFXRateProvider({("USD", "EUR"): Decimal("0.92")})
    assert provider.get_rate("USD", "USD") == Decimal("1")
    assert provider.get_rate("usd", "eur") == Decimal("0.92")
    assert provider.get_rate("EUR", "USD") == Decimal("1.086957")

    with pytest.raises(KeyError):
        provider.get_rate("USD", "JPY")


def test_build_fx_provider_defaults_to_manual_and_gates_fixer_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("INVOICETRUTH_FX_PROVIDER", raising=False)
    monkeypatch.delenv("INVOICETRUTH_FX_FIXER_API_KEY", raising=False)

    assert isinstance(build_fx_provider(), ManualFXRateProvider)

    with pytest.raises(FXConfigurationError):
        build_fx_provider("fixer")

    with pytest.raises(FXConfigurationError):
        build_fx_provider("unknown_provider")


def test_handle_entity_merge_event_validates_name_and_handles_noop() -> None:
    org_id, entity_id = uuid4(), uuid4()
    with pytest.raises(ValueError):
        handle_entity_merge_event(
            None,  # type: ignore[arg-type]
            organization_id=org_id,
            source_entity_id=entity_id,
            target_entity_id=uuid4(),
            target_legal_name="   ",
        )

    assert handle_entity_merge_event(
        None,  # type: ignore[arg-type]
        organization_id=org_id,
        source_entity_id=entity_id,
        target_entity_id=entity_id,
        target_legal_name="Acme Corp",
    ) == {"purchase_orders": 0, "purchase_invoices": 0, "shipments": 0}
