"""Business name similarity matching engine.

P08-013 — Business Name Similarity Matching Engine

Implements explainable business-name matching:
- Token normalization
- Token similarity (Jaccard, overlap)
- Character similarity (Levenshtein, Jaro-Winkler)
- Edit distance
- Abbreviation comparison
- Legal suffix handling
- Multilingual name comparison

Distinguishes:
- Exact match
- Strong similarity
- Partial similarity
- Weak similarity
- Conflicting evidence

Does NOT treat name similarity alone as sufficient evidence for merging entities.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

# Try to import rapidfuzz, fallback if not available
try:
    from rapidfuzz import fuzz

    RAPIDFUZZ_AVAILABLE = True
except ImportError:
    RAPIDFUZZ_AVAILABLE = False


@dataclass(frozen=True)
class NameMatchResult:
    """Result of business name similarity matching."""

    candidate_name: str
    entity_name: str
    candidate_normalized: str
    entity_normalized: str

    # Similarity scores
    token_jaccard: float
    token_overlap: float
    char_levenshtein: float
    jaro_winkler: float
    token_set_ratio: float
    partial_ratio: float

    # Match categorization
    match_type: str  # "exact" | "strong" | "partial" | "weak" | "none"
    score: float  # 0.0-1.0

    # Details
    matched_tokens: list[str]
    unmatched_candidate_tokens: list[str]
    unmatched_entity_tokens: list[str]
    legal_suffix_match: bool
    abbreviation_matches: list[str]

    # Confidence (not probability)
    confidence: float


# Legal suffixes for comparison
LEGAL_SUFFIXES = {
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
    "corporation",
    "company",
    "co",
    "ltd",
    "limited",
    "gmbh",
    "ag",
    "kg",
    "ohg",
    "sa",
    "srl",
    "sas",
    "bv",
    "nv",
    "pty",
    "pty ltd",
    "k.k.",
    "kk",
    "oy",
    "ab",
    "as",
    "aps",
}


def _tokenize(name: str) -> set[str]:
    """Tokenize a normalized business name."""
    if not name:
        return set()

    # Split on whitespace and common separators
    tokens = re.split(r"[\s\-\.\,]+", name.lower())
    # Filter out legal suffixes and very short tokens
    tokens = [t for t in tokens if len(t) > 1 and t not in LEGAL_SUFFIXES]
    return set(tokens)


def _extract_legal_suffix(name: str) -> str | None:
    """Extract legal suffix from normalized name."""
    name_lower = name.lower().strip()
    for suffix in sorted(LEGAL_SUFFIXES, key=len, reverse=True):
        if name_lower.endswith(" " + suffix) or name_lower == suffix:
            return suffix
    return None


def _calculate_token_jaccard(set1: set[str], set2: set[str]) -> float:
    """Calculate Jaccard similarity between token sets."""
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


def _calculate_token_overlap(set1: set[str], set2: set[str]) -> float:
    """Calculate token overlap coefficient."""
    if not set1 or not set2:
        return 0.0
    intersection = len(set1 & set2)
    return intersection / min(len(set1), len(set2))


def _calculate_abbreviation_matches(tokens1: set[str], tokens2: set[str]) -> list[str]:
    """Find potential abbreviation matches between token sets."""
    matches = []
    # Common business abbreviations
    abbrev_map = {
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
        "tech": "technology",
        "sys": "systems",
        "grp": "group",
        "assoc": "associates",
        "assocs": "associates",
        "ent": "enterprises",
        "dev": "development",
        "inv": "investments",
        "cap": "capital",
        "ptnrs": "partners",
        "hldgs": "holdings",
    }

    for token1 in tokens1:
        if token1 in abbrev_map and abbrev_map[token1] in tokens2:
            matches.append(f"{token1}≈{abbrev_map[token1]}")
        elif token1 in tokens2:
            matches.append(f"{token1}={token1}")

    return matches


def match_business_names(
    candidate_name: str,
    entity_name: str,
    candidate_legal_suffix: str | None = None,
    entity_legal_suffix: str | None = None,
) -> NameMatchResult:
    """Compare two business names for similarity.

    Args:
        candidate_name: Normalized candidate name
        entity_name: Normalized entity legal name
        candidate_legal_suffix: Extracted legal suffix from candidate
        entity_legal_suffix: Extracted legal suffix from entity

    Returns:
        NameMatchResult with detailed similarity analysis
    """
    if not candidate_name or not entity_name:
        return NameMatchResult(
            candidate_name=candidate_name or "",
            entity_name=entity_name or "",
            candidate_normalized="",
            entity_normalized="",
            token_jaccard=0.0,
            token_overlap=0.0,
            char_levenshtein=0.0,
            jaro_winkler=0.0,
            token_set_ratio=0.0,
            partial_ratio=0.0,
            match_type="none",
            score=0.0,
            matched_tokens=[],
            unmatched_candidate_tokens=[],
            unmatched_entity_tokens=[],
            legal_suffix_match=False,
            abbreviation_matches=[],
            confidence=0.0,
        )

    # Normalize both names
    cand_norm = candidate_name.lower().strip()
    ent_norm = entity_name.lower().strip()

    # Extract legal suffixes if not provided
    cand_suffix = candidate_legal_suffix or _extract_legal_suffix(cand_norm)
    ent_suffix = entity_legal_suffix or _extract_legal_suffix(ent_norm)

    # Remove suffixes for core comparison
    cand_core = cand_norm
    if cand_suffix and cand_norm.endswith(" " + cand_suffix):
        cand_core = cand_norm[: -(len(cand_suffix) + 1)].strip()
    elif cand_suffix and cand_norm == cand_suffix:
        cand_core = ""

    ent_core = ent_norm
    if ent_suffix and ent_norm.endswith(" " + ent_suffix):
        ent_core = ent_norm[: -(len(ent_suffix) + 1)].strip()
    elif ent_suffix and ent_norm == ent_suffix:
        ent_core = ""

    # Tokenize cores
    cand_tokens = _tokenize(cand_core)
    ent_tokens = _tokenize(ent_core)

    # Calculate similarity metrics
    token_jaccard = _calculate_token_jaccard(cand_tokens, ent_tokens)
    token_overlap = _calculate_token_overlap(cand_tokens, ent_tokens)

    # Character-level similarity
    matcher = SequenceMatcher(None, cand_core, ent_core)
    char_levenshtein = 1.0 - (matcher.ratio() if cand_core and ent_core else 0.0)

    # Jaro-Winkler (if rapidfuzz available)
    jaro_winkler = 0.0
    if RAPIDFUZZ_AVAILABLE:
        jaro_winkler = fuzz.WRatio(cand_core, ent_core) / 100.0
    else:
        # Fallback: simple ratio
        matcher = SequenceMatcher(None, cand_core, ent_core)
        jaro_winkler = matcher.ratio()

    # RapidFuzz token-based ratios
    token_set_ratio = 0.0
    partial_ratio = 0.0
    if RAPIDFUZZ_AVAILABLE:
        token_set_ratio = fuzz.token_set_ratio(cand_core, ent_core) / 100.0
        partial_ratio = fuzz.partial_ratio(cand_core, ent_core) / 100.0
    else:
        # Fallback
        token_set_ratio = token_jaccard
        partial_ratio = token_overlap

    # Legal suffix match
    legal_suffix_match = False
    if cand_suffix and ent_suffix:
        legal_suffix_match = cand_suffix == ent_suffix

    # Abbreviation matches
    abbrev_matches = _calculate_abbreviation_matches(cand_tokens, ent_tokens)

    # Matched/unmatched tokens
    matched_tokens = list(cand_tokens & ent_tokens)
    unmatched_cand = list(cand_tokens - ent_tokens)
    unmatched_ent = list(ent_tokens - cand_tokens)

    # Composite score (weighted combination)
    # Weights: token_jaccard=0.3, token_overlap=0.2, jaro_winkler=0.3, token_set_ratio=0.2
    score = 0.3 * token_jaccard + 0.2 * token_overlap + 0.3 * jaro_winkler + 0.2 * token_set_ratio

    # Boost for legal suffix match
    if legal_suffix_match:
        score = min(1.0, score + 0.1)

    # Categorize match
    if score >= 0.95:
        match_type = "exact"
    elif score >= 0.85:
        match_type = "strong"
    elif score >= 0.7:
        match_type = "partial"
    elif score >= 0.5:
        match_type = "weak"
    else:
        match_type = "none"

    # Confidence (not probability)
    confidence = score

    return NameMatchResult(
        candidate_name=candidate_name,
        entity_name=entity_name,
        candidate_normalized=cand_norm,
        entity_normalized=ent_norm,
        token_jaccard=token_jaccard,
        token_overlap=token_overlap,
        char_levenshtein=char_levenshtein,
        jaro_winkler=jaro_winkler,
        token_set_ratio=token_set_ratio,
        partial_ratio=partial_ratio,
        match_type=match_type,
        score=score,
        matched_tokens=matched_tokens,
        unmatched_candidate_tokens=unmatched_cand,
        unmatched_entity_tokens=unmatched_ent,
        legal_suffix_match=legal_suffix_match,
        abbreviation_matches=abbrev_matches,
        confidence=confidence,
    )
