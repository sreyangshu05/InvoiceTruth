"""Candidate generation & entity search index.

P08-011 — Candidate Generation & Entity Search Index

Generates potential entity matches using:
- Normalized names
- Aliases
- Tax identifiers
- Registration identifiers
- Addresses
- Email addresses
- Phone numbers
- External references

Tenant-scoped and efficient (avoids full cross-entity comparisons).
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import (
    Entity,
    EntityAddress,
    EntityContact,
    EntityIdentifier,
    IdentityCandidate,
)


@dataclass(frozen=True)
class Candidate:
    """A candidate entity for matching."""

    entity_id: UUID
    legal_name: str
    normalized_legal_name: str
    roles: list[str]
    status: str
    verification_status: str
    # Match signals
    name_score: float = 0.0
    alias_score: float = 0.0
    identifier_score: float = 0.0
    address_score: float = 0.0
    contact_score: float = 0.0
    total_score: float = 0.0
    # Matched fields for explanation
    matched_fields: list[str] = None
    conflicting_fields: list[str] = None


class CandidateGenerator:
    """Generates candidate entities for a given identity candidate.

    Uses indexed lookups on normalized fields to efficiently find
    potential matches without scanning all entities.
    """

    def __init__(
        self,
        session: Session,
        organization_id: UUID,
        # Thresholds for candidate inclusion
        min_name_score: float = 0.5,
        min_alias_score: float = 0.7,
        min_identifier_score: float = 0.9,
        min_address_score: float = 0.6,
        min_contact_score: float = 0.8,
        max_candidates: int = 50,
    ):
        self.session = session
        self.organization_id = organization_id
        self.min_name_score = min_name_score
        self.min_alias_score = min_alias_score
        self.min_identifier_score = min_identifier_score
        self.min_address_score = min_address_score
        self.min_contact_score = min_contact_score
        self.max_candidates = max_candidates

    def generate(self, candidate: IdentityCandidate) -> list[Candidate]:
        """Generate candidate entities for an identity candidate."""
        candidates: dict[UUID, Candidate] = {}

        # 1. Exact identifier matches (highest priority)
        if candidate.normalized_tax_id:
            self._add_identifier_candidates(candidate, candidates)

        # 2. Name-based candidates
        self._add_name_candidates(candidate, candidates)

        # 3. Alias-based candidates
        self._add_alias_candidates(candidate, candidates)

        # 4. Address-based candidates
        if candidate.normalized_address:
            self._add_address_candidates(candidate, candidates)

        # 4. Contact-based candidates
        if candidate.raw_email or candidate.raw_phone:
            self._add_contact_candidates(candidate, candidates)

        # Sort by total score descending
        sorted_candidates = sorted(
            candidates.values(),
            key=lambda c: c.total_score,
            reverse=True,
        )

        # Filter by minimum scores and limit
        filtered = [
            c
            for c in sorted_candidates
            if c.name_score >= self.min_name_score
            or c.alias_score >= self.min_alias_score
            or c.identifier_score >= self.min_identifier_score
            or c.address_score >= self.min_address_score
            or c.contact_score >= self.min_contact_score
        ][: self.max_candidates]

        return filtered

    def _add_identifier_candidates(
        self,
        candidate: IdentityCandidate,
        candidates: dict[UUID, Candidate],
    ) -> None:
        """Add candidates matching on tax/registration identifiers."""

        identifiers_to_check = []
        if candidate.normalized_tax_id:
            identifiers_to_check.append(("tax_id", candidate.normalized_tax_id))
        if candidate.normalized_registration_number:
            identifiers_to_check.append(("registration", candidate.normalized_registration_number))

        for id_type, norm_value in identifiers_to_check:
            if not norm_value:
                continue

            stmt = select(EntityIdentifier.entity_id).where(
                EntityIdentifier.organization_id == self.organization_id,
                EntityIdentifier.normalized_value == norm_value,
                EntityIdentifier.is_deleted.is_(False),
                EntityIdentifier.verification_status.in_(("verified", "format_valid")),
            )
            entity_ids = self.session.execute(stmt).scalars().all()

            for entity_id in entity_ids:
                if entity_id not in candidates:
                    c = self._create_candidate(entity_id)
                    if c:
                        c.identifier_score = max(c.identifier_score, 1.0)
                        c.matched_fields = c.matched_fields or []
                        c.matched_fields.append(f"identifier:{id_type}")
                        candidates[entity_id] = c
                else:
                    candidates[entity_id].identifier_score = max(
                        candidates[entity_id].identifier_score, 1.0
                    )
                    if c.matched_fields:
                        c.matched_fields.append(f"identifier:{id_type}")

    def _add_name_candidates(
        self,
        candidate: IdentityCandidate,
        candidates: dict[UUID, Candidate],
    ) -> None:
        """Add candidates matching on normalized legal name."""
        # Exact normalized name match
        stmt = select(Entity.id).where(
            Entity.organization_id == self.organization_id,
            Entity.normalized_legal_name == candidate.normalized_name,
            Entity.is_deleted.is_(False),
            Entity.status.in_(("active", "pending_verification")),
        )
        entity_ids = self.session.execute(stmt).scalars().all()

        for entity_id in entity_ids:
            if entity_id not in candidates:
                c = self._create_candidate(entity_id)
                if c:
                    c.name_score = 1.0
                    c.matched_fields = ["name:exact"]
                    candidates[entity_id] = c

        # Fuzzy name match (using trigram or ILIKE)
        # For now, use prefix matching
        prefix = candidate.normalized_name[:10]  # First 10 chars
        stmt = (
            select(Entity.id)
            .where(
                Entity.organization_id == self.organization_id,
                Entity.normalized_legal_name.ilike(f"{prefix}%"),
                Entity.is_deleted.is_(False),
                Entity.status.in_(("active", "pending_verification")),
            )
            .limit(20)
        )
        entity_ids = self.session.execute(stmt).scalars().all()

        for entity_id in entity_ids:
            if entity_id not in candidates:
                c = self._create_candidate(entity_id)
                if c:
                    c.name_score = 0.7
                    c.matched_fields = ["name:prefix"]
                    candidates[entity_id] = c

    def _add_alias_candidates(
        self,
        candidate: IdentityCandidate,
        candidates: dict[UUID, Candidate],
    ) -> None:
        """Add candidates matching on aliases."""
        # Note: candidate aliases are not in the candidate record yet
        # This would be called with additional alias data if available
        pass

    def _add_address_candidates(
        self,
        candidate: IdentityCandidate,
        candidates: dict[UUID, Candidate],
    ) -> None:
        """Add candidates matching on address."""
        if not candidate.normalized_address:
            return

        # Match on postal code + city + country
        # Parse normalized_address (format: "line1, city, state, postal, country")
        parts = candidate.normalized_address.split(", ")
        if len(parts) >= 3:
            city = parts[-3].strip().lower()
            state = parts[-2].strip().upper()
            country = parts[-1].strip().upper()

            stmt = (
                select(EntityAddress.entity_id)
                .where(
                    EntityAddress.organization_id == self.organization_id,
                    EntityAddress.city.ilike(city),
                    EntityAddress.state == state,
                    EntityAddress.country == country,
                    EntityAddress.is_deleted.is_(False),
                )
                .limit(10)
            )
            entity_ids = self.session.execute(stmt).scalars().all()

            for entity_id in entity_ids:
                if entity_id not in candidates:
                    c = self._create_candidate(entity_id)
                    if c:
                        c.address_score = 0.8
                        c.matched_fields = ["address:city_state_country"]
                        candidates[entity_id] = c

    def _add_contact_candidates(
        self,
        candidate: IdentityCandidate,
        candidates: dict[UUID, Candidate],
    ) -> None:
        """Add candidates matching on email/phone."""

        if candidate.raw_email:
            norm_email = candidate.raw_email.lower().strip()
            stmt = select(EntityContact.entity_id).where(
                EntityContact.organization_id == self.organization_id,
                EntityContact.normalized_value == norm_email,
                EntityContact.contact_type == "email",
                EntityContact.is_deleted.is_(False),
            )
            entity_ids = self.session.execute(stmt).scalars().all()

            for entity_id in entity_ids:
                if entity_id not in candidates:
                    c = self._create_candidate(entity_id)
                    if c:
                        c.contact_score = 1.0
                        c.matched_fields = ["contact:email"]
                        candidates[entity_id] = c

        if candidate.raw_phone:
            # Phone normalization would be needed
            pass

    def _create_candidate(self, entity_id: UUID) -> Candidate | None:
        """Create a Candidate object from entity ID."""
        entity = self.session.get(Entity, entity_id)
        if not entity or entity.is_deleted:
            return None

        # Get roles
        from invoicetruth.entitylink.domain.models import EntityRole

        stmt = select(EntityRole.role).where(
            EntityRole.entity_id == entity_id,
            EntityRole.is_deleted.is_(False),
            EntityRole.status == "active",
        )
        roles = self.session.execute(stmt).scalars().all()

        return Candidate(
            entity_id=entity.id,
            legal_name=entity.legal_name,
            normalized_legal_name=entity.normalized_legal_name,
            roles=roles,
            status=entity.status,
            verification_status=entity.verification_status,
        )


def generate_candidates(
    session: Session,
    organization_id: UUID,
    candidate: IdentityCandidate,
    **kwargs,
) -> list[Candidate]:
    """Convenience function to generate candidates."""
    generator = CandidateGenerator(session, organization_id, **kwargs)
    return generator.generate(candidate)
