"""EvidenceVault Relationship repositories."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import EvidenceRelationship


class EvidenceRelationshipRepository:
    """Repository for evidence relationships (provenance graph)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, relationship: EvidenceRelationship) -> EvidenceRelationship:
        self._session.add(relationship)
        self._session.flush()
        return relationship

    def get_by_id(self, relationship_id: UUID) -> EvidenceRelationship | None:
        return self._session.get(EvidenceRelationship, relationship_id)

    def get_by_source_target(
        self,
        organization_id: UUID,
        source_evidence_id: UUID,
        target_evidence_id: UUID,
        relationship_type: str,
    ) -> EvidenceRelationship | None:
        stmt = select(EvidenceRelationship).where(
            EvidenceRelationship.organization_id == organization_id,
            EvidenceRelationship.source_evidence_id == source_evidence_id,
            EvidenceRelationship.target_evidence_id == target_evidence_id,
            EvidenceRelationship.relationship_type == relationship_type,
        )
        return self._session.scalar(stmt)

    def list_outgoing(
        self,
        organization_id: UUID,
        source_evidence_id: UUID,
        relationship_type: str | None = None,
    ) -> list[EvidenceRelationship]:
        stmt = select(EvidenceRelationship).where(
            EvidenceRelationship.organization_id == organization_id,
            EvidenceRelationship.source_evidence_id == source_evidence_id,
        )
        if relationship_type:
            stmt = stmt.where(EvidenceRelationship.relationship_type == relationship_type)
        return list(self._session.scalars(stmt).all())

    def list_incoming(
        self,
        organization_id: UUID,
        target_evidence_id: UUID,
        relationship_type: str | None = None,
    ) -> list[EvidenceRelationship]:
        stmt = select(EvidenceRelationship).where(
            EvidenceRelationship.organization_id == organization_id,
            EvidenceRelationship.target_evidence_id == target_evidence_id,
        )
        if relationship_type:
            stmt = stmt.where(EvidenceRelationship.relationship_type == relationship_type)
        return list(self._session.scalars(stmt).all())

    def list_by_organization(
        self,
        organization_id: UUID,
        relationship_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EvidenceRelationship]:
        stmt = select(EvidenceRelationship).where(
            EvidenceRelationship.organization_id == organization_id,
        )
        if relationship_type:
            stmt = stmt.where(EvidenceRelationship.relationship_type == relationship_type)
        stmt = stmt.order_by(EvidenceRelationship.created_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(stmt).all())

    def get_related_evidence(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        direction: str = "both",  # "outgoing", "incoming", "both"
        relationship_type: str | None = None,
    ) -> list[tuple[EvidenceRelationship, bool]]:
        """Get related evidence records.

        Returns list of (relationship, is_outgoing) tuples.
        is_outgoing = True means source is the given evidence_record_id.
        """
        results = []

        if direction in ("outgoing", "both"):
            outgoing = self.list_outgoing(organization_id, evidence_record_id)
            for rel in outgoing:
                results.append((rel, True))

        if direction in ("incoming", "both"):
            incoming = self.list_incoming(organization_id, evidence_record_id)
            for rel in incoming:
                results.append((rel, False))

        return results

    def delete(self, relationship: EvidenceRelationship) -> None:
        self._session.delete(relationship)
        self._session.flush()
