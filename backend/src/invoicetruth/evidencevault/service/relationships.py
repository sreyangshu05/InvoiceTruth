"""EvidenceVault Relationship service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import EvidenceRelationship
from invoicetruth.evidencevault.engine.provenance import ProvenanceEngine
from invoicetruth.evidencevault.repository.relationships import EvidenceRelationshipRepository


class RelationshipService:
    """Service for evidence relationship management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = EvidenceRelationshipRepository(session)
        self._auth = AuthorizationService(session)
        self._provenance_engine = ProvenanceEngine(session)

    def create_relationship(
        self,
        organization_id: UUID,
        user_id: UUID,
        source_evidence_id: UUID,
        target_evidence_id: UUID,
        relationship_type: str,
        metadata: dict | None = None,
        confidence: float | None = None,
    ) -> EvidenceRelationship:
        # Check permissions
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create evidence relationships",
            )

        # Check for existing relationship
        existing = self._repo.get_by_source_target(
            organization_id, source_evidence_id, target_evidence_id, relationship_type
        )
        if existing:
            raise AppError(
                status=409,
                code="relationship_exists",
                title="Relationship already exists",
                detail="This relationship already exists",
            )

        relationship = EvidenceRelationship(
            organization_id=organization_id,
            source_evidence_id=source_evidence_id,
            target_evidence_id=target_evidence_id,
            relationship_type=relationship_type,
            metadata=metadata,
            confidence=confidence,
            created_by_user_id=user_id,
        )
        return self._repo.create(relationship)

    def get_relationship(
        self,
        organization_id: UUID,
        relationship_id: UUID,
        user_id: UUID,
    ) -> EvidenceRelationship:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence relationships",
            )

        rel = self._repo.get_by_id(relationship_id)
        if not rel or rel.organization_id != organization_id:
            raise AppError(
                status=404,
                code="relationship_not_found",
                title="Relationship not found",
                detail="Evidence relationship not found",
            )
        return rel

    def list_relationships(
        self,
        organization_id: UUID,
        user_id: UUID,
        source_evidence_id: UUID | None = None,
        target_evidence_id: UUID | None = None,
        relationship_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence relationships",
            )

        if source_evidence_id:
            return self._repo.list_outgoing(organization_id, source_evidence_id, relationship_type)
        elif target_evidence_id:
            return self._repo.list_incoming(organization_id, target_evidence_id, relationship_type)
        else:
            return self._repo.list_by_organization(
                organization_id, relationship_type, limit, offset
            )

    def get_provenance_chain(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        user_id: UUID,
        direction: str = "both",
        max_depth: int = 10,
    ) -> list[dict]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence provenance",
            )

        return self._provenance_engine.get_provenance_chain(
            organization_id, evidence_record_id, direction, max_depth
        )

    def delete_relationship(
        self,
        organization_id: UUID,
        relationship_id: UUID,
        user_id: UUID,
    ) -> None:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete evidence relationships",
            )

        rel = self._repo.get_by_id(relationship_id)
        if not rel or rel.organization_id != organization_id:
            raise AppError(
                status=404,
                code="relationship_not_found",
                title="Relationship not found",
                detail="Evidence relationship not found",
            )

        self._repo.delete(rel)

    def get_related_evidence(
        self,
        organization_id: UUID,
        evidence_record_id: UUID,
        user_id: UUID,
    ) -> list[dict]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read evidence relationships",
            )

        return self._repo.get_related_evidence(organization_id, evidence_record_id, "both")
