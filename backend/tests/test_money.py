from __future__ import annotations

import pytest

from invoicetruth.core.money import MoneyParseError, format_money, parse_decimal_string


def test_parses_exact_decimal_string() -> None:
    assert format_money(parse_decimal_string("19.50")) == "19.5000"


def test_rejects_float() -> None:
    with pytest.raises(MoneyParseError):
        parse_decimal_string(1.1)  # type: ignore[arg-type]


def test_rejects_scientific_notation() -> None:
    with pytest.raises(MoneyParseError):
        parse_decimal_string("1e2")
