"""Generic identifier normalization.

P08-007 — Identity Data Normalization Engine

Normalization for external system identifiers, custom IDs, etc.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class IdentifierNormalizationResult:
    """Result of generic identifier normalization."""

    original: str
    normalized: str  # Uppercase, no separators
    identifier_type: str
    jurisdiction: str | None
    format_valid: bool
    confidence: float
    warning: str | None = None
    components: dict[str, Any] = None


def normalize_identifier(
    value: str,
    identifier_type: str = "custom",
    jurisdiction: str | None = None,
) -> IdentifierNormalizationResult:
    """Normalize a generic identifier.

    Args:
        value: Raw identifier value
        identifier_type: Type of identifier (e.g., 'duns', 'lei', 'gln', 'custom')
        jurisdiction: ISO 3166-1 alpha-2 country code (optional)

    Returns:
        IdentifierNormalizationResult
    """
    if not value or not value.strip():
        return IdentifierNormalizationResult(
            original=value or "",
            normalized="",
            identifier_type=identifier_type,
            jurisdiction=jurisdiction,
            format_valid=False,
            confidence=0.0,
            warning="Empty identifier",
            components={},
        )

    value.strip()

    # Type-specific normalization
    normalized = ""
    format_valid = False
    confidence = 0.0
    warning = None
    components = {}

    if identifier_type == "duns":
        # DUNS: 9 digits
        normalized = value.strip().replace("-", "").replace(" ", "")
        if re.match(r"^\d{9}$", normalized):
            format_valid = True
            confidence = 0.95
        else:
            confidence = 0.3
            warning = "DUNS must be 9 digits"

    elif identifier_type == "lei":
        # LEI: 20 alphanumeric characters
        normalized = value.strip().upper().replace("-", "").replace(" ", "")
        if re.match(r"^[A-Z0-9]{20}$", normalized):
            # Basic checksum validation could be added here
            format_valid = True
            confidence = 0.95
        else:
            confidence = 0.3
            warning = "LEI must be 20 alphanumeric characters"

    elif identifier_type == "gln":
        # GLN: 13 digits (GS1 Global Location Number)
        normalized = value.strip().replace("-", "").replace(" ", "")
        if re.match(r"^\d{13}$", normalized):
            format_valid = True
            confidence = 0.95
        else:
            confidence = 0.3
            warning = "GLN must be 13 digits"

    elif identifier_type == "gs1_company_prefix":
        # GS1 Company Prefix: 6-12 digits
        normalized = value.strip().replace("-", "").replace(" ", "")
        if re.match(r"^\d{6,12}$", normalized):
            format_valid = True
            confidence = 0.9
        else:
            confidence = 0.3
            warning = "GS1 Company Prefix must be 6-12 digits"

    elif identifier_type == "swift_bic":
        # SWIFT/BIC: 8 or 11 characters
        normalized = value.strip().upper().replace("-", "").replace(" ", "")
        if re.match(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", normalized):
            format_valid = True
            confidence = 0.95
        else:
            confidence = 0.3
            warning = "SWIFT/BIC must be 8 or 11 alphanumeric characters"

    elif identifier_type == "iban":
        # IBAN: varies by country, up to 34 alphanumeric
        normalized = value.strip().upper().replace("-", "").replace(" ", "")
        # Basic IBAN validation could be added
        if re.match(r"^[A-Z]{2}\d{2}[A-Z0-9]{1,30}$", normalized) and len(normalized) <= 34:
            format_valid = True
            confidence = 0.9
        else:
            confidence = 0.3
            warning = "Invalid IBAN format"

    elif identifier_type == "custom":
        # Custom identifier: basic normalization
        normalized = value.strip().upper().replace(" ", "").replace("-", "").replace("_", "")
        if len(normalized) >= 3:
            format_valid = True
            confidence = 0.7
        else:
            confidence = 0.2
            warning = "Custom identifier too short"

    else:
        # Unknown type - basic normalization
        normalized = value.strip().upper().replace(" ", "").replace("-", "").replace("_", "")
        if len(normalized) >= 1:
            format_valid = True
            confidence = 0.5
        else:
            confidence = 0.1
            warning = f"Unknown identifier type: {identifier_type}"

    # Build components
    components = {
        "type": identifier_type,
        "length": len(normalized),
    }

    return IdentifierNormalizationResult(
        original=value.strip(),
        normalized=normalized,
        identifier_type=identifier_type,
        jurisdiction=jurisdiction,
        format_valid=format_valid,
        confidence=confidence,
        warning=warning,
        components=components,
    )
