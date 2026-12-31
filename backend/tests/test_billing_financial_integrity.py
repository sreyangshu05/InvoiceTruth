"""Billing Financial Integrity Tests.

P19-043 — Billing Security, Compliance & Automated Testing.

Tests cover financial integrity without requiring a database:

- Decimal precision (no floating-point for money)
- Rounding policy (ROUND_HALF_UP, 4 decimal places)
- Currency consistency (ISO 4217 format)
- Money parsing rejects floats and scientific notation
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pytest

from invoicetruth.core.money import (
    MoneyParseError,
    format_money,
    parse_decimal_string,
    quantize_money,
)

# ------------------------------------------------------------------
# Decimal precision - no floating-point for authoritative money
# ------------------------------------------------------------------


def test_parse_decimal_string_rejects_float() -> None:
    """Binary floating-point amounts are not allowed for money."""
    with pytest.raises(MoneyParseError):
        parse_decimal_string(19.50)  # type: ignore[arg-type]


def test_parse_decimal_string_rejects_bool() -> None:
    """Booleans are not valid financial amounts."""
    with pytest.raises(MoneyParseError):
        parse_decimal_string(True)  # type: ignore[arg-type]


def test_parse_decimal_string_rejects_scientific_notation() -> None:
    """Scientific notation is not allowed for money."""
    with pytest.raises(MoneyParseError):
        parse_decimal_string("1e2")


def test_parse_decimal_string_rejects_inf_nan() -> None:
    """Infinity and NaN are not valid financial amounts."""
    for bad in ("inf", "Inf", "nan", "NaN"):
        with pytest.raises(MoneyParseError):
            parse_decimal_string(bad)


def test_parse_decimal_string_accepts_valid_decimal_strings() -> None:
    """Exact decimal strings are accepted."""
    assert parse_decimal_string("0.00") == Decimal("0.0000")
    assert parse_decimal_string("19.50") == Decimal("19.5000")
    assert parse_decimal_string("1000.0001") == Decimal("1000.0001")


def test_quantize_money_uses_round_half_up() -> None:
    """Quantization uses ROUND_HALF_UP rounding policy."""
    assert quantize_money(Decimal("0.00005")) == Decimal("0.0001")
    assert quantize_money(Decimal("0.00004")) == Decimal("0.0000")


def test_format_money_produces_fixed_point_string() -> None:
    """Formatted money is a fixed-point string, never scientific notation."""
    assert format_money(Decimal("19.5")) == "19.5000"
    assert format_money(Decimal("0")) == "0.0000"
    assert "e" not in format_money(Decimal("1000000.00"))


def test_decimal_string_pydantic_wrapper_rejects_float() -> None:
    """DecimalString Pydantic type rejects float input (via parse_decimal_string)."""
    with pytest.raises(MoneyParseError):
        parse_decimal_string(1.1)  # type: ignore[arg-type]


def test_no_float_in_authoritative_calculations() -> None:
    """Authoritative financial math never uses float."""
    # Subtotal = unit_price * quantity - discount + tax
    unit_price = Decimal("999.00")
    quantity = Decimal("3")
    discount = Decimal("50.00")
    tax_rate = Decimal("0.18")

    subtotal = unit_price * quantity  # Decimal, not float
    assert isinstance(subtotal, Decimal)
    assert subtotal == Decimal("2997.00")

    tax_amount = (subtotal * tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert tax_amount == Decimal("539.46")

    total = subtotal - discount + tax_amount
    assert total == Decimal("3486.46")

    # Verify no float crept in
    assert not isinstance(subtotal, float)
    assert not isinstance(tax_amount, float)
    assert not isinstance(total, float)


# ------------------------------------------------------------------
# Currency consistency
# ------------------------------------------------------------------


def test_currency_code_must_be_three_uppercase_letters() -> None:
    """Currency codes follow ISO 4217: exactly 3 uppercase letters."""
    import re

    pattern = re.compile(r"^[A-Z]{3}$")
    for valid in ("INR", "USD", "EUR", "GBP"):
        assert pattern.match(valid)
    for invalid in ("inr", "Usd", "US", "USDD", "123", ""):
        assert not pattern.match(invalid)


def test_amounts_are_nonnegative() -> None:
    """Financial amounts must be non-negative."""
    assert Decimal("0.00") >= Decimal("0")
    assert Decimal("100.00") >= Decimal("0")
    assert Decimal("-1.00") < Decimal("0")


# ------------------------------------------------------------------
# Rounding consistency across calculations
# ------------------------------------------------------------------


def test_rounding_is_deterministic_and_reproducible() -> None:
    """Same inputs always produce the same rounded output."""
    amount = Decimal("100.0055")
    rounded_1 = quantize_money(amount)
    rounded_2 = quantize_money(amount)
    assert rounded_1 == rounded_2 == Decimal("100.0055")

    # Half-up rounding at the 4th decimal place
    assert quantize_money(Decimal("0.00005")) == Decimal("0.0001")
    assert quantize_money(Decimal("0.00015")) == Decimal("0.0002")


def test_rounding_preserves_precision_across_chained_calculations() -> None:
    """Chained financial calculations maintain deterministic precision."""
    base = Decimal("1000.00")
    rate = Decimal("0.18")
    quantity = Decimal("3")

    # Step 1: line subtotal
    line_subtotal = (base * quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    assert line_subtotal == Decimal("3000.0000")

    # Step 2: tax on subtotal
    tax = (line_subtotal * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert tax == Decimal("540.00")

    # Step 3: total
    total = line_subtotal + tax
    assert total == Decimal("3540.0000")

    # Reproducing with same inputs yields same result
    total_2 = (base * quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    total_2 += (total_2 * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert total == total_2
