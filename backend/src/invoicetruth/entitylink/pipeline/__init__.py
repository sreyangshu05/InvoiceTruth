"""EntityLink processing pipeline.

P08-005 through P08-010 — Identity Data Ingestion & Normalization

STATUS: Implemented against the existing InvoiceTruth foundation.

Pipeline stages:
- Eligibility & preflight (P08-005)
- TruthOCR integration (P08-006)
- Identity data normalization (P08-007)
- Alias & trading name management (P08-008)
- Business identifier management (P08-009)
- Address & contact management (P08-010)
"""

from __future__ import annotations

from .address_contact_management import manage_addresses, manage_contacts
from .alias_management import manage_aliases
from .eligibility import check_entity_candidate_eligibility
from .identifier_management import manage_identifiers
from .ingestion import ingest_identity_candidates
from .normalization import normalize_candidate
from .preparation import prepare_entity_processing

__all__ = [
    "check_entity_candidate_eligibility",
    "prepare_entity_processing",
    "ingest_identity_candidates",
    "normalize_candidate",
    "manage_aliases",
    "manage_identifiers",
    "manage_addresses",
    "manage_contacts",
]
