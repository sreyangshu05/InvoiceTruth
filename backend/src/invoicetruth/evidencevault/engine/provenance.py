"""EvidenceVault Provenance Engine.

Manages evidence provenance graph and chain-of-custody tracking.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.evidencevault.domain.models import (
    EvidenceDerivative,
    EvidenceRecord,
    EvidenceRelationship,
    EvidenceVersion,
)
from invoicetruth.evidencevault.repository.records import (
    EvidenceDerivativeRepository,
    EvidenceRecordRepository,
    EvidenceVersionRepository,
)
from invoicetruth.evidencevault.repository.relationships import EvidenceRelationshipRepository


class ProvenanceEngine:
    """Manages evidence provenance graph and chain-of-custody."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._record_repo = EvidenceRecordRepository(session)
        self._version_repo = EvidenceVersionRepository(session)
        self._derivative_repo = EvidenceDerivativeRepository(session)
        self._relationship_repo = EvidenceRelationshipRepository(session)

    # --- Evidence Registration ---

    def register_evidence(
        self,
        organization_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
        document_id: UUID | None,
        evidence_type: str,
        category: str,
        registered_by_user_id: UUID,
        title: str | None = None,
        description: str | None = None,
        financial_period: str | None = None,
        related_transaction_id: UUID | None = None,
        related_entity_type: str | None = None,
        related_entity_id: UUID | None = None,
    ) -> EvidenceRecord:
        """Register new evidence in the central registry."""
        # Check for existing record
        existing = self._record_repo.get_by_source(
            organization_id, source_module, source_entity_type, source_entity_id
        )
        if existing:
            return existing

        record = EvidenceRecord(
            organization_id=organization_id,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=source_entity_id,
            document_id=document_id,
            evidence_type=evidence_type,
            category=category,
            title=title,
            description=description,
            financial_period=financial_period,
            related_transaction_id=related_transaction_id,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            registered_by_user_id=registered_by_user_id,
        )
        return self._record_repo.create(record)

    def add_reference(
        self,
        evidence_record_id: UUID,
        source_module: str,
        source_entity_type: str,
        source_entity_id: UUID,
        reference_key: str,
        created_by_user_id: UUID,
        reference_metadata: dict | None = None,
    ) -> None:
        """Add an additional reference from a source module."""
        from invoicetruth.evidencevault.domain.models import EvidenceReference

        EvidenceReference(
            evidence_record_id=evidence_record_id,
            source_module=source_module,
            source_entity_type=source_entity_type,
            source_entity_id=source_entity_id,
            reference_key=reference_key,
            reference_metadata=reference_metadata,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(EvidenceReference)
        self._session.flush()

    # --- Version Management ---

    def create_version(
        self,
        evidence_record_id: UUID,
        document_id: UUID,
        checksum_sha256: str,
        registered_by_user_id: UUID,
        version_type: str = "revised",
        parent_version_id: UUID | None = None,
        change_summary: str | None = None,
        change_reason: str | None = None,
        file_size_bytes: int | None = None,
        mime_type: str | None = None,
    ) -> None:
        """Create a new version of evidence."""
        from invoicetruth.evidencevault.repository.records import EvidenceVersionRepository

        EvidenceVersionRepository(self._session)
        record = self._session.get(EvidenceRecord, evidence_record_id)

        version_number = record.current_version_number + 1

        EvidenceVersion(
            evidence_record_id=evidence_record_id,
            version_number=version_number,
            version_type=version_type,
            document_id=document_id,
            parent_version_id=parent_version_id,
            checksum_sha256=checksum_sha256,
            change_summary=change_summary,
            change_reason=change_reason,
            file_size_bytes=file_size_bytes,
            mime_type=mime_type,
            registered_by_user_id=registered_by_user_id,
        )

        # Update record's current version
        self._session.query(EvidenceRecord).filter(EvidenceRecord.id == evidence_record_id).update(
            {
                EvidenceRecord.current_version_number: EvidenceRecord.current_version_number + 1,
                EvidenceRecord.updated_at: datetime.utcnow(),
            }
        )

        self._session.add(EvidenceVersion)
        self._session.flush()

    def create_derivative(
        self,
        evidence_record_id: UUID,
        parent_version_id: UUID,
        derivative_type: str,
        document_id: UUID,
        transformation_metadata: dict | None,
        checksum_sha256: str,
        created_by_user_id: UUID,
    ) -> EvidenceDerivative:
        """Create an evidence derivative."""
        from invoicetruth.evidencevault.domain.models import EvidenceDerivative

        derivative = EvidenceDerivative(
            evidence_record_id=evidence_record_id,
            parent_version_id=parent_version_id,
            derivative_type=derivative_type,
            document_id=document_id,
            transformation_metadata=transformation_metadata,
            checksum_sha256=checksum_sha256,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(derivative)
        self._session.flush()
        return derivative

    # --- Relationship Management ---

    def create_relationship(
        self,
        organization_id: UUID,
        source_evidence_id: UUID,
        target_evidence_id: UUID,
        relationship_type: str,
        created_by_user_id: UUID,
        relationship_metadata: dict | None = None,
        confidence: float | None = None,
    ) -> None:
        """Create a relationship between evidence records."""
        # Check for existing relationship
        existing = self._relationship_repo.get_by_source_target(
            organization_id, source_evidence_id, target_evidence_id, relationship_type
        )
        if existing:
            return  # Already exists

        relationship = EvidenceRelationship(
            organization_id=organization_id,
            source_evidence_id=source_evidence_id,
            target_evidence_id=target_evidence_id,
            relationship_type=relationship_type,
            relationship_metadata=relationship_metadata,
            confidence=confidence,
            created_by_user_id=created_by_user_id,
        )
        self._session.add(relationship)
        self._session.flush()

    def get_provenance_chain(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        direction: str = "upstream",  # "upstream", "downstream", "both"
        max_depth: int = 10,
    ) -> list[dict[str, Any]]:
        """Trace provenance chain upstream or downstream."""
        visited = set()
        results = []

        def traverse(current_id: UUID, depth: int, direction: str):
            if depth > max_depth or current_id in visited:
                return
            visited.add(current_id)

            if direction in ("upstream", "both"):
                incoming = self._relationship_repo.list_incoming(organization_id, current_id, None)
                for rel in incoming:
                    source = self._session.get(EvidenceRecord, rel.source_evidence_id)
                    if source:
                        results.append(
                            {
                                "relationship": {
                                    "type": rel.relationship_type,
                                    "confidence": rel.confidence,
                                    "metadata": rel.metadata,
                                },
                                "evidence": {
                                    "id": str(source.id),
                                    "title": source.title,
                                    "source_module": source.source_module,
                                    "evidence_type": source.evidence_type,
                                    "category": source.category,
                                    "status": source.status,
                                },
                                "direction": "upstream",
                            }
                        )
                        traverse(rel.source_evidence_id, depth + 1, "upstream")

            if direction in ("downstream", "both"):
                outgoing = self._relationship_repo.list_outgoing(organization_id, current_id, None)
                for rel in outgoing:
                    target = self._session.get(EvidenceRecord, rel.target_evidence_id)
                    if target:
                        results.append(
                            {
                                "relationship": {
                                    "type": rel.relationship_type,
                                    "confidence": rel.confidence,
                                    "metadata": rel.metadata,
                                },
                                "evidence": {
                                    "id": str(target.id),
                                    "title": target.title,
                                    "source_module": target.source_module,
                                    "evidence_type": target.evidence_type,
                                    "category": target.category,
                                    "status": target.status,
                                },
                                "direction": "downstream",
                            }
                        )
                        traverse(rel.target_evidence_id, depth + 1, "downstream")

        traverse(evidence_record_id, 0, direction)
        return results

    def get_complete_provenance(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        max_depth: int = 20,
    ) -> dict[str, Any]:
        """Get complete provenance information for evidence."""
        record = self._session.get(EvidenceRecord, evidence_record_id)
        if not record:
            raise ValueError("Evidence record not found")

        # Get all versions
        versions = self._version_repo.list_versions(evidence_record_id)

        # Get all derivatives
        derivatives = self._derivative_repo.list_by_record(evidence_record_id)

        # Get upstream provenance (what this evidence is based on)
        upstream = self.get_provenance_chain(organization_id, evidence_record_id, "upstream")

        # Get downstream provenance (what uses this evidence)
        downstream = self.get_provenance_chain(organization_id, evidence_record_id, "downstream")

        # Get direct relationships
        relationships = self._relationship_repo.get_related_evidence(
            organization_id, evidence_record_id, "both"
        )

        return {
            "evidence_record": {
                "id": str(evidence_record_id),
                "title": record.title,
                "source_module": record.source_module,
                "evidence_type": record.evidence_type,
                "category": record.category,
                "status": record.status,
                "registered_at": record.registered_at.isoformat(),
                "current_version": record.current_version_number,
            },
            "versions": [
                {
                    "version_number": v.version_number,
                    "type": v.version_type,
                    "checksum": v.checksum_sha256,
                    "created_at": v.registered_at.isoformat(),
                    "change_summary": v.change_summary,
                }
                for v in versions
            ],
            "derivatives": [
                {
                    "type": d.derivative_type,
                    "parent_version": d.parent_version_id,
                    "checksum": d.checksum_sha256,
                    "created_at": d.created_at.isoformat(),
                    "metadata": d.transformation_metadata,
                }
                for d in derivatives
            ],
            "upstream_chain": upstream,
            "downstream_chain": downstream,
            "relationships": [
                {
                    "source": str(rel.source_evidence_id),
                    "target": str(rel.target_evidence_id),
                    "type": rel.relationship_type,
                    "confidence": rel.confidence,
                    "metadata": rel.metadata,
                    "is_outgoing": is_outgoing,
                }
                for rel, is_outgoing in relationships
            ],
        }
