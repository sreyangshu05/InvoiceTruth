"""Address normalization.

P08-007 — Identity Data Normalization Engine

Deterministic normalization for addresses:
- Formatting standardization
- Country/region codes
- Postal code formatting
- Component extraction
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Country code to name mapping (ISO 3166-1 alpha-2)
COUNTRY_NAMES = {
    "us": "United States",
    "ca": "Canada",
    "gb": "United Kingdom",
    "uk": "United Kingdom",
    "de": "Germany",
    "fr": "France",
    "it": "Italy",
    "es": "Spain",
    "nl": "Netherlands",
    "be": "Belgium",
    "at": "Austria",
    "ch": "Switzerland",
    "au": "Australia",
    "nz": "New Zealand",
    "jp": "Japan",
    "cn": "China",
    "in": "India",
    "sg": "Singapore",
    "hk": "Hong Kong",
    "mx": "Mexico",
    "br": "Brazil",
    "ar": "Argentina",
    "cl": "Chile",
    "co": "Colombia",
    "pe": "Peru",
    "ve": "Venezuela",
    "za": "South Africa",
    "ae": "United Arab Emirates",
    "sa": "Saudi Arabia",
    "il": "Israel",
    "tr": "Turkey",
    "ru": "Russia",
    "pl": "Poland",
    "cz": "Czech Republic",
    "hu": "Hungary",
    "ro": "Romania",
    "bg": "Bulgaria",
    "hr": "Croatia",
    "si": "Slovenia",
    "sk": "Slovakia",
    "lt": "Lithuania",
    "lv": "Latvia",
    "ee": "Estonia",
    "fi": "Finland",
    "se": "Sweden",
    "no": "Norway",
    "dk": "Denmark",
    "ie": "Ireland",
    "pt": "Portugal",
    "gr": "Greece",
    "cy": "Cyprus",
    "mt": "Malta",
    "lu": "Luxembourg",
    "mc": "Monaco",
    "sm": "San Marino",
    "va": "Vatican City",
    "li": "Liechtenstein",
    "ad": "Andorra",
}

# US state abbreviations
US_STATES = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
    "district of columbia": "DC",
}

# Canadian provinces
CA_PROVINCES = {
    "alberta": "AB",
    "british columbia": "BC",
    "manitoba": "MB",
    "new brunswick": "NB",
    "newfoundland and labrador": "NL",
    "nova scotia": "NS",
    "ontario": "ON",
    "prince edward island": "PE",
    "quebec": "QC",
    "saskatchewan": "SK",
    "northwest territories": "NT",
    "nunavut": "NU",
    "yukon": "YT",
}

# Australian states
AU_STATES = {
    "new south wales": "NSW",
    "victoria": "VIC",
    "queensland": "QLD",
    "western australia": "WA",
    "south australia": "SA",
    "tasmania": "TAS",
    "northern territory": "NT",
    "australian capital territory": "ACT",
}


@dataclass(frozen=True)
class AddressNormalizationResult:
    """Result of address normalization."""

    original_line1: str
    original_line2: str | None
    original_city: str
    original_state: str | None
    original_postal_code: str | None
    original_country: str

    normalized_line1: str
    normalized_line2: str | None
    normalized_city: str
    normalized_state: str | None
    normalized_postal_code: str | None
    normalized_country: str  # ISO 3166-1 alpha-2

    normalized_full: str
    confidence: float
    warning: str | None = None
    components: dict[str, str] = None


def _normalize_state(state: str | None, country: str) -> str | None:
    """Normalize state/province to standard abbreviation."""
    if not state:
        return None

    state_lower = state.strip().lower()
    country_lower = country.lower().strip()

    if country_lower in ("us", "usa", "united states"):
        return US_STATES.get(state_lower, state.upper()[:2] if len(state) >= 2 else state.upper())
    elif country_lower in ("ca", "canada"):
        return CA_PROVINCES.get(
            state_lower, state.upper()[:2] if len(state) >= 2 else state.upper()
        )
    elif country_lower in ("au", "australia"):
        return AU_STATES.get(state_lower, state.upper()[:2] if len(state) >= 2 else state.upper())
    else:
        # Return uppercase abbreviation for other countries
        return state.upper()[:3]


def _normalize_postal_code(postal_code: str | None, country: str) -> str | None:
    """Normalize postal code format per country."""
    if not postal_code:
        return None

    code = postal_code.strip().replace(" ", "").replace("-", "")
    country_lower = country.lower().strip()

    if country_lower in ("us", "usa", "united states"):
        # US ZIP: 5 digits or ZIP+4
        if re.match(r"^\d{5}$", code):
            return code
        elif re.match(r"^\d{9}$", code):
            return f"{code[:5]}-{code[5:]}"
        elif re.match(r"^\d{5}-\d{4}$", code):
            return code
    elif country_lower in ("ca", "canada"):
        # Canadian postal code: A1A 1A1 format
        code = code.upper().replace(" ", "")
        if re.match(r"^[A-Z]\d[A-Z]\d[A-Z]\d$", code):
            return f"{code[:3]} {code[3:]}"
    elif country_lower in ("gb", "uk", "united kingdom"):
        # UK postcode format
        code = code.upper().replace(" ", "")
        # Basic UK postcode pattern
        if re.match(r"^[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}$", code):
            # Add space before last 3 chars
            return f"{code[:-3]} {code[-3:]}"
    elif country_lower in ("au", "australia"):
        # Australian postcode: 4 digits
        if re.match(r"^\d{4}$", code):
            return code

    return postal_code.strip()  # Return as-is for other countries


def _normalize_country(country: str) -> str:
    """Normalize country to ISO 3166-1 alpha-2 code."""
    if not country:
        return ""

    country_lower = country.strip().lower()

    # Check if already a valid alpha-2 code
    if len(country_lower) == 2 and country_lower in COUNTRY_NAMES:
        return country_lower.upper()

    # Look up by name
    for code, name in COUNTRY_NAMES.items():
        if name.lower() == country_lower:
            return code.upper()

    # Try partial match
    for code, name in COUNTRY_NAMES.items():
        if country_lower in name.lower() or name.lower() in country_lower:
            return code.upper()

    # Return as-is if no match (will be validated downstream)
    return country.strip().upper()[:2]


def normalize_address(
    line1: str,
    line2: str | None,
    city: str,
    state: str | None,
    postal_code: str | None,
    country: str,
) -> AddressNormalizationResult:
    """Normalize an address for matching and storage.

    Args:
        line1: Street address line 1
        line2: Street address line 2 (optional)
        city: City name
        state: State/province (optional)
        postal_code: Postal/ZIP code (optional)
        country: Country name or code

    Returns:
        AddressNormalizationResult with normalized components
    """
    warnings: list[str] = []

    # Original values
    orig_line1 = line1.strip() if line1 else ""
    orig_line2 = line2.strip() if line2 else None
    orig_city = city.strip() if city else ""
    orig_state = state.strip() if state else None
    orig_postal = postal_code.strip() if postal_code else None
    orig_country = country.strip() if country else ""

    # Normalize components
    norm_line1 = re.sub(r"\s+", " ", orig_line1).strip()
    norm_line2 = re.sub(r"\s+", " ", line2.strip()) if line2 else None
    norm_city = " ".join(w.capitalize() for w in orig_city.split()) if orig_city else ""
    norm_state = _normalize_state(state, country) if state else None
    norm_postal = _normalize_postal_code(postal_code, country) if postal_code else None
    norm_country = _normalize_country(country)

    # Validate required fields
    if not norm_line1:
        return AddressNormalizationResult(
            original_line1=orig_line1,
            original_line2=orig_line2,
            original_city=orig_city,
            original_state=orig_state,
            original_postal_code=orig_postal,
            original_country=orig_country,
            normalized_line1="",
            normalized_line2=None,
            normalized_city="",
            normalized_state=None,
            normalized_postal_code=None,
            normalized_country="",
            normalized_full="",
            confidence=0.0,
            warning="Missing required address line 1",
            components={},
        )

    if not norm_city:
        # Not necessarily an error - some addresses don't have city
        pass

    if not norm_country:
        return AddressNormalizationResult(
            original_line1=orig_line1,
            original_line2=orig_line2,
            original_city=orig_city,
            original_state=orig_state,
            original_postal_code=orig_postal,
            original_country=orig_country,
            normalized_line1=norm_line1,
            normalized_line2=norm_line2,
            normalized_city=norm_city,
            normalized_state=norm_state,
            normalized_postal_code=norm_postal,
            normalized_country="",
            normalized_full="",
            confidence=0.3,
            warning="Could not determine country code",
            components={},
        )

    # Build normalized full address
    parts = [norm_line1]
    if norm_line2:
        parts.append(norm_line2)
    if norm_city:
        parts.append(norm_city)
    if norm_state:
        parts.append(norm_state)
    if norm_postal:
        parts.append(norm_postal)
    parts.append(norm_country.upper())

    norm_full = ", ".join(parts)

    # Calculate confidence
    confidence = 1.0
    if not norm_state:
        confidence -= 0.15
    if not norm_postal:
        confidence -= 0.15
    if len(norm_line1) < 5:
        confidence -= 0.1
    if len(norm_city) < 2:
        confidence -= 0.1

    confidence = max(0.0, min(1.0, confidence))

    # Build components dict
    components = {
        "line1": norm_line1,
        "line2": norm_line2 or "",
        "city": norm_city,
        "state": norm_state or "",
        "postal_code": norm_postal or "",
        "country": norm_country,
    }

    warning = None
    if not norm_state:
        warnings.append("Missing state/province") if False else None
    if not norm_postal:
        warnings.append("Missing postal code") if False else None

    warning = "; ".join(warnings) if warnings else None

    return AddressNormalizationResult(
        original_line1=orig_line1,
        original_line2=orig_line2,
        original_city=orig_city,
        original_state=orig_state,
        original_postal_code=orig_postal,
        original_country=orig_country,
        normalized_line1=norm_line1,
        normalized_line2=norm_line2,
        normalized_city=norm_city,
        normalized_state=norm_state,
        normalized_postal_code=norm_postal,
        normalized_country=norm_country,
        normalized_full=norm_full,
        confidence=confidence,
        warning=warning,
        components=components,
    )
