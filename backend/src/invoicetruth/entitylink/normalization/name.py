"""Business name normalization.

P08-007 — Identity Data Normalization Engine

Deterministic normalization for business names:
- Case normalization
- Whitespace handling
- Punctuation removal
- Legal suffix handling (LLC, Inc, Ltd, etc.)
- Common abbreviation expansion
- Unicode/multilingual support
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# Common legal suffixes (sorted by length descending for greedy matching)
LEGAL_SUFFIXES = [
    "limited liability company",
    "limited liability partnership",
    "professional corporation",
    "professional association",
    "limited partnership",
    "general partnership",
    "joint venture",
    "incorporated",
    "corporation",
    "company",
    "limited",
    "llc",
    "llp",
    "lp",
    "gp",
    "pc",
    "pa",
    "pllc",
    "plc",
    "inc",
    "corp",
    "co",
    "ltd",
    "llc.",
    "inc.",
    "corp.",
    "co.",
    "ltd.",
    "gmbh",
    "ag",
    "kg",
    "ohg",
    "sa",
    "srl",
    "sas",
    "bv",
    "nv",
    "pty ltd",
    "pty",
    "k.k.",
    "k.k",
    "k.k.",
    "kk",
    "y.k.",
    "y.k",
    "oy",
    "ab",
    "as",
    "aps",
    "b.v.",
    "bv",
    "nv",
    "s.a.",
    "sa",
    "s.r.l.",
    "srl",
    "s.a.s.",
    "sas",
    "ltd",
    "inc",
    "corp",
    "llc",
    "llp",
]

# Common abbreviations
ABBREVIATIONS = {
    "intl": "international",
    "int": "international",
    "corp": "corporation",
    "inc": "incorporated",
    "ltd": "limited",
    "co": "company",
    "mfg": "manufacturing",
    "mgt": "management",
    "svcs": "services",
    "svc": "service",
    "solns": "solutions",
    "soln": "solution",
    "tech": "technology",
    "techno": "technology",
    "sys": "systems",
    "grp": "group",
    "assoc": "associates",
    "assocs": "associates",
    "ent": "enterprises",
    "ents": "enterprises",
    "ind": "industries",
    "inds": "industries",
    "dev": "development",
    "devl": "development",
    "inv": "investments",
    "invst": "investments",
    "cap": "capital",
    "ptnrs": "partners",
    "ptnr": "partner",
    "hldgs": "holdings",
    "hldg": "holding",
    "glbl": "global",
    "natl": "national",
    "regl": "regional",
    "loc": "local",
    "div": "division",
    "dept": "department",
    "admin": "administration",
    "mgmt": "management",
    "ops": "operations",
    "prod": "production",
    "r&d": "research and development",
    "rd": "research and development",
    "qa": "quality assurance",
    "hr": "human resources",
    "it": "information technology",
    "is": "information systems",
    "sw": "software",
    "hw": "hardware",
    "ai": "artificial intelligence",
    "ml": "machine learning",
    "iot": "internet of things",
    "saas": "software as a service",
    "paas": "platform as a service",
    "iaas": "infrastructure as a service",
    "erp": "enterprise resource planning",
    "crm": "customer relationship management",
    "bi": "business intelligence",
    "etl": "extract transform load",
    "api": "application programming interface",
    "ui": "user interface",
    "ux": "user experience",
    "devops": "development operations",
    "secops": "security operations",
    "netops": "network operations",
}


@dataclass(frozen=True)
class BusinessNameNormalizationResult:
    """Result of business name normalization."""

    original: str
    normalized: str
    confidence: float
    warning: str | None = None
    legal_suffix: str | None = None
    core_name: str | None = None
    metadata: dict[str, Any] = None


def normalize_legal_suffixes(name: str) -> tuple[str, str | None]:
    """Extract and normalize legal suffix from business name.

    Returns:
        Tuple of (core_name_without_suffix, normalized_suffix_or_none)
    """
    if not name:
        return "", None

    # Sort by length descending for greedy matching
    sorted_suffixes = sorted(LEGAL_SUFFIXES, key=len, reverse=True)
    lower_name = name.lower().strip()

    for suffix in sorted_suffixes:
        # Match suffix at word boundary at end of string
        pattern = r"\b" + re.escape(suffix.lower()) + r"\b\s*$"
        match = re.search(pattern, lower_name)
        if match:
            # Found suffix
            core = lower_name[: match.start()].strip()
            # Normalize suffix to standard form
            normalized_suffix = _standardize_suffix(suffix)
            return core, normalized_suffix

    return lower_name, None


def _standardize_suffix(suffix: str) -> str:
    """Map various suffix forms to standard canonical form."""
    suffix_lower = suffix.lower().strip().rstrip(".")

    # Map to canonical forms
    canonical_map = {
        "llc": "LLC",
        "llc.": "LLC",
        "limited liability company": "LLC",
        "llp": "LLP",
        "llp.": "LLP",
        "limited liability partnership": "LLP",
        "pc": "PC",
        "pc.": "PC",
        "professional corporation": "PC",
        "pa": "PA",
        "pa.": "PA",
        "professional association": "PA",
        "lp": "LP",
        "lp.": "LP",
        "limited partnership": "LP",
        "gp": "GP",
        "gp.": "GP",
        "general partnership": "GP",
        "inc": "Inc.",
        "inc.": "Inc.",
        "incorporated": "Inc.",
        "corp": "Corp.",
        "corp.": "Corp.",
        "corporation": "Corp.",
        "co": "Co.",
        "co.": "Co.",
        "company": "Co.",
        "ltd": "Ltd.",
        "ltd.": "Ltd.",
        "limited": "Ltd.",
        "pllc": "PLLC",
        "pllc.": "PLLC",
        "plc": "PLC",
        "plc.": "PLC",
        "gmbh": "GmbH",
        "ag": "AG",
        "kg": "KG",
        "ohg": "OHG",
        "sa": "SA",
        "srl": "SRL",
        "s.r.l.": "SRL",
        "sas": "SAS",
        "s.a.s.": "SAS",
        "bv": "BV",
        "b.v.": "BV",
        "nv": "NV",
        "pty ltd": "Pty Ltd",
        "pty": "Pty",
        "kk": "K.K.",
        "k.k.": "K.K.",
        "k.k": "K.K.",
        "oy": "OY",
        "ab": "AB",
        "as": "AS",
        "aps": "ApS",
    }

    return canonical_map.get(suffix_lower, suffix.upper())


def expand_abbreviations(name: str) -> str:
    """Expand common business abbreviations in name.

    Only expands known abbreviations at word boundaries.
    """
    if not name:
        return name

    words = name.split()
    expanded_words = []

    for word in words:
        # Strip punctuation for lookup
        clean_word = re.sub(r"[^\w]", "", word.lower())
        if clean_word in ABBREVIATIONS:
            expanded_words.append(ABBREVIATIONS[clean_word])
        else:
            expanded_words.append(word)

    return " ".join(expanded_words)


def normalize_business_name(name: str) -> BusinessNameNormalizationResult:
    """Normalize a business name for matching and storage.

    Steps:
    1. Strip whitespace
    2. Extract legal suffix
    3. Normalize core name (case, whitespace, punctuation)
    4. Expand known abbreviations
    5. Reconstruct with standardized suffix

    Returns:
        BusinessNameNormalizationResult with original, normalized, confidence, warnings
    """
    if not name or not name.strip():
        return BusinessNameNormalizationResult(
            original=name or "",
            normalized="",
            confidence=0.0,
            warning="Empty business name",
            metadata={"empty": True},
        )

    original = name.strip()
    if not original:
        return BusinessNameNormalizationResult(
            original=original,
            normalized="",
            confidence=0.0,
            warning="Business name is only whitespace",
            metadata={"empty": True},
        )

    # Step 1: Extract legal suffix
    core_name, legal_suffix = normalize_legal_suffixes(original)

    if not core_name:
        # Name was only a suffix (e.g., "LLC")
        return BusinessNameNormalizationResult(
            original=original,
            normalized=legal_suffix or "",
            confidence=0.5,
            warning="Name appears to be only a legal suffix",
            legal_suffix=legal_suffix,
            core_name="",
            metadata={"only_suffix": True},
        )

    # Step 2: Normalize core name
    # - Collapse multiple whitespace
    # - Remove punctuation except hyphens and apostrophes (which can be meaningful)
    # - Standardize case to title case
    # - Remove extra punctuation (periods, commas, etc.) but keep hyphens
    normalized_core = core_name
    normalized_core = re.sub(r"\s+", " ", normalized_core)  # Collapse whitespace
    normalized_core = re.sub(
        r"[^\w\s\-']", " ", normalized_core
    )  # Remove punctuation except hyphens/apostrophes
    normalized_core = re.sub(r"\s+", " ", normalized_core).strip()  # Collapse again

    # Step 3: Expand abbreviations in core name
    expanded_core = expand_abbreviations(normalized_core)

    # Step 4: Title case (preserve known acronyms)
    # Simple approach: title case, but preserve all-caps words (likely acronyms)
    words = expanded_core.split()
    title_words = []
    for word in words:
        if word.isupper() and len(word) <= 5:
            # Likely an acronym, keep as-is
            title_words.append(word)
        else:
            title_words.append(word.capitalize())
    expanded_core = " ".join(title_words)

    # Step 5: Reconstruct with standardized suffix
    if legal_suffix:
        normalized = f"{expanded_core} {legal_suffix}"
    else:
        normalized = expanded_core

    # Calculate confidence
    confidence = _calculate_name_confidence(original, normalized, legal_suffix)

    # Warnings
    warning = None
    if len(original) > 200:
        warning = "Name exceeds typical length, may contain extra text"
    elif not legal_suffix and " " not in core_name:
        warning = "Single-word name without legal suffix"

    return BusinessNameNormalizationResult(
        original=original,
        normalized=normalized,
        confidence=confidence,
        warning=warning,
        legal_suffix=legal_suffix,
        core_name=expanded_core,
        metadata={
            "had_suffix": legal_suffix is not None,
            "core_length": len(expanded_core),
            "total_length": len(normalized),
        },
    )


def _calculate_name_confidence(original: str, normalized: str, suffix: str | None) -> float:
    """Calculate confidence score for name normalization."""
    score = 1.0

    # Penalize very short names
    if len(normalized) < 3:
        score -= 0.3

    # Penalize very long names
    if len(normalized) > 150:
        score -= 0.2

    # Bonus for having a legal suffix
    if suffix:
        score += 0.1

    # Penalize if normalization changed length significantly
    length_ratio = len(normalized) / max(len(original), 1)
    if length_ratio < 0.5 or length_ratio > 2.0:
        score -= 0.2

    return max(0.0, min(1.0, score))
