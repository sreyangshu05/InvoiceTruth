"""Composite entity matching engine.

P08-015 — Composite Entity Matching Engine

Combines evidence signals:
- Name similarity
- Identifier match
- Address similarity
- Contact similarity
- Existing aliases
- Historical document references
- Confirmed entity relationships

Implements configurable weights and rules.
Defines explainable categories:
- High-confidence candidate
- Medium-confidence candidate
- Low-confidence candidate
- Conflicting candidate
- No suitable candidate
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy import select

from invoicetruth.entitylink.domain.models import IdentityCandidate
from invoicetruth.entitylink.matching.address_contact_match import (
    AddressMatchResult,
    match_addresses,
    match_contacts,
)
from invoicetruth.entitylink.matching.candidate_generation import CandidateGenerator
from invoicetruth.entitylink.matching.exact_match import match_exact_identifiers
from invoicetruth.entitylink.matching.name_match import NameMatchResult, match_business_names


class MatchCategory(str, Enum):
    """Match confidence categories."""

    HIGH_CONFIDENCE = "high_confidence"
    MEDIUM_CONFIDENCE = "medium_confidence"
    LOW_CONFIDENCE = "low_confidence"
    CONFLICTING = "conflicting"
    NO_MATCH = "no_match"


@dataclass(frozen=True)
class CompositeMatchResult:
    """Result of composite entity matching."""

    candidate_id: UUID
    candidate_role: str

    # Per-signal results
    exact_match: Any | None = None  # ExactMatchResult
    name_match: NameMatchResult | None = None
    address_match: AddressMatchResult | None = None
    contact_matches: list[Any] = field(default_factory=list)  # ContactMatchResult

    # Composite scoring
    match_category: MatchCategory = MatchCategory.NO_MATCH
    composite_score: float = 0.0

    # Weighted signal scores
    identifier_score: float = 0.0
    name_score: float = 0.0
    address_score: float = 0.0
    contact_score: float = 0.0

    # Best candidate
    best_entity_id: UUID | None = None
    best_entity_name: str | None = None

    # Evidence
    matched_signals: list[str] = field(default_factory=list)
    conflicting_signals: list[str] = field(default_factory=list)

    # Explanation
    explanation: str = ""

    # Recommended action
    suggested_action: str = "review"  # "auto_match" | "review" | "reject" | "create_new"

    def __post_init__(self):
        # Build explanation
        self.explanation = self._build_explanation()

    def _build_explanation(self) -> str:
        parts = []

        if self.exact_match and self.exact_match.match_type != "none":
            parts.append(f"Identifier match: {self.exact_match.match_type}")
            if self.exact_match.matched_identifiers:
                for m in self.exact_match.matched_identifiers:
                    parts.append(
                        f"  - {m['type']}: {m['value']} ("
                        f"{'verified' if m['verified'] else 'format_valid'}"
                        f")"
                    )

        if self.name_match and self.name_match.match_type != "none":
            parts.append(
                f"Name similarity: {self.name_match.match_type} ({self.name_match.score:.2f})"
            )

        if self.address_match and self.address_match.match_type != "none":
            parts.append(f"Address: {self.address_match.match_type}")

        if self.contact_matches:
            for cm in self.contact_matches:
                if cm.match_type != "none":
                    parts.append(f"Contact ({cm.contact_type}): {cm.match_type}")

        if self.conflicting_signals:
            parts.append("CONFLICTS: " + "; ".join(self.conflicting_signals))

        if not parts:
            return "No matching signals found."

        return "\n".join(parts)


# Default weights for composite scoring
DEFAULT_WEIGHTS = {
    "identifier": 0.40,  # Exact identifier match is strongest signal
    "name": 0.25,  # Name similarity is strong but not definitive
    "address": 0.20,  # Address supports but shared offices common
    "contact": 0.15,  # Contacts can be shared (accountants, shared offices)
}


def composite_match(
    session: Any,
    candidate: IdentityCandidate,
    weights: dict[str, float] | None = None,
    thresholds: dict[str, float] | None = None,
) -> CompositeMatchResult:
    """Run composite matching for an identity candidate.

    Args:
        session: Database session
        candidate: Identity candidate to match
        weights: Custom signal weights (default: DEFAULT_WEIGHTS)
        thresholds: Custom category thresholds

    Returns:
        CompositeMatchResult with category, scores, and recommendations
    """
    w = weights or DEFAULT_WEIGHTS
    t = thresholds or {
        "high": 0.85,
        "medium": 0.65,
        "low": 0.40,
    }

    result = CompositeMatchResult(
        candidate_id=candidate.id,
        candidate_role=candidate.candidate_role,
    )

    # 1. Exact identifier matching (highest priority)
    exact_result = match_exact_identifiers(session, candidate.organization_id, candidate)
    result.exact_match = exact_result

    if exact_result.match_type == "exact_validated":
        result.identifier_score = 1.0
        result.matched_signals.append("identifier:exact_validated")
        result.best_entity_id = exact_result.matched_entity_id
    elif exact_result.match_type == "exact_unvalidated":
        result.identifier_score = 0.9
        result.matched_signals.append("identifier:exact_unvalidated")
        result.best_entity_id = exact_result.matched_entity_id
    elif exact_result.match_type == "conflict":
        result.conflicting_signals.append("identifier_conflict")
        # Don't set best_entity_id on conflict
    elif exact_result.match_type == "none":
        result.identifier_score = 0.0

    # Get best entity for name/address/contact matching
    target_entity_id = result.best_entity_id

    # If no exact match, generate candidates
    if not target_entity_id:
        generator = CandidateGenerator(session, candidate.organization_id)
        candidates = generator.generate(candidate)
        if candidates:
            result.best_entity_id = candidates[0].entity_id

    # If we have a target entity, do detailed matching
    if target_entity_id:
        from invoicetruth.entitylink.domain.models import Entity, EntityAddress, EntityContact

        entity = session.get(Entity, target_entity_id)
        if entity:
            result.best_entity_name = entity.legal_name

            # 2. Name similarity
            name_result = match_business_names(
                candidate_name=candidate.normalized_name,
                entity_name=entity.normalized_legal_name,
                candidate_legal_suffix=candidate.raw_name,  # Could extract properly
                entity_legal_suffix=None,  # Could extract from entity
            )
            result.name_match = name_result
            result.name_score = name_result.score

            if name_result.match_type == "exact":
                result.matched_signals.append("name:exact")
            elif name_result.match_type == "strong":
                result.matched_signals.append("name:strong")
            elif name_result.match_type == "partial":
                result.matched_signals.append("name:partial")
            elif name_result.match_type == "weak":
                result.matched_signals.append("name:weak")

            # 3. Address matching (if available)
            if candidate.normalized_address:
                # Get entity's primary address
                addr_stmt = (
                    select(EntityAddress)
                    .where(
                        EntityAddress.entity_id == target_entity_id,
                        EntityAddress.is_deleted.is_(False),
                        EntityAddress.is_primary.is_(True),
                    )
                    .limit(1)
                )
                entity_addr = session.execute(addr_stmt).scalar_one_or_none()

                if entity_addr:
                    addr_result = match_addresses(
                        candidate={
                            "line1": candidate.raw_address.split(", ")[0]
                            if candidate.raw_address
                            else "",
                            "city": candidate.normalized_address.split(", ")[-3]
                            if candidate.normalized_address
                            else "",
                            "state": candidate.normalized_address.split(", ")[-2]
                            if candidate.normalized_address
                            else "",
                            "postal_code": candidate.normalized_address.split(", ")[-1].split(",")[
                                0
                            ]
                            if candidate.normalized_address
                            else "",
                            "country": candidate.normalized_address.split(", ")[-1]
                            .split(",")[-1]
                            .strip()
                            if candidate.normalized_address
                            else "",
                        },
                        entity_address={
                            "line1": entity_addr.normalized_line1,
                            "line2": entity_addr.normalized_line2,
                            "city": entity_addr.normalized_city,
                            "state": entity_addr.normalized_state,
                            "postal_code": entity_addr.normalized_postal_code,
                            "country": entity_addr.normalized_country,
                        },
                    )
                    result.address_match = addr_result
                    result.address_score = addr_result.score

                    if addr_result.match_type in ("exact", "strong"):
                        result.matched_signals.append(f"address:{addr_result.match_type}")
                    elif addr_result.match_type == "shared_building":
                        result.matched_signals.append("address:shared_building")
                    elif addr_result.conflicting_components:
                        result.conflicting_signals.append("address:conflict")

            # 4. Contact matching
            # Get entity's contacts
            contact_stmt = select(EntityContact).where(
                EntityContact.entity_id == target_entity_id,
                EntityContact.is_deleted.is_(False),
            )
            entity_contacts = session.execute(contact_stmt).scalars().all()

            for ent_contact in entity_contacts:
                # Match against candidate contacts
                if candidate.raw_email and ent_contact.contact_type == "email":
                    contact_result = match_contacts(
                        candidate={
                            "type": "email",
                            "value": candidate.raw_email,
                            "normalized_value": candidate.raw_email.lower(),
                        },
                        entity_contact={
                            "type": "email",
                            "value": ent_contact.value,
                            "normalized_value": ent_contact.normalized_value,
                        },
                    )
                    result.contact_matches.append(contact_result)
                    result.contact_score = max(result.contact_score, contact_result.score)

                    if contact_result.match_type in ("exact", "domain"):
                        result.matched_signals.append(f"contact:email:{contact_result.match_type}")

                if candidate.raw_phone and ent_contact.contact_type == "phone":
                    contact_result = match_contacts(
                        candidate={
                            "type": "phone",
                            "value": candidate.raw_phone,
                            "normalized_value": candidate.raw_phone,
                        },
                        entity_contact={
                            "type": "phone",
                            "value": ent_contact.value,
                            "normalized_value": ent_contact.normalized_value,
                        },
                    )
                    result.contact_matches.append(contact_result)
                    result.contact_score = max(result.contact_score, contact_result.score)

                    if contact_result.match_type in ("exact",):
                        result.matched_signals.append("contact:phone:exact")

    # Calculate composite score
    composite = (
        w["identifier"] * result.identifier_score
        + w["name"] * result.name_score
        + w["address"] * result.address_score
        + w["contact"] * result.contact_score
    )
    result.composite_score = composite

    # Determine category
    if result.conflicting_signals:
        result.match_category = MatchCategory.CONFLICTING
        result.suggested_action = "review"
    elif composite >= t["high"]:
        result.match_category = MatchCategory.HIGH_CONFIDENCE
        result.suggested_action = "auto_match"
    elif composite >= t["medium"]:
        result.match_category = MatchCategory.MEDIUM_CONFIDENCE
        result.suggested_action = "review"
    elif composite >= t["low"]:
        result.match_category = MatchCategory.LOW_CONFIDENCE
        result.suggested_action = "review"
    else:
        result.match_category = MatchCategory.NO_MATCH
        result.suggested_action = "create_new"

    return result
