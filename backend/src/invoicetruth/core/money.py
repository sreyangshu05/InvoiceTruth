from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Final

from pydantic import GetCoreSchemaHandler
from pydantic_core import core_schema

MONEY_QUANTIZE: Final = Decimal("0.0001")
MONEY_MAX_DIGITS: Final = 18
MONEY_DECIMAL_PLACES: Final = 4


class MoneyParseError(ValueError):
    """Raised when a financial amount is not an exact decimal string."""


def parse_decimal_string(value: object, *, places: int = MONEY_DECIMAL_PLACES) -> Decimal:
    if isinstance(value, bool) or isinstance(value, int) and not isinstance(value, bool):
        raise MoneyParseError("Financial amounts must be exact decimal strings, not numbers")
    if isinstance(value, float):
        raise MoneyParseError("Binary floating-point amounts are not allowed")
    if not isinstance(value, str):
        raise MoneyParseError("Financial amounts must be exact decimal strings")
    text = value.strip()
    if text == "" or any(char in text for char in ("e", "E", "inf", "Inf", "nan", "NaN")):
        raise MoneyParseError("Financial amounts must be finite decimal strings")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise MoneyParseError("Financial amounts must be exact decimal strings") from exc
    if amount != amount.quantize(Decimal(10) ** -places) and amount.as_tuple().exponent < -places:
        raise MoneyParseError(f"Amount exceeds {places} decimal places")
    _, digits, exponent = amount.as_tuple()
    scale = -exponent if exponent < 0 else 0
    precision = len(digits)
    if precision - scale > MONEY_MAX_DIGITS - MONEY_DECIMAL_PLACES:
        raise MoneyParseError("Amount exceeds supported precision")
    return amount


def quantize_money(amount: Decimal) -> Decimal:
    return amount.quantize(MONEY_QUANTIZE, rounding=ROUND_HALF_UP)


def format_money(amount: Decimal) -> str:
    return format(quantize_money(amount), "f")


class DecimalString:
    """Pydantic-compatible exact decimal string for API contracts."""

    @classmethod
    def __get_pydantic_core_schema__(
        cls, _source: type, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        def validate(value: object) -> str:
            return format_money(parse_decimal_string(value))

        return core_schema.no_info_plain_validator_function(validate)
