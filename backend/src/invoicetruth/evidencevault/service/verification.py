"""EvidenceVault Verification service."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import (
    EvidenceVersion,
)
from invoicetruth.evidencevault.engine.checksum import ChecksumEngine
from invoicetruth.evidencevault.engine.verification import VerificationEngine
from invoicetruth.evidencevault.repository.verification import EvidenceVerificationRepository


class VerificationService:
    """Service for evidence integrity verification."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = EvidenceVerificationRepository(session)
        self._checksum = ChecksumEngine(session)
        self._verification_engine = VerificationEngine(session)
        self._auth = AuthorizationService(session)

    def verify_integrity(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_version_id: UUID,
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.verify",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify evidence integrity",
            )

        evidence_version = self._session.get(EvidenceVersion, evidence_version_id)
        if not evidence_version:
            raise AppError(
                status=404,
                code="version_not_found",
                title="Version not found",
                detail="Evidence version not found",
            )

        # Verify organization
        record = self._session.get(EvidenceVersion, evidence_version_id)
        if record.organization_id != organization_id:
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Organization mismatch",
            )

        # Run verification
        verification = self._verification_engine.verify_integrity(
            evidence_version_id=evidence_version_id,
            organization_id=organization_id,
            verified_by_user_id=user_id,
        )

        return {
            "verification_id": str(verification.id),
            "status": verification.status,
            "verification_type": verification.verification_type,
            "verified_at": verification.verified_at.isoformat()
            if verification.verified_at
            else None,
            "details": verification.details,
        }

    def verify_source_identity(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_version_id: UUID,
        expected_source_module: str,
        expected_source_entity_type: str,
        expected_source_entity_id: UUID,
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.verify",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify evidence source identity",
            )

        verification = self._verification_engine.verify_source_identity(
            organization_id=organization_id,
            evidence_version_id=evidence_version_id,
            expected_source_module=expected_source_module,
            expected_source_entity_type=expected_source_entity_type,
            expected_source_entity_id=expected_source_entity_id,
        )

        return {
            "verification_id": str(verification.id),
            "status": verification.status,
            "verification_type": verification.verification_type,
            "verified_at": verification.verified_at.isoformat()
            if verification.verified_at
            else None,
            "details": verification.details,
        }

    def verify_cross_document_consistency(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_version_id: UUID,
        related_version_ids: list[UUID],
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.verify",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify cross-document consistency",
            )

        verification = self._verification_engine.verify_cross_document_consistency(
            organization_id=organization_id,
            evidence_version_id=evidence_version_id,
            related_version_ids=related_version_ids,
            verified_by_user_id=user_id,
        )

        return {
            "verification_id": str(verification.id),
            "status": verification.status,
            "verification_type": verification.verification_type,
            "verified_at": verification.verified_at.isoformat()
            if verification.verified_at
            else None,
            "details": verification.details,
        }

    def record_human_verification(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_version_id: UUID,
        notes: str | None = None,
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.verify",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot record human verification",
            )

        verification = self._verification_engine.verify_human_verification(
            organization_id=organization_id,
            evidence_version_id=evidence_version_id,
            verified_by_user_id=user_id,
            notes=notes,
        )

        return {
            "verification_id": str(verification.id),
            "status": verification.status,
            "verification_type": verification.verification_type,
            "verified_at": verification.verified_at.isoformat()
            if verification.verified_at
            else None,
            "details": verification.details,
        }

    def get_verification_status(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_record_id: UUID,
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read verification status",
            )

        return self._verification_engine.get_verification_status(
            evidence_record_id=evidence_record_id,
            organization_id=organization_id,
        )

    def list_verifications(
        self,
        organization_id: UUID,
        user_id: UUID,
        evidence_record_id: UUID | None = None,
        verification_type: str | None = None,
        status: str | None = None,
        limit: int = 50,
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
                detail="Cannot list verifications",
            )

        return self._repo.list_by_record(
            organization_id=organization_id,
            evidence_record_id=evidence_record_id or UUID("00000000-0000-0000-0000-000000000000"),
            verification_type=verification_type,
            status=status,
            limit=limit,
            offset=offset,
        )

    def run_batch_verification(
        self,
        organization_id: UUID,
        user_id: UUID,
        verification_type: str,
        evidence_category: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="evidence.verify",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot run batch verification",
            )

        return self._verification_engine.run_batch_verification(
            organization_id=organization_id,
            verification_type=verification_type,
            evidence_category=evidence_category,
            limit=limit,
        )
