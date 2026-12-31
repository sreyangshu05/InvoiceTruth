"""Phone number normalization.

P08-007 — Identity Data Normalization Engine

Deterministic normalization for phone numbers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PhoneNormalizationResult:
    """Result of phone number normalization."""

    original: str
    normalized: str  # E.164 format: +CCXXXXXXXXXX
    national_format: str  # Human-readable national format
    country_code: str
    national_number: str
    extension: str | None
    is_valid: bool
    confidence: float
    warning: str | None = None


# Country calling codes (partial - major ones)
COUNTRY_CALLING_CODES = {
    "us": "1",
    "ca": "1",
    "gb": "44",
    "uk": "44",
    "de": "49",
    "fr": "33",
    "it": "39",
    "es": "34",
    "nl": "31",
    "be": "32",
    "at": "43",
    "ch": "41",
    "au": "61",
    "nz": "64",
    "jp": "81",
    "cn": "86",
    "in": "91",
    "sg": "65",
    "hk": "852",
    "mx": "52",
    "br": "55",
    "ar": "54",
    "cl": "56",
    "co": "57",
    "pe": "51",
    "ve": "58",
    "za": "27",
    "ae": "971",
    "sa": "966",
    "il": "972",
    "tr": "90",
    "ru": "7",
    "pl": "48",
    "cz": "420",
    "hu": "36",
    "ro": "40",
    "bg": "359",
    "hr": "385",
    "si": "386",
    "sk": "421",
    "lt": "370",
    "lv": "371",
    "ee": "372",
    "fi": "358",
    "se": "46",
    "no": "47",
    "dk": "45",
    "ie": "353",
    "pt": "351",
    "gr": "30",
    "cy": "357",
    "mt": "356",
    "lu": "352",
    "mc": "377",
    "sm": "378",
    "va": "379",
    "li": "423",
    "ad": "376",
}

# Reverse mapping: code -> country
CODE_TO_COUNTRY = {v: k for k, v in COUNTRY_CALLING_CODES.items()}


def normalize_phone(phone: str, default_country: str = "us") -> PhoneNormalizationResult:
    """Normalize a phone number to E.164 format.

    Args:
        phone: Phone number string
        default_country: Default country code if not detectible

    Returns:
        PhoneNormalizationResult
    """
    if not phone or not phone.strip():
        return PhoneNormalizationResult(
            original=phone or "",
            normalized="",
            national_format="",
            country_code="",
            national_number="",
            extension=None,
            is_valid=False,
            confidence=0.0,
            warning="Empty phone number",
        )

    original = phone.strip()

    # Extract extension
    extension = None
    ext_pattern = r"(?i)(?:ext|x|extension)\s*(\d+)\s*$"
    ext_match = re.search(ext_pattern, original)
    if ext_match:
        extension = ext_match.group(1)
        original = original[: ext_match.start()].strip()

    # Remove all non-digit characters except + and leading whitespace
    cleaned = re.sub(r"[^\d+]", "", original)

    # Handle leading + or 00
    if cleaned.startswith("+"):
        # Already has country code
        country_code = ""
        national_number = cleaned[1:]
        # Try to detect country code
        for code_len in range(1, 4):  # Country codes are 1-3 digits
            potential_code = national_number[:code_len]
            if potential_code in CODE_TO_COUNTRY:
                country_code = potential_code
                national_number = national_number[code_len:]
                break
        else:
            # Could not detect, use default
            country_code = COUNTRY_CALLING_CODES.get(default_country.lower(), "1")
    elif cleaned.startswith("00"):
        # International format with 00 prefix
        cleaned = cleaned[2:]
        for code_len in range(1, 4):
            potential_code = cleaned[:code_len]
            if potential_code in CODE_TO_COUNTRY:
                country_code = potential_code
                national_number = cleaned[code_len:]
                break
        else:
            country_code = COUNTRY_CALLING_CODES.get(default_country.lower(), "1")
            national_number = cleaned
    else:
        # No country code detected, assume default
        country_code = COUNTRY_CALLING_CODES.get(default_country.lower(), "1")
        national_number = cleaned

    # Remove leading zeros from national number (common in some countries)
    national_number = national_number.lstrip("0")

    # Validate
    is_valid = False
    confidence = 0.0
    warning = None

    if not national_number:
        return PhoneNormalizationResult(
            original=phone.strip(),
            normalized="",
            national_format="",
            country_code=country_code,
            national_number="",
            extension=extension,
            is_valid=False,
            confidence=0.0,
            warning="No national number found",
        )

    # Basic validation: national number should be reasonable length
    # Most countries: 7-12 digits
    if len(national_number) < 4 or len(national_number) > 15:
        warning = f"Unusual national number length: {len(national_number)} digits"
        confidence = 0.3
    else:
        is_valid = True
        confidence = 0.9

    # Build E.164 format
    e164 = f"+{country_code}{national_number}"
    if extension:
        e164 += f" ext. {extension}"

    # Build national format (human-readable)
    national_format = _format_national(national_number, default_country)

    return PhoneNormalizationResult(
        original=phone.strip(),
        normalized=e164,
        national_format=national_format,
        country_code=country_code,
        national_number=national_number,
        extension=extension,
        is_valid=is_valid,
        confidence=confidence,
        warning=warning,
    )


def _format_national(number: str, country: str) -> str:
    """Format national number in human-readable format."""
    country = country.lower()

    if country in ("us", "ca") and len(number) == 10:
        # US/Canada: (XXX) XXX-XXXX
        return f"({number[:3]}) {number[3:6]}-{number[6:]}"
    elif country == "gb" and len(number) >= 10:
        # UK: +44 XXXX XXXXXX or similar
        if len(number) == 11:
            return f"{number[:5]} {number[5:]}"
        elif len(number) == 10:
            return f"{number[:4]} {number[4:]}"
    elif country in ("de", "fr", "it", "es", "nl", "be", "at", "ch", "at") and len(number) >= 9:
        # Many European countries
        return " ".join([number[i : i + 2] for i in range(0, len(number), 2)])

    # Default: group in 3s
    return " ".join(number[i : i + 3] for i in range(0, len(number), 3))
