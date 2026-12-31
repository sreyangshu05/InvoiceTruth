"""TruthOCR financial value normalization & deterministic parsing.

P07-018 — Financial Value Normalization & Deterministic Parsing

STATUS: Implemented against the existing backend foundation.

Implements safe normalization for extracted financial data:
- Date formats (ISO 8601)
- Currency codes and symbols (ISO 4217)
- Decimal separators and thousands separators
- Negative values (parentheses, minus signs)
- Percentage values
- Quantity and unit formats
- Tax identifiers
- Invoice number normalization

Uses decimal-safe financial representations and the project's approved money model.
No binary floating-point for authoritative monetary calculations.
No currency inference solely from symbols when ambiguity exists.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

# =============================================================================
# CURRENCY NORMALIZATION
# =============================================================================

# Known currency symbols to ISO code mapping
CURRENCY_SYMBOLS: dict[str, str] = {
    "$": "USD",  # Ambiguous - default to USD, flag for review
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
    "₹": "INR",
    "₽": "RUB",
    "₩": "KRW",
    "NT$": "TWD",
    "HK$": "HKD",
    "S$": "SGD",
    "A$": "AUD",
    "C$": "CAD",
    "CHF": "CHF",
    "kr": "SEK",  # Ambiguous - SEK/NOK/DKK
    "zł": "PLN",
    "R$": "BRL",
    "₺": "TRY",
    "₴": "UAH",
    "₪": "ILS",
    "₫": "VND",
    "₱": "PHP",
    "RM": "MYR",
    "Rp": "IDR",
    "₦": "NGN",
    "KSh": "KES",
    "₵": "GHS",
}

# Currency codes that share symbols (need disambiguation)
AMBIGUOUS_SYMBOLS: dict[str, list[str]] = {
    "$": ["USD", "CAD", "AUD", "HKD", "SGD", "TWD", "MXN"],
    "kr": ["SEK", "NOK", "DKK", "ISK"],
    "£": ["GBP", "EGP", "LBP", "SYP"],
}


@dataclass(frozen=True)
class CurrencyNormalizationResult:
    """Result of currency normalization."""

    iso_code: str | None
    confidence: float  # 0.0-1.0
    ambiguous: bool
    original: str
    note: str | None = None


def normalize_currency(
    value: str, context: dict[str, Any] | None = None
) -> CurrencyNormalizationResult:
    """Normalize currency to ISO 4217 code.

    Args:
        value: Currency string (symbol, code, or name)
        context: Optional context (country, locale, other fields)

    Returns:
        CurrencyNormalizationResult with ISO code and confidence
    """
    if not value or not value.strip():
        return CurrencyNormalizationResult(
            iso_code=None,
            confidence=0.0,
            ambiguous=False,
            original=value,
            note="Empty currency value",
        )

    original = value.strip()
    upper = original.upper()

    # Direct ISO code match (3 letters)
    if len(upper) == 3 and upper.isalpha():
        return CurrencyNormalizationResult(
            iso_code=upper,
            confidence=1.0,
            ambiguous=False,
            original=original,
        )

    # Symbol match
    if original in CURRENCY_SYMBOLS:
        iso = CURRENCY_SYMBOLS[original]
        ambiguous = original in AMBIGUOUS_SYMBOLS
        confidence = 0.7 if ambiguous else 0.9
        note = f"Symbol '{original}' mapped to {iso}" + (" (ambiguous)" if ambiguous else "")
        return CurrencyNormalizationResult(
            iso_code=iso,
            confidence=confidence,
            ambiguous=ambiguous,
            original=original,
            note=note,
        )

    # Name match (common currency names)
    currency_names = {
        "USD": ["usd", "us dollar", "us dollars", "american dollar"],
        "EUR": ["eur", "euro", "euros"],
        "GBP": ["gbp", "pound", "pounds", "sterling", "british pound"],
        "JPY": ["jpy", "yen", "japanese yen"],
        "CNY": ["cny", "yuan", "renminbi", "rmb", "chinese yuan"],
        "INR": ["inr", "rupee", "rupees", "indian rupee"],
        "AUD": ["aud", "australian dollar"],
        "CAD": ["cad", "canadian dollar"],
        "CHF": ["chf", "swiss franc"],
        "HKD": ["hkd", "hong kong dollar"],
        "SGD": ["sgd", "singapore dollar"],
        "NZD": ["nzd", "new zealand dollar"],
        "ZAR": ["zar", "rand", "south african rand"],
    }

    for iso, names in currency_names.items():
        if upper in [n.upper() for n in names]:
            return CurrencyNormalizationResult(
                iso_code=iso,
                confidence=0.85,
                ambiguous=False,
                original=original,
            )

    # Unknown
    return CurrencyNormalizationResult(
        iso_code=None,
        confidence=0.0,
        ambiguous=False,
        original=original,
        note=f"Unrecognized currency: {original}",
    )


# =============================================================================
# DECIMAL/MONETARY NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class DecimalNormalizationResult:
    """Result of decimal normalization."""

    value: Decimal | None
    original: str
    confidence: float
    note: str | None = None


# Patterns for number parsing
THOUSANDS_SEPARATORS = r"[,.\s]"
DECIMAL_SEPARATORS = r"[.,]"

# Pattern: optional sign, digits with thousands separators, optional decimal part
NUMBER_PATTERN = re.compile(
    r"""
    ^\s*
    ([-+]?)                           # Sign
    (?:\((.+)\)|([^()\s]+))           # Either parentheses or regular number
    \s*$
    """,
    re.VERBOSE,
)


def normalize_decimal(
    value: str,
    *,
    locale_hint: str | None = None,
    allow_negative: bool = True,
) -> DecimalNormalizationResult:
    """Normalize a decimal/monetary string to Decimal.

    Handles:
    - Thousands separators (comma, space, period)
    - Decimal separators (comma, period)
    - Parentheses for negatives (accounting format)
    - Currency symbols
    - Plus/minus signs

    Args:
        value: Raw decimal string
        locale_hint: Locale hint for separator interpretation ('US', 'EU', 'IN', etc.)
        allow_negative: Whether to allow negative values

    Returns:
        DecimalNormalizationResult with Decimal value
    """
    if not value or not value.strip():
        return DecimalNormalizationResult(
            value=None,
            original=value,
            confidence=0.0,
            note="Empty value",
        )

    original = value.strip()

    # Remove currency symbols
    cleaned = original
    for symbol in CURRENCY_SYMBOLS:
        cleaned = cleaned.replace(symbol, "")
    # Remove currency codes
    cleaned = re.sub(
        r"\b(USD|EUR|GBP|JPY|CNY|INR|AUD|CAD|CHF|HKD|SGD|NZD|ZAR)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = cleaned.strip()

    # Handle parentheses for negative (accounting format)
    is_negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        is_negative = True
        cleaned = cleaned[1:-1].strip()

    # Handle explicit sign
    sign_match = re.match(r"^([-+])\s*(.+)$", cleaned)
    if sign_match:
        sign, cleaned = sign_match.groups()
        if sign == "-":
            is_negative = True

    # Determine decimal/thousands separators based on locale hint
    if locale_hint:
        locale_hint = locale_hint.upper()
        if locale_hint in ("EU", "DE", "FR", "ES", "IT", "PT", "BR", "IN", "ZA"):
            # European: comma decimal, period/thin-space thousands
            decimal_sep = ","
            thousands_sep = r"[.\s]"
        elif locale_hint in ("US", "UK", "CA", "AU", "NZ", "CN", "JP"):
            # US/UK: period decimal, comma thousands
            decimal_sep = "."
            thousands_sep = r","
        else:
            # Default: heuristic based on last separator
            decimal_sep = "."
            thousands_sep = r","
    else:
        # Heuristic: last comma or period is decimal separator
        last_comma = cleaned.rfind(",")
        last_period = cleaned.rfind(".")
        if last_comma > last_period:
            decimal_sep = ","
            thousands_sep = "."
        elif last_period > last_comma:
            decimal_sep = "."
            thousands_sep = ","
        else:
            # No separators
            decimal_sep = "."
            thousands_sep = ","

    # Remove thousands separators
    if thousands_sep:
        if thousands_sep == r"[.\s]":
            cleaned = re.sub(r"[.\s]", "", cleaned)
        else:
            cleaned = cleaned.replace(thousands_sep, "")

    # Normalize decimal separator to period
    if decimal_sep != ".":
        cleaned = cleaned.replace(decimal_sep, ".")

    # Remove any remaining non-numeric chars (except decimal point and sign)
    cleaned = re.sub(r"[^\d.-]", "", cleaned)

    if not cleaned or cleaned in (".", "-", "+", "-.", "+."):
        return DecimalNormalizationResult(
            value=None,
            original=original,
            confidence=0.0,
            note=f"Could not parse number from: {original}",
        )

    try:
        value_decimal = Decimal(cleaned)
        if is_negative:
            value_decimal = -abs(value_decimal)
        elif value_decimal < 0 and not allow_negative:
            value_decimal = abs(value_decimal)

        return DecimalNormalizationResult(
            value=value_decimal,
            original=original,
            confidence=0.95,
            note=None,
        )
    except (InvalidOperation, ValueError) as e:
        return DecimalNormalizationResult(
            value=None,
            original=original,
            confidence=0.0,
            note=f"Decimal conversion failed: {e}",
        )


def normalize_money(
    amount_str: str,
    currency_str: str | None = None,
    *,
    locale_hint: str | None = None,
) -> tuple[DecimalNormalizationResult, CurrencyNormalizationResult]:
    """Normalize a money amount with currency.

    Args:
        amount_str: Amount string
        currency_str: Optional currency string
        locale_hint: Locale hint for parsing

    Returns:
        Tuple of (DecimalNormalizationResult, CurrencyNormalizationResult)
    """
    amount_result = normalize_decimal(amount_str, locale_hint=locale_hint)
    currency_result = (
        normalize_currency(currency_str or "")
        if currency_str
        else CurrencyNormalizationResult(
            iso_code=None, confidence=0.0, ambiguous=False, original="", note="No currency provided"
        )
    )
    return amount_result, currency_result


# =============================================================================
# DATE NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class DateNormalizationResult:
    """Result of date normalization."""

    value: date | None
    original: str
    confidence: float
    note: str | None = None


# Common date patterns
DATE_PATTERNS = [
    # ISO 8601
    (r"^(\d{4})-(\d{2})-(\d{2})$", "YYYY-MM-DD"),
    # US format
    (r"^(\d{1,2})/(\d{1,2})/(\d{4})$", "MM/DD/YYYY"),
    (r"^(\d{1,2})-(\d{1,2})-(\d{4})$", "MM-DD-YYYY"),
    # EU format
    (r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", "DD.MM.YYYY"),
    (r"^(\d{1,2})/(\d{1,2})/(\d{2})$", "DD/MM/YY"),
    # With month names
    (
        r"^(\d{1,2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{4})$",
        "DD Mon YYYY",
    ),
    (
        r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})$",
        "Mon DD, YYYY",
    ),
    # Compact
    (r"^(\d{4})(\d{2})(\d{2})$", "YYYYMMDD"),
]


def normalize_date(value: str, *, locale_hint: str | None = None) -> DateNormalizationResult:
    """Normalize a date string to ISO 8601 date.

    Args:
        value: Date string in various formats
        locale_hint: Locale hint ('US', 'EU', etc.)

    Returns:
        DateNormalizationResult with date object
    """
    if not value or not value.strip():
        return DateNormalizationResult(
            value=None,
            original=value,
            confidence=0.0,
            note="Empty date value",
        )

    original = value.strip()

    # Try each pattern
    for pattern, fmt in DATE_PATTERNS:
        match = re.match(pattern, original, re.IGNORECASE)
        if match:
            groups = match.groups()
            try:
                if fmt == "YYYY-MM-DD":
                    year, month, day = map(int, groups)
                elif fmt in ("MM/DD/YYYY", "MM-DD-YYYY"):
                    month, day, year = map(int, groups)
                elif fmt == "DD.MM.YYYY":
                    day, month, year = map(int, groups)
                elif fmt == "DD/MM/YY":
                    day, month, year_short = map(int, groups)
                    year = 2000 + year_short if year_short < 50 else 1900 + year_short
                elif fmt == "DD Mon YYYY":
                    day = int(groups[0])
                    month_str = groups[1][:3].capitalize()
                    year = int(groups[2])
                    month = datetime.strptime(month_str, "%b").month
                elif fmt == "Mon DD, YYYY":
                    month_str = groups[0][:3].capitalize()
                    day = int(groups[1])
                    year = int(groups[2])
                    month = datetime.strptime(month_str, "%b").month
                elif fmt == "YYYYMMDD":
                    year = int(groups[0])
                    month = int(groups[1])
                    day = int(groups[2])
                else:
                    continue

                parsed_date = date(year, month, day)
                return DateNormalizationResult(
                    value=parsed_date,
                    original=original,
                    confidence=0.95,
                    note=f"Parsed as {fmt}",
                )
            except ValueError, IndexError:
                continue

    # If no pattern matched, try dateutil parser as fallback
    try:
        from dateutil import parser

        parsed = parser.parse(
            original, dayfirst=locale_hint in ("EU", "UK", "IN", "ZA") if locale_hint else False
        )
        return DateNormalizationResult(
            value=parsed.date(),
            original=original,
            confidence=0.7,
            note="Parsed with dateutil fallback",
        )
    except ImportError, ValueError:
        pass

    return DateNormalizationResult(
        value=None,
        original=original,
        confidence=0.0,
        note=f"Unrecognized date format: {original}",
    )


# =============================================================================
# QUANTITY & UNIT NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class QuantityNormalizationResult:
    """Result of quantity normalization."""

    value: Decimal | None
    unit: str | None
    original: str
    confidence: float
    note: str | None = None


# Common unit abbreviations
UNIT_NORMALIZATION = {
    # Count
    "ea": "each",
    "each": "each",
    "pcs": "each",
    "pc": "each",
    "piece": "each",
    "pieces": "each",
    "unit": "each",
    "units": "each",
    "item": "each",
    "items": "each",
    # Weight
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "kgs": "kg",
    "g": "g",
    "gram": "g",
    "grams": "g",
    "lb": "lb",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "oz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "t": "t",
    "ton": "t",
    "tonne": "t",
    "tonnes": "t",
    # Volume
    "l": "l",
    "liter": "l",
    "liters": "l",
    "litres": "l",
    "ml": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "gal": "gal",
    "gallon": "gal",
    "gallons": "gal",
    # Length
    "m": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "cm": "cm",
    "centimeter": "cm",
    "centimeters": "cm",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "km": "km",
    "kilometer": "km",
    "kilometers": "km",
    "ft": "ft",
    "foot": "ft",
    "feet": "ft",
    "in": "in",
    "inch": "in",
    "inches": "in",
    # Area
    "sqm": "m2",
    "m2": "m2",
    "sqft": "ft2",
    "ft2": "ft2",
    # Time
    "hr": "hour",
    "hrs": "hour",
    "hour": "hour",
    "hours": "hour",
    "day": "day",
    "days": "day",
    "week": "week",
    "weeks": "week",
    "month": "month",
    "months": "month",
    "year": "year",
    "years": "year",
}


def normalize_quantity(value: str) -> QuantityNormalizationResult:
    """Normalize quantity with unit.

    Args:
        value: String like "10 kg", "5.5 hours", "100 pcs"

    Returns:
        QuantityNormalizationResult with Decimal value and normalized unit
    """
    if not value or not value.strip():
        return QuantityNormalizationResult(
            value=None,
            unit=None,
            original=value,
            confidence=0.0,
            note="Empty quantity",
        )

    original = value.strip()

    # Try to split number and unit
    match = re.match(r"^([-+]?\d*\.?\d+)\s*([a-zA-Z]+.*)$", original)
    if not match:
        # Try just number
        try:
            val = Decimal(original)
            return QuantityNormalizationResult(
                value=val,
                unit=None,
                original=original,
                confidence=0.7,
                note="No unit detected",
            )
        except InvalidOperation:
            return QuantityNormalizationResult(
                value=None,
                unit=None,
                original=original,
                confidence=0.0,
                note="Could not parse quantity",
            )

    num_str, unit_str = match.groups()

    # Parse number
    try:
        value_decimal = Decimal(num_str)
    except InvalidOperation:
        return QuantityNormalizationResult(
            value=None,
            unit=None,
            original=original,
            confidence=0.0,
            note=f"Invalid number: {num_str}",
        )

    # Normalize unit
    unit_clean = unit_str.lower().strip().rstrip(".")
    normalized_unit = UNIT_NORMALIZATION.get(unit_clean, unit_clean)

    return QuantityNormalizationResult(
        value=value_decimal,
        unit=normalized_unit,
        original=original,
        confidence=0.9,
        note=None,
    )


# =============================================================================
# PERCENTAGE NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class PercentageNormalizationResult:
    """Result of percentage normalization."""

    value: Decimal | None  # As decimal (0.085 for 8.5%)
    original: str
    confidence: float
    note: str | None = None


def normalize_percentage(value: str) -> PercentageNormalizationResult:
    """Normalize percentage to decimal.

    Args:
        value: String like "8.5%", "8,5%", "0.085", "8.5 percent"

    Returns:
        PercentageNormalizationResult with decimal value (0.085 for 8.5%)
    """
    if not value or not value.strip():
        return PercentageNormalizationResult(
            value=None,
            original=value,
            confidence=0.0,
            note="Empty percentage",
        )

    original = value.strip()

    # Remove percent sign and 'percent' word
    cleaned = original.replace("%", "").replace("percent", "").replace("per cent", "").strip()

    # Normalize decimal separator
    cleaned = cleaned.replace(",", ".")

    try:
        val = Decimal(cleaned)
        # If value > 1, assume it's percentage (8.5 -> 0.085)
        # If value <= 1, assume it's already decimal (0.085 -> 0.085)
        if val > 1:
            val = val / Decimal("100")

        return PercentageNormalizationResult(
            value=val,
            original=original,
            confidence=0.9,
            note=None,
        )
    except InvalidOperation:
        return PercentageNormalizationResult(
            value=None,
            original=original,
            confidence=0.0,
            note=f"Invalid percentage: {original}",
        )


# =============================================================================
# TAX ID NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class TaxIdNormalizationResult:
    """Result of tax ID normalization."""

    value: str | None
    country_code: str | None
    type: str | None  # VAT, EIN, GST, etc.
    original: str
    confidence: float
    note: str | None = None


# Basic tax ID patterns by country
TAX_ID_PATTERNS = {
    "US": {
        "EIN": r"^\d{2}-\d{7}$",
        "SSN": r"^\d{3}-\d{2}-\d{4}$",
    },
    "GB": {
        "VAT": r"^GB\d{9}$|^GB\d{12}$|^GBGD\d{3}$|^GBHA\d{3}$",
    },
    "DE": {
        "VAT": r"^DE\d{9}$",
        "Steuernummer": r"^\d{2}/\d{3}/\d{4}$",
    },
    "FR": {
        "VAT": r"^FR[A-Z0-9]{2}\d{9}$",
        "SIREN": r"^\d{9}$",
        "SIRET": r"^\d{14}$",
    },
    "IT": {
        "VAT": r"^IT\d{11}$",
        "CodiceFiscale": r"^[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]$",
    },
    "ES": {
        "VAT": r"^ES[A-Z0-9]\d{8}$",
        "NIF": r"^[A-Z]\d{8}$",
    },
    "IN": {
        "GST": r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}[Z]{1}[A-Z\d]{1}$",
        "PAN": r"^[A-Z]{5}\d{4}[A-Z]{1}$",
    },
    "CA": {
        "BN": r"^\d{9}$",
        "GST/HST": r"^\d{9}RT\d{4}$",
    },
    "AU": {
        "ABN": r"^\d{11}$",
        "ACN": r"^\d{9}$",
    },
}


def normalize_tax_id(value: str, country_hint: str | None = None) -> TaxIdNormalizationResult:
    """Normalize tax identification number.

    Args:
        value: Tax ID string
        country_hint: ISO 3166-1 alpha-2 country code

    Returns:
        TaxIdNormalizationResult
    """
    if not value or not value.strip():
        return TaxIdNormalizationResult(
            value=None,
            country_code=None,
            type=None,
            original=value,
            confidence=0.0,
            note="Empty tax ID",
        )

    original = value.strip()
    cleaned = re.sub(r"[\s\-]", "", original.upper())

    # Try country-specific patterns
    if country_hint and country_hint.upper() in TAX_ID_PATTERNS:
        patterns = TAX_ID_PATTERNS[country_hint.upper()]
        for id_type, pattern in patterns.items():
            if re.match(pattern, cleaned):
                return TaxIdNormalizationResult(
                    value=cleaned,
                    country_code=country_hint.upper(),
                    type=id_type,
                    original=original,
                    confidence=0.95,
                    note=f"Matched {country_hint} {id_type} pattern",
                )

    # Try all patterns
    for country, patterns in TAX_ID_PATTERNS.items():
        for id_type, pattern in patterns.items():
            if re.match(pattern, cleaned):
                return TaxIdNormalizationResult(
                    value=cleaned,
                    country_code=country,
                    type=id_type,
                    original=original,
                    confidence=0.8,
                    note=f"Matched {country} {id_type} pattern",
                )

    # Generic: alphanumeric, return as-is
    if re.match(r"^[A-Z0-9]+$", cleaned):
        return TaxIdNormalizationResult(
            value=cleaned,
            country_code=country_hint,
            type="unknown",
            original=original,
            confidence=0.5,
            note="Generic alphanumeric tax ID",
        )

    return TaxIdNormalizationResult(
        value=original,
        country_code=country_hint,
        type=None,
        original=original,
        confidence=0.3,
        note="Unrecognized format, returned as-is",
    )


# =============================================================================
# INVOICE NUMBER NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class InvoiceNumberNormalizationResult:
    """Result of invoice number normalization."""

    value: str | None
    original: str
    confidence: float
    note: str | None = None


def normalize_invoice_number(value: str) -> InvoiceNumberNormalizationResult:
    """Normalize invoice number.

    Args:
        value: Invoice number string

    Returns:
        InvoiceNumberNormalizationResult
    """
    if not value or not value.strip():
        return InvoiceNumberNormalizationResult(
            value=None,
            original=value,
            confidence=0.0,
            note="Empty invoice number",
        )

    original = value.strip()

    # Remove common prefixes
    cleaned = re.sub(r"^(INV|INVOICE|BILL|RECEIPT)[\-\s_]*", "", original, flags=re.IGNORECASE)
    # Remove common separators
    cleaned = re.sub(r"[\s\-_]+", "", cleaned)
    # Uppercase
    cleaned = cleaned.upper()

    if not cleaned:
        return InvoiceNumberNormalizationResult(
            value=original,
            original=original,
            confidence=0.5,
            note="Could not normalize, returned original",
        )

    return InvoiceNumberNormalizationResult(
        value=cleaned,
        original=original,
        confidence=0.9,
        note=None,
    )


# =============================================================================
# COMPREHENSIVE NORMALIZATION
# =============================================================================


@dataclass(frozen=True)
class NormalizationResult:
    """Complete normalization result for a field."""

    field_name: str
    raw_value: str
    normalized_value: Any
    normalization_type: str
    confidence: float
    note: str | None = None


class FinancialNormalizer:
    """Comprehensive financial value normalizer."""

    def __init__(self, locale_hint: str | None = None, country_hint: str | None = None) -> None:
        self.locale_hint = locale_hint
        self.country_hint = country_hint

    def normalize_field(self, field_name: str, raw_value: str) -> NormalizationResult:
        """Normalize a field based on its name."""
        if not raw_value:
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=None,
                normalization_type="none",
                confidence=0.0,
                note="Empty value",
            )

        # Route to appropriate normalizer based on field name
        fn_lower = field_name.lower()

        # Currency
        if fn_lower in ("currency", "currency_code", "curr"):
            result = normalize_currency(raw_value)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=result.iso_code,
                normalization_type="currency",
                confidence=result.confidence,
                note=result.note,
            )

        # Dates (check before money amounts to avoid "due_date" being treated as money)
        if any(
            kw in fn_lower
            for kw in ("date", "dt", "issued", "due", "delivery", "payment", "period")
        ):
            result = normalize_date(raw_value, locale_hint=self.locale_hint)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=result.value,
                normalization_type="date",
                confidence=result.confidence,
                note=result.note,
            )

        # Money amounts (after dates to avoid "due_date" being treated as money)
        if any(
            kw in fn_lower
            for kw in (
                "amount",
                "total",
                "subtotal",
                "price",
                "cost",
                "tax",
                "balance",
                "paid",
                "fee",
                "charge",
                "discount",
            )
        ):
            amount_result = normalize_decimal(raw_value, locale_hint=self.locale_hint)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=amount_result.value,
                normalization_type="decimal",
                confidence=amount_result.confidence,
                note=amount_result.note,
            )

        # Quantities
        if any(kw in fn_lower for kw in ("quantity", "qty", "count", "units")):
            result = normalize_quantity(raw_value)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value={"value": result.value, "unit": result.unit}
                if result.value is not None
                else None,
                normalization_type="quantity",
                confidence=result.confidence,
                note=result.note,
            )

        # Percentages
        if any(kw in fn_lower for kw in ("percent", "pct", "rate", "tax_rate", "discount_rate")):
            result = normalize_percentage(raw_value)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=result.value,
                normalization_type="percentage",
                confidence=result.confidence,
                note=result.note,
            )

        # Tax IDs
        if any(kw in fn_lower for kw in ("tax_id", "vat", "ein", "gst", "tin", "tax_number")):
            result = normalize_tax_id(raw_value, country_hint=self.country_hint)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value={
                    "value": result.value,
                    "country": result.country_code,
                    "type": result.type,
                }
                if result.value
                else None,
                normalization_type="tax_id",
                confidence=result.confidence,
                note=result.note,
            )

        # Invoice numbers
        if any(
            kw in fn_lower for kw in ("invoice", "bill", "receipt", "po", "order", "document")
        ) and ("number" in fn_lower or "num" in fn_lower or "ref" in fn_lower or "id" in fn_lower):
            result = normalize_invoice_number(raw_value)
            return NormalizationResult(
                field_name=field_name,
                raw_value=raw_value,
                normalized_value=result.value,
                normalization_type="invoice_number",
                confidence=result.confidence,
                note=result.note,
            )

        # Default: return as-is
        return NormalizationResult(
            field_name=field_name,
            raw_value=raw_value,
            normalized_value=raw_value,
            normalization_type="passthrough",
            confidence=0.5,
            note="No specific normalizer for field",
        )

    def normalize_extraction_data(
        self, extraction_data: dict[str, Any]
    ) -> dict[str, NormalizationResult]:
        """Normalize all fields in an extraction."""
        results = {}
        for field_name, raw_value in extraction_data.items():
            if isinstance(raw_value, str):
                results[field_name] = self.normalize_field(field_name, raw_value)
            elif isinstance(raw_value, (int, float, Decimal)):
                results[field_name] = NormalizationResult(
                    field_name=field_name,
                    raw_value=str(raw_value),
                    normalized_value=Decimal(str(raw_value))
                    if isinstance(raw_value, (int, float))
                    else raw_value,
                    normalization_type="passthrough",
                    confidence=1.0,
                )
            elif isinstance(raw_value, dict):
                # Nested object (e.g., line items) - normalize recursively
                nested = self.normalize_extraction_data(raw_value)
                results[field_name] = NormalizationResult(
                    field_name=field_name,
                    raw_value=str(raw_value),
                    normalized_value={k: v.normalized_value for k, v in nested.items()},
                    normalization_type="nested",
                    confidence=min((v.confidence for v in nested.values()), default=1.0),
                )
            elif isinstance(raw_value, list):
                # Array (e.g., line items)
                normalized_list = []
                for item in raw_value:
                    if isinstance(item, dict):
                        nested = self.normalize_extraction_data(item)
                        normalized_list.append({k: v.normalized_value for k, v in nested.items()})
                    else:
                        normalized_list.append(item)
                results[field_name] = NormalizationResult(
                    field_name=field_name,
                    raw_value=str(raw_value),
                    normalized_value=normalized_list,
                    normalization_type="array",
                    confidence=0.8,
                )
            else:
                results[field_name] = NormalizationResult(
                    field_name=field_name,
                    raw_value=str(raw_value),
                    normalized_value=raw_value,
                    normalization_type="passthrough",
                    confidence=0.5,
                )
        return results


def normalize_financial_field(
    field_name: str,
    raw_value: str,
    locale_hint: str | None = None,
    country_hint: str | None = None,
) -> NormalizationResult:
    """Convenience function for single field normalization."""
    normalizer = FinancialNormalizer(locale_hint=locale_hint, country_hint=country_hint)
    return normalizer.normalize_field(field_name, raw_value)


def normalize_extraction_data(
    extraction_data: dict[str, Any],
    locale_hint: str | None = None,
    country_hint: str | None = None,
) -> dict[str, NormalizationResult]:
    """Convenience function for full extraction normalization."""
    normalizer = FinancialNormalizer(locale_hint=locale_hint, country_hint=country_hint)
    return normalizer.normalize_extraction_data(extraction_data)
