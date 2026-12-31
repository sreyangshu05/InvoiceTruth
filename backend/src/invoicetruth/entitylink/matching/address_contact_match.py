"""Address & contact similarity matching.

P08-014 — Address & Contact Similarity Matching

Implements address and contact comparison:
- Street and building similarity
- Postal code
- City
- State/region
- Country
- Email domain
- Exact email address
- Phone number
- Contact overlap

Accounts for shared offices, business parks, accounting firms, and other
legitimate shared contact situations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any


@dataclass(frozen=True)
class AddressMatchResult:
    """Result of address comparison."""

    candidate_address: str
    entity_address: str

    # Component scores
    line1_similarity: float
    line2_similarity: float
    city_similarity: float
    state_match: bool
    postal_code_match: bool
    country_match: bool

    # Overall
    match_type: str  # "exact" | "strong" | "partial" | "shared_building" | "none"
    score: float
    confidence: float

    # Evidence
    matched_components: list[str]
    conflicting_components: list[str]
    shared_building_indicators: list[str]


@dataclass(frozen=True)
class ContactMatchResult:
    """Result of contact comparison."""

    candidate_value: str
    entity_value: str
    contact_type: str  # "email" | "phone" | "fax" | "website" | "contact_person"

    # Scores
    exact_match: bool
    domain_match: bool  # For email
    similarity: float

    # Overall
    match_type: str  # "exact" | "domain" | "partial" | "none"
    score: float
    confidence: float

    # Evidence
    matched_parts: list[str]


def match_addresses(
    candidate: dict[str, Any],
    entity_address: dict[str, Any],
) -> AddressMatchResult:
    """Compare two addresses for similarity.

    Args:
        candidate: Dict with keys: line1, line2, city, state, postal_code, country
        entity_address: Dict with same keys

    Returns:
        AddressMatchResult with component scores and overall assessment
    """

    # Normalize components for comparison
    def norm(s: str | None) -> str:
        if not s:
            return ""
        return re.sub(r"\s+", " ", s.strip().lower())

    cand = {k: norm(v) for k, v in candidate.items()}
    ent = {k: norm(v) for k, v in entity_address.items()}

    # Line 1 similarity (street address)
    line1_sim = _fuzzy_ratio(cand.get("line1", ""), ent.get("line1", ""))

    # Line 2 similarity
    _fuzzy_ratio(cand.get("line2", ""), ent.get("line2", ""))

    # City similarity
    city_sim = _fuzzy_ratio(cand.get("city", ""), ent.get("city", ""))

    # State match (exact after normalization)
    state_match = cand.get("state", "") == ent.get("state", "")

    # Postal code match (exact)
    postal_match = cand.get("postal_code", "") == ent.get("postal_code", "")

    # Country match
    country_match = cand.get("country", "") == ent.get("country", "")

    # Determine match type
    matched = []
    conflicting = []
    shared_indicators = []

    if country_match:
        matched.append("country")
    else:
        conflicting.append("country")

    if state_match:
        matched.append("state")
    elif cand.get("state") and ent.get("state"):
        conflicting.append("state")

    if postal_match:
        matched.append("postal_code")
    elif cand.get("postal_code") and ent.get("postal_code"):
        conflicting.append("postal_code")

    if city_sim >= 0.9:
        matched.append("city")
    elif city_sim >= 0.7:
        matched.append("city:partial")
    elif cand.get("city") and ent.get("city"):
        conflicting.append("city")

    if cand.get("line1") and ent.get("line1"):
        if line1_sim >= 0.9:
            matched.append("line1")
        elif line1_sim >= 0.7:
            matched.append("line1:partial")
        else:
            # Check for shared building indicators
            shared = _detect_shared_building(cand["line1"], ent["line1"])
            if shared:
                shared_indicators.extend(shared)

    if cand.get("line2") and ent.get("line2"):
        if _fuzzy_ratio(cand["line2"], ent["line2"]) >= 0.8:
            matched.append("line2")

    # Determine match type
    matched_count = len(matched)
    conflict_count = len(conflicting)

    if conflict_count == 0 and matched_count >= 5:
        match_type = "exact"
        score = 1.0
    elif conflict_count == 0 and matched_count >= 4:
        score = 0.85
        match_type = "strong"
    elif conflict_count == 0 and matched_count >= 3:
        score = 0.65
        match_type = "partial"
    elif shared_indicators and conflict_count == 0:
        score = 0.55
        match_type = "shared_building"
    elif conflict_count >= 2:
        score = 0.1
        match_type = "none"
    else:
        score = max(0.0, len(matched) / 6.0)
        match_type = "weak" if score > 0.3 else "none"

    confidence = score

    return AddressMatchResult(
        candidate_address=", ".join(
            filter(
                None,
                [
                    cand.get("line1"),
                    cand.get("city"),
                    cand.get("state"),
                    cand.get("postal_code"),
                    cand.get("country"),
                ],
            )
        ),
        entity_address=", ".join(
            filter(
                None,
                [
                    ent.get("line1"),
                    ent.get("city"),
                    ent.get("state"),
                    ent.get("postal_code"),
                    ent.get("country"),
                ],
            )
        ),
        line1_similarity=_fuzzy_ratio(cand.get("line1", ""), ent.get("line1", "")),
        line2_similarity=_fuzzy_ratio(cand.get("line2", ""), ent.get("line2", "")),
        city_similarity=_fuzzy_ratio(cand.get("city", ""), ent.get("city", "")),
        state_match=state_match,
        postal_code_match=postal_match,
        country_match=country_match,
        match_type=match_type,
        score=score,
        confidence=confidence,
        matched_components=matched,
        conflicting_components=conflicting,
        shared_building_indicators=shared_indicators,
    )


def _detect_shared_building(addr1: str, addr2: str) -> list[str]:
    """Detect shared building indicators (suite, floor, building name)."""
    indicators = []

    # Suite/floor/unit patterns
    suite_pattern = r"(suite|ste|unit|#|floor|fl|apt|apartment)\s*[\w\-]+"
    for addr in [addr1, addr2]:
        matches = re.findall(suite_pattern, addr, re.IGNORECASE)
        indicators.extend(matches)

    # Building name (if both have same building name)
    # Simple heuristic: common proper nouns
    words1 = set(re.findall(r"\b[A-Z][a-z]+\b", addr1))
    words2 = set(re.findall(r"\b[A-Z][a-z]+\b", addr2))
    common = words1 & words2
    if len(common) >= 2:
        indicators.append(f"shared_building_name:{','.join(sorted(common))}")

    return list(set(indicators))  # Deduplicate


def match_contacts(
    candidate: dict[str, Any],
    entity_contact: dict[str, Any],
) -> ContactMatchResult:
    """Compare two contact values.

    Args:
        candidate: Dict with keys: type, value, normalized_value
        entity_contact: Dict with same keys

    Returns:
        ContactMatchResult
    """
    cand_type = candidate.get("type", "")
    cand_val = candidate.get("normalized_value", candidate.get("value", "")).lower().strip()
    ent_type = entity_contact.get("type", "")
    ent_val = (
        entity_contact.get("normalized_value", entity_contact.get("value", "")).lower().strip()
    )

    if cand_type != ent_type:
        return ContactMatchResult(
            candidate_value=candidate.get("value", ""),
            entity_value=entity_contact.get("value", ""),
            contact_type=cand_type or ent_type,
            exact_match=False,
            domain_match=False,
            similarity=0.0,
            match_type="none",
            score=0.0,
            confidence=0.0,
            matched_parts=[],
        )

    if cand_type == "email":
        return _match_emails(cand_val, ent_val)
    elif cand_type == "phone":
        return _match_phones(cand_val, ent_val)
    else:
        # Generic string comparison
        similarity = _fuzzy_ratio(cand_val, ent_val)
        exact = cand_val == ent_val
        return ContactMatchResult(
            candidate_value=candidate.get("value", ""),
            entity_value=entity_contact.get("value", ""),
            contact_type=cand_type,
            exact_match=exact,
            domain_match=False,
            similarity=similarity,
            match_type="exact" if exact else ("partial" if similarity > 0.8 else "none"),
            score=1.0 if exact else similarity,
            confidence=1.0 if exact else similarity,
            matched_parts=["exact"] if exact else (["partial"] if similarity > 0.7 else []),
        )


def _match_emails(cand: str, ent: str) -> ContactMatchResult:
    """Compare two email addresses."""
    exact = cand == ent

    # Domain match
    cand_domain = cand.split("@")[-1] if "@" in cand else ""
    ent_domain = ent.split("@")[-1] if "@" in ent else ""
    domain_match = cand_domain == ent_domain

    # Local part similarity
    cand_local = cand.split("@")[0] if "@" in cand else cand
    ent_local = ent.split("@")[0] if "@" in ent else ent
    local_sim = _fuzzy_ratio(cand_local, ent_local)

    if exact:
        match_type = "exact"
        score = 1.0
    elif domain_match and local_sim >= 0.8:
        match_type = "domain"
        score = 0.85
    elif domain_match:
        match_type = "domain"
        score = 0.6
    elif local_sim >= 0.8:
        match_type = "partial"
        score = 0.7
    else:
        match_type = "none"
        score = 0.0

    matched = []
    if exact:
        matched.append("exact")
    if domain_match:
        matched.append("domain")
    if local_sim >= 0.8:
        matched.append("local_part")

    return ContactMatchResult(
        candidate_value=cand,
        entity_value=ent,
        contact_type="email",
        exact_match=exact,
        domain_match=domain_match,
        similarity=local_sim,
        match_type=match_type,
        score=score,
        confidence=score,
        matched_parts=matched,
    )


def _match_phones(cand: str, ent: str) -> ContactMatchResult:
    """Compare two phone numbers."""
    exact = cand == ent

    # Remove formatting for comparison
    cand_digits = re.sub(r"\D", "", cand)
    ent_digits = re.sub(r"\D", "", ent)
    digits_match = cand_digits == ent_digits

    if exact:
        match_type = "exact"
        score = 1.0
    elif digits_match:
        match_type = "exact"
        score = 0.95
    else:
        # Compare last N digits (common for shared office lines)
        match_type = (
            "partial" if cand_digits[-7:] == ent_digits[-7:] and len(cand_digits) >= 7 else "none"
        )
        score = 0.5 if match_type == "partial" else 0.0

    matched = []
    if exact:
        matched.append("exact")
    if digits_match:
        matched.append("digits")

    return ContactMatchResult(
        candidate_value=cand,
        entity_value=ent,
        contact_type="phone",
        exact_match=exact,
        domain_match=False,
        similarity=1.0 if exact or digits_match else 0.0,
        match_type=match_type,
        score=score,
        confidence=score,
        matched_parts=matched,
    )


def _fuzzy_ratio(s1: str, s2: str) -> float:
    """Compute fuzzy string ratio (0.0-1.0)."""
    if not s1 and not s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    try:
        from rapidfuzz import fuzz

        return fuzz.ratio(s1, s2) / 100.0
    except ImportError:
        # Fallback
        matcher = SequenceMatcher(None, s1, s2)
        return matcher.ratio()
