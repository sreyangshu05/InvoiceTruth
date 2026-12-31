"""EntityLink domain models.

P08-002 — EntityLink Domain Model & Identity Architecture

STATUS: Implemented against the existing InvoiceTruth foundation.

Defines distinct concepts for:
- Business entity (master record)
- Entity roles (supplier, customer, both)
- Entity aliases (trading names, former names)
- Entity identifiers (tax IDs, registration numbers, external refs)
- Addresses and contacts
- Extracted identity candidates (from TruthOCR)
- Match candidates (proposed entity matches)
- Match decisions (confirmed, rejected, uncertain)
- Entity relationships (parent/subsidiary, supplier/customer)
- Merge/split history
- Identity evidence and provenance
"""

from __future__ import annotations

# EntityLinkJob is defined in invoicetruth.db.models
from invoicetruth.db.models import EntityLinkJob

from .errors import (
    DocumentNotEligibleError,
    EntityConflictError,
    EntityNotEligibleError,
    EntityNotFoundError,
    InvalidJobStateError,
    JobAlreadyExistsError,
    JobNotFoundError,
)
from .models import (
    Entity,
    EntityAddress,
    EntityAlias,
    EntityAuditEvent,
    EntityContact,
    EntityIdentifier,
    EntityRelationship,
    EntityRole,
    IdentityCandidate,
    MatchCandidate,
    MatchDecision,
    MergeHistory,
    SplitHistory,
)

__all__ = [
    "Entity",
    "EntityRole",
    "EntityAlias",
    "EntityIdentifier",
    "EntityAddress",
    "EntityContact",
    "EntityRelationship",
    "IdentityCandidate",
    "MatchCandidate",
    "MatchDecision",
    "MergeHistory",
    "SplitHistory",
    "EntityAuditEvent",
    "EntityLinkJob",
    "EntityNotEligibleError",
    "JobAlreadyExistsError",
    "JobNotFoundError",
    "InvalidJobStateError",
    "DocumentNotEligibleError",
    "EntityNotFoundError",
    "EntityConflictError",
]
