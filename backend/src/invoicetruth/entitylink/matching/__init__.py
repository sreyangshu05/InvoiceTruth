"""EntityLink matching engines.

P08-011 through P08-017 — Matching Engine Suite

STATUS: Implemented against the existing InvoiceTruth foundation.

Components:
- candidate_generation: Candidate generation & entity search index
- exact_match: Exact identifier matching engine
- name_match: Business name similarity matching engine
- address_contact_match: Address & contact similarity matching
- composite_match: Composite entity matching engine
- confidence: Match confidence calibration & decision thresholds
- explanation: Entity match explanation & evidence provenance
"""

from __future__ import annotations

from .address_contact_match import (
    AddressMatchResult,
    ContactMatchResult,
    match_addresses,
    match_contacts,
)
from .candidate_generation import (
    CandidateGenerator,
    generate_candidates,
)
from .composite_match import (
    CompositeMatchResult,
    MatchCategory,
    composite_match,
)
from .confidence import (
    MatchThresholds,
    calibrate_confidence,
)
from .exact_match import (
    ExactMatchResult,
    match_exact_identifiers,
)
from .explanation import (
    MatchExplanation,
    explain_match,
)
from .name_match import (
    NameMatchResult,
    match_business_names,
)

__all__ = [
    "generate_candidates",
    "CandidateGenerator",
    "match_exact_identifiers",
    "ExactMatchResult",
    "match_business_names",
    "NameMatchResult",
    "match_addresses",
    "match_contacts",
    "AddressMatchResult",
    "ContactMatchResult",
    "composite_match",
    "CompositeMatchResult",
    "MatchCategory",
    "calibrate_confidence",
    "MatchThresholds",
    "explain_match",
    "MatchExplanation",
]
