"""Entity candidate eligibility & preflight checks.

P08-005 — Document Eligibility, Preflight & Processing Preparation

Checks:
- Document exists and is accessible
- Current user/service is authorized
- Tenant ownership is valid
- Document is available and not deleted
- File type is supported
- File size within limits
- Document not already being processed unnecessarily
- Processing permissions and retention rules satisfied
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.db.models import Document
from invoicetruth.entitylink.domain.models import IdentityCandidate
from invoicetruth.storage.adapter import StorageAdapter


@dataclass(frozen=True)
class EligibilityResult:
    """Result of eligibility check."""

    eligible: bool
    reason: str | None = None
    details: dict[str, Any] | None = None

    @classmethod
    def ok(cls, details: dict[str, Any] | None = None) -> EligibilityResult:
        return cls(eligible=True, details=details)

    @classmethod
    def not_eligible(cls, reason: str, details: dict[str, Any] | None = None) -> EligibilityResult:
        return cls(eligible=False, reason=reason, details=details)


def check_entity_candidate_eligibility(
    session: Session,
    storage: StorageAdapter,
    candidate: IdentityCandidate,
    actor_user_id: UUID,
    force_reprocess: bool = False,
) -> EligibilityResult:
    """Check if an identity candidate is eligible for EntityLink processing.

    Args:
        session: Database session
        storage: Storage adapter
        candidate: Identity candidate to check
        actor_user_id: User initiating processing
        force_reprocess: Whether to force reprocessing

    Returns:
        EligibilityResult with eligibility status and details
    """
    # 1. Document exists and is accessible
    document = session.get(Document, candidate.document_id)
    if not document:
        return EligibilityResult.not_eligible(
            "Document not found",
            {"code": "document_not_found", "document_id": str(candidate.document_id)},
        )

    if document.is_deleted:
        return EligibilityResult.not_eligible(
            "Document has been deleted",
            {"code": "document_deleted", "document_id": str(candidate.document_id)},
        )

    # 2. Tenant ownership
    if document.organization_id != candidate.organization_id:
        return EligibilityResult.not_eligible(
            "Document belongs to different organization",
            {
                "code": "tenant_mismatch",
                "document_org": str(document.organization_id),
                "candidate_org": str(candidate.organization_id),
            },
        )

    # 3. User authorization
    # Check user has document.read capability for this organization
    from invoicetruth.auth.authorization import AuthorizationService

    auth = AuthorizationService(session)
    if not auth.has_capability(
        user_id=actor_user_id,
        organization_id=candidate.organization_id,
        capability="document.read",
    ):
        return EligibilityResult.not_eligible(
            "Actor lacks permission to read documents",
            {"code": "permission_denied", "required_capability": "document.read"},
        )

    # 4. Document availability
    if document.security_scan_status != "clean":
        return EligibilityResult.not_eligible(
            f"Document security scan status is {document.security_scan_status}, must be clean",
            {"code": "scan_not_clean", "scan_status": document.security_scan_status},
        )

    # 5. File type supported
    supported_types = {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/tiff",
    }
    if document.content_type not in supported_types:
        return EligibilityResult.not_eligible(
            f"File type {document.content_type} not supported for entity extraction",
            {"code": "unsupported_format", "content_type": document.content_type},
        )

    # 6. File size within limits
    max_size = 50 * 1024 * 1024  # 50 MB
    if document.file_size_bytes > max_size:
        return EligibilityResult.not_eligible(
            f"File size {document.file_size_bytes} exceeds maximum {max_size}",
            {"code": "file_too_large", "file_size": document.file_size_bytes, "max_size": max_size},
        )

    # 7. Storage reference valid
    try:
        storage.head_object(document.storage_bucket, document.storage_key)
    except Exception as e:
        return EligibilityResult.not_eligible(
            f"Document file not accessible in storage: {e}",
            {"code": "storage_error", "detail": str(e)},
        )

    # 8. Check for existing processing job (idempotency)

    # Check if this candidate already has a match decision
    from sqlalchemy import exists

    from invoicetruth.entitylink.domain.models import MatchCandidate, MatchDecision

    # Check if this exact candidate already has a match decision
    existing_decision = session.execute(
        select(
            exists().where(
                MatchDecision.match_candidate_id.in_(
                    select(MatchCandidate.id).where(
                        MatchCandidate.identity_candidate_id == candidate.id,
                        MatchCandidate.organization_id == candidate.organization_id,
                    )
                )
            )
        )
    ).scalar()

    if existing_decision and not force_reprocess:
        return EligibilityResult.not_eligible(
            "Identity candidate already has a match decision",
            {"code": "already_processed", "candidate_id": str(candidate.id)},
        )

    # All checks passed
    return EligibilityResult.ok(
        {
            "document": {
                "id": str(document.id),
                "filename": document.original_filename,
                "content_type": document.content_type,
                "file_size_bytes": document.file_size_bytes,
                "lifecycle_status": document.lifecycle_status,
                "security_scan_status": document.security_scan_status,
            },
            "extraction_revision": candidate.extraction_revision,
            "candidate_role": candidate.candidate_role,
        }
    )
