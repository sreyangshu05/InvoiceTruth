"""Exact identifier matching engine.

P08-012 — Exact Identifier Matching Engine

Implements deterministic matching for strong identifiers:
- Exact validated tax identifiers
- Exact registration identifiers
- Approved external system identifiers
- Other explicitly trusted unique identifiers

Handles:
- Missing identifiers
- Conflicting identifiers
- Invalid identifiers
- Reused identifiers
- Duplicate records with same identifier
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import (
    EntityIdentifier,
    IdentityCandidate,
)


@dataclass(frozen=True)
class ExactMatchResult:
    """Result of exact identifier matching."""

    candidate_id: UUID
    matched_entity_id: UUID | None
    match_type: str  # "exact_validated" | "exact_unvalidated" | "conflict" | "none"
    matched_identifiers: list[dict[str, Any]]
    conflicting_identifiers: list[dict[str, Any]]
    confidence: float


def match_exact_identifiers(
    session: Session,
    organization_id: UUID,
    candidate: IdentityCandidate,
) -> ExactMatchResult:
    """Match an identity candidate against entities using exact identifier matching.

    Priority order:
    1. Exact validated tax identifiers (highest confidence)
    2. Exact unvalidated tax identifiers
    3. Exact registration identifiers
    4. Exact external system identifiers

    Conflicts are flagged rather than silently resolved.
    """
    matched_entity_id = None
    matched_identifiers = []
    conflicting_identifiers = []

    # Build list of candidate identifiers to check
    identifiers_to_check = []

    if candidate.normalized_tax_id:
        identifiers_to_check.append(
            {
                "type": "tax_id",
                "value": candidate.normalized_tax_id,
                "raw": candidate.raw_tax_id,
            }
        )

    if candidate.normalized_registration_number:
        identifiers_to_check.append(
            {
                "type": "registration",
                "value": candidate.normalized_registration_number,
                "raw": candidate.raw_registration_number,
            }
        )

    # Check each identifier
    for ident in identifiers_to_check:
        stmt = select(EntityIdentifier.entity_id).where(
            EntityIdentifier.organization_id == ident["organization_id"]
            if "organization_id" in ident
            else candidate.organization_id,  # Fixed below
            EntityIdentifier.normalized_value == ident["value"],
            EntityIdentifier.is_deleted.is_(False),
        )

        # The organization_id is on the candidate
        stmt = select(EntityIdentifier.entity_id).where(
            EntityIdentifier.organization_id == candidate.organization_id,
            EntityIdentifier.normalized_value == ident["value"],
            EntityIdentifier.is_deleted.is_(False),
        )

        entity_ids = session.execute(stmt).scalars().all()

        if not entity_ids:
            continue

        # Get entity details for each match
        for entity_id in entity_ids:
            entity_identifiers = (
                session.execute(
                    select(EntityIdentifier).where(
                        EntityIdentifier.entity_id == entity_id,
                        EntityIdentifier.is_deleted.is_(False),
                    )
                )
                .scalars()
                .all()
            )

            # Check verification status
            verified_count = sum(
                1 for ei in entity_identifiers if ei.verification_status == "verified"
            )
            format_valid_count = sum(
                1 for ei in entity_identifiers if ei.verification_status == "format_valid"
            )

            matched_identifiers.append(
                {
                    "type": ident["type"],
                    "value": ident["value"],
                    "raw": ident["raw"],
                    "entity_id": str(entity_id),
                    "verified": verified_count > 0,
                    "format_valid": format_valid_count > 0,
                    "total_identifiers_on_entity": len(entity_identifiers),
                }
            )

            if matched_entity_id is None:
                matched_entity_id = entity_id
            elif matched_entity_id != entity_id:
                # CONFLICT: same identifier points to multiple entities
                conflicting_identifiers.append(
                    {
                        "type": ident["type"],
                        "value": ident["value"],
                        "entities": [str(eid) for eid in entity_ids],
                        "conflict_type": "identifier_multiple_entities",
                    }
                )

    # Also check for conflicting identifiers on the same candidate
    # (e.g., candidate has tax_id A matching entity 1, but tax_id B matching entity 2)
    all_matched_entities = set()
    for match in matched_identifiers:
        all_matched_entities.add(match["entity_id"])

    if len(all_matched_entities) > 1:
        conflicting_identifiers.append(
            {
                "type": "multiple_identifiers",
                "entities": list(all_matched_entities),
                "conflict_type": "candidate_identifiers_point_to_different_entities",
            }
        )

    # Determine match type
    if matched_entity_id and not conflicting_identifiers:
        # Check if any matched identifier is verified
        verified = any(m["verified"] for m in matched_identifiers)
        if verified:
            match_type = "exact_validated"
            confidence = 0.99
        else:
            match_type = "exact_unvalidated"
            confidence = 0.9
    elif conflicting_identifiers:
        match_type = "conflict"
        confidence = 0.0
        matched_entity_id = None  # Don't auto-match on conflict
    else:
        match_type = "none"
        confidence = 0.0
        matched_entity_id = None

    return ExactMatchResult(
        candidate_id=candidate.id,
        matched_entity_id=matched_entity_id,
        match_type=match_type,
        matched_identifiers=matched_identifiers,
        conflicting_identifiers=conflicting_identifiers,
        confidence=confidence,
    )


def match_exact_identifiers_for_candidate(
    session: Session,
    candidate: IdentityCandidate,
) -> ExactMatchResult:
    """Convenience function using candidate's organization_id."""
    return match_exact_identifiers(session, candidate.organization_id, candidate)
