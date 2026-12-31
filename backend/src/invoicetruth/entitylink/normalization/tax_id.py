"""Tax identifier normalization.

P08-007 — Identity Data Normalization Engine

Deterministic normalization for tax identifiers per jurisdiction:
- US: EIN, SSN (SSN not stored)
- EU: VAT numbers (DE, FR, IT, ES, NL, BE, AT, etc.)
- India: GSTIN, PAN
- Canada: BN, GST/HST
- Australia: ABN, TFN
- And more...
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TaxIdNormalizationResult:
    """Result of tax ID normalization."""

    original: str
    normalized: str  # Uppercase, no separators
    identifier_type: str
    jurisdiction: str | None
    format_valid: bool
    confidence: float
    warning: str | None = None
    components: dict[str, Any] = None


# Jurisdiction-specific validators
# Format: (regex_pattern, description, example)
TAX_ID_PATTERNS = {
    # US
    "us_ein": (
        r"^\d{2}-\d{7}$",
        "US EIN (Employer Identification Number)",
        "12-3456789",
    ),
    "us_ein_compact": (
        r"^\d{9}$",
        "US EIN (compact)",
        "123456789",
    ),
    # EU VAT
    "de_vat": (
        r"^DE\d{9}$",
        "German VAT (USt-IdNr)",
        "DE123456789",
    ),
    "fr_vat": (
        r"^FR[A-Z0-9]{2}\d{9}$",
        "French VAT (TVA)",
        "FRXX123456789",
    ),
    "it_vat": (
        r"^IT\d{11}$",
        "Italian VAT (Partita IVA)",
        "IT12345678901",
    ),
    "es_vat": (
        r"^ES[A-Z0-9]\d{8}$",
        "Spanish VAT (NIF-IVA)",
        "ESX1234567X",
    ),
    "nl_vat": (
        r"^NL\d{9}B\d{2}$",
        "Dutch VAT (BTW)",
        "NL123456789B01",
    ),
    "be_vat": (
        r"^BE0\d{9}$",
        "Belgian VAT (BTW/TVA)",
        "BE0123456789",
    ),
    "at_vat": (
        r"^ATU\d{8}$",
        "Austrian VAT (UID)",
        "ATU12345678",
    ),
    "pt_vat": (
        r"^PT\d{9}$",
        "Portuguese VAT (NIF)",
        "PT123456789",
    ),
    "ie_vat": (
        r"^IE\d{7}[A-Z]{1,2}$",
        "Irish VAT",
        "IE1234567X",
    ),
    "gr_vat": (
        r"^EL\d{9}$",
        "Greek VAT (AFM)",
        "EL123456789",
    ),
    "fi_vat": (
        r"^FI\d{8}$",
        "Finnish VAT",
        "FI12345678",
    ),
    "se_vat": (
        r"^SE\d{12}$",
        "Swedish VAT (Moms)",
        "SE123456789012",
    ),
    "dk_vat": (
        r"^DK\d{8}$",
        "Danish VAT (CVR)",
        "DK12345678",
    ),
    "pl_vat": (
        r"^PL\d{10}$",
        "Polish VAT (NIP)",
        "PL1234567890",
    ),
    "cz_vat": (
        r"^CZ\d{8,10}$",
        "Czech VAT (DIČ)",
        "CZ12345678",
    ),
    "hu_vat": (
        r"^HU\d{8}$",
        "Hungarian VAT",
        "HU12345678",
    ),
    "ro_vat": (
        r"^RO\d{2,10}$",
        "Romanian VAT (CIF)",
        "RO12345678",
    ),
    "bg_vat": (
        r"^BG\d{9,10}$",
        "Bulgarian VAT",
        "BG123456789",
    ),
    "hr_vat": (
        r"^HR\d{11}$",
        "Croatian VAT (OIB)",
        "HR12345678901",
    ),
    "si_vat": (
        r"^SI\d{8}$",
        "Slovenian VAT",
        "SI12345678",
    ),
    "sk_vat": (
        r"^SK\d{10}$",
        "Slovak VAT",
        "SK1234567890",
    ),
    "lt_vat": (
        r"^LT(\d{9}|\d{12})$",
        "Lithuanian VAT",
        "LT123456789",
    ),
    "lv_vat": (
        r"^LV\d{11}$",
        "Latvian VAT",
        "LV12345678901",
    ),
    "ee_vat": (
        r"^EE\d{9}$",
        "Estonian VAT",
        "EE123456789",
    ),
    "cy_vat": (
        r"^CY\d{8}[A-Z]$",
        "Cypriot VAT",
        "CY12345678X",
    ),
    "mt_vat": (
        r"^MT\d{8}$",
        "Maltese VAT",
        "MT12345678",
    ),
    "lu_vat": (
        r"^LU\d{8}$",
        "Luxembourg VAT",
        "LU12345678",
    ),
    "gb_vat": (
        r"^GB\d{9}$|^GB\d{12}$|^GBGD\d{3}$|^GBHA\d{3}$",
        "UK VAT (GB)",
        "GB123456789",
    ),
    "xi_vat": (
        r"^XI\d{9}$|^XI\d{12}$",
        "Northern Ireland VAT (XI)",
        "XI123456789",
    ),
    # India
    "in_gstin": (
        r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}Z[A-Z\d]{1}$",
        "Indian GSTIN",
        "29ABCDE1234F1Z5",
    ),
    "in_pan": (
        r"^[A-Z]{5}\d{4}[A-Z]$",
        "Indian PAN",
        "ABCDE1234F",
    ),
    # Canada
    "ca_bn": (
        r"^\d{9}$",
        "Canadian Business Number",
        "123456789",
    ),
    "ca_gst": (
        r"^\d{9}RT\d{4}$",
        "Canadian GST/HST",
        "123456789RT0001",
    ),
    "ca_qst": (
        r"^\d{10}$",
        "Quebec QST",
        "1234567890",
    ),
    # Australia
    "au_abn": (
        r"^\d{2}\s?\d{3}\s?\d{3}\s?\d{3}$",
        "Australian Business Number",
        "12 345 678 901",
    ),
    "au_tfn": (
        r"^\d{3}\s?\d{3}\s?\d{3}$",
        "Australian Tax File Number",
        "123 456 789",
    ),
    # New Zealand
    "nz_gst": (
        r"^\d{8,9}$",
        "NZ GST Number",
        "12345678",
    ),
    # Singapore
    "sg_gst": (
        r"^\d{10}$",
        "Singapore GST Reg No",
        "201234567A",
    ),
    # Hong Kong
    "hk_br": (
        r"^\d{8}$",
        "HK Business Registration",
        "12345678",
    ),
    # Japan
    "jp_cn": (
        r"^\d{13}$",
        "Japan Corporate Number",
        "1234567890123",
    ),
    # Switzerland
    "ch_vat": (
        r"^CHE-\d{3}\.\d{3}\.\d{3}\s?(MWST|TVA|IVA)?$",
        "Swiss VAT (MWST/TVA/IVA)",
        "CHE-123.456.789 MWST",
    ),
    # Norway
    "no_vat": (
        r"^\d{9}$",
        "Norwegian VAT (MVA)",
        "123456789",
    ),
    # Mexico
    "mx_rfc": (
        r"^[A-Z&]{3,4}\d{6}[A-Z\d]{3}$",
        "Mexican RFC",
        "ABC123456XYZ",
    ),
    # Brazil
    "br_cnpj": (
        r"^\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}$",
        "Brazilian CNPJ",
        "12.345.678/0001-90",
    ),
    "br_cpf": (
        r"^\d{3}\.?\d{3}\.?\d{3}-?\d{2}$",
        "Brazilian CPF",
        "123.456.789-00",
    ),
    # China
    "cn_uscc": (
        r"^\d{18}$",
        "China Unified Social Credit Code",
        "91110000123456789X",
    ),
    # South Africa
    "za_vat": (
        r"^\d{10}$",
        "South African VAT",
        "1234567890",
    ),
    # UAE
    "ae_trn": (
        r"^\d{15}$",
        "UAE Tax Registration Number",
        "123456789012345",
    ),
    # Saudi Arabia
    "sa_vat": (
        r"^\d{15}$",
        "Saudi VAT Number",
        "123456789012345",
    ),
}


def _get_jurisdiction_from_type(identifier_type: str) -> str | None:
    """Map identifier type to jurisdiction."""
    if identifier_type.startswith("us_"):
        return "US"
    elif identifier_type.endswith("_vat") or identifier_type in ("gb_vat", "xi_vat"):
        # Extract country code from VAT type
        prefix = identifier_type[:2].upper()
        return prefix
    elif identifier_type.startswith("in_"):
        return "IN"
    elif identifier_type.startswith("ca_"):
        return "CA"
    elif identifier_type.startswith("au_"):
        return "AU"
    elif identifier_type.startswith("nz_"):
        return "NZ"
    elif identifier_type.startswith("sg_"):
        return "SG"
    elif identifier_type.startswith("hk_"):
        return "HK"
    elif identifier_type.startswith("jp_"):
        return "JP"
    elif identifier_type.startswith("ch_"):
        return "CH"
    elif identifier_type.startswith("no_"):
        return "NO"
    elif identifier_type.startswith("mx_"):
        return "MX"
    elif identifier_type.startswith("br_"):
        return "BR"
    elif identifier_type.startswith("cn_"):
        return "CN"
    elif identifier_type.startswith("za_"):
        return "ZA"
    elif identifier_type.startswith("ae_"):
        return "AE"
    elif identifier_type.startswith("sa_"):
        return "SA"
    return None


def normalize_tax_id(
    value: str,
    identifier_type: str = "tax_id",
    jurisdiction: str | None = None,
) -> TaxIdNormalizationResult:
    """Normalize a tax identifier.

    Args:
        value: Raw tax ID value
        identifier_type: Type of tax ID (e.g., 'us_ein', 'de_vat', 'in_gstin')
        jurisdiction: ISO 3166-1 alpha-2 country code (optional, inferred from type)

    Returns:
        TaxIdNormalizationResult
    """
    if not value or not value.strip():
        return TaxIdNormalizationResult(
            original=value or "",
            normalized="",
            identifier_type=identifier_type,
            jurisdiction=jurisdiction,
            format_valid=False,
            confidence=0.0,
            warning="Empty tax ID",
            components={},
        )

    value.strip()

    # Determine identifier type if not provided
    if identifier_type == "tax_id" and not identifier_type.startswith(
        ("us_", "ca_", "au_", "in_", "de_", "fr_", "it_", "es_", "nl_", "be_", "at_", "gb_", "xi_")
    ):
        # Try to auto-detect based on format
        detected_type = _detect_tax_id_type(value)
        if detected_type:
            identifier_type = detected_type

    # Infer jurisdiction from type if not provided
    if not jurisdiction:
        jurisdiction = _get_jurisdiction_from_type(identifier_type)

    # Normalize: uppercase, remove separators
    normalized = (
        value.strip().upper().replace(" ", "").replace("-", "").replace(".", "").replace("/", "")
    )

    # Check against known patterns
    format_valid = False
    warning = None
    components = {}
    confidence = 0.0

    if identifier_type in TAX_ID_PATTERNS:
        pattern, description, example = TAX_ID_PATTERNS[identifier_type]
        if re.match(pattern, normalized):
            format_valid = True
            confidence = 0.95
        else:
            # Try with common separators
            with_separators = value.strip().upper()
            if re.match(pattern, with_separators):
                format_valid = True
                normalized = with_separators
                confidence = 0.9
            else:
                confidence = 0.3
                warning = (
                    f"Format does not match expected pattern for "
                    f"{identifier_type} (example: {example})"
                )
    else:
        # Unknown type - basic validation
        if len(normalized) >= 5:
            format_valid = True
            confidence = 0.5
        else:
            format_valid = False
            confidence = 0.1
            warning = f"Unknown tax ID type: {identifier_type}"

    # Build components
    if identifier_type in TAX_ID_PATTERNS:
        pattern, description, example = TAX_ID_PATTERNS[identifier_type]
        components = {
            "type": identifier_type,
            "description": description,
            "example": example,
            "pattern": pattern,
        }

    return TaxIdNormalizationResult(
        original=value.strip(),
        normalized=normalized,
        identifier_type=identifier_type,
        jurisdiction=jurisdiction,
        format_valid=format_valid,
        confidence=confidence,
        warning=warning,
        components=components,
    )


def _detect_tax_id_type(value: str) -> str | None:
    """Auto-detect tax ID type from format."""
    value = value.strip().upper().replace(" ", "").replace("-", "").replace(".", "")

    # US EIN
    if re.match(r"^\d{9}$", value) or re.match(r"^\d{2}-\d{7}$", value):
        return "us_ein"

    # Indian GSTIN
    if re.match(r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}Z[A-Z\d]{1}$", value):
        return "in_gstin"

    # Indian PAN
    if re.match(r"^[A-Z]{5}\d{4}[A-Z]$", value):
        return "in_pan"

    # Canadian BN
    if re.match(r"^\d{9}$", value):
        return "ca_bn"

    # Australian ABN
    if re.match(r"^\d{11}$", value):
        return "au_abn"

    # EU VAT - try to detect from prefix
    for prefix in [
        "DE",
        "FR",
        "IT",
        "ES",
        "NL",
        "BE",
        "AT",
        "PT",
        "IE",
        "GR",
        "FI",
        "SE",
        "DK",
        "PL",
        "CZ",
        "HU",
        "RO",
        "BG",
        "HR",
        "SI",
        "SK",
        "LT",
        "LV",
        "EE",
        "CY",
        "MT",
        "LU",
        "GB",
        "XI",
    ]:
        if value.startswith(prefix):
            return f"{prefix.lower()}_vat"

    return None
