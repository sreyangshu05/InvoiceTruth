"""EvidenceVault Verification API routes."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.schemas.verification import (
    VerificationCrossDocumentRequest,
    VerificationHumanRequest,
    VerificationIntegrityRequest,
    VerificationSourceIdentityRequest,
)
from invoicetruth.evidencevault.service.verification import VerificationService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-verification"])


def _authorized_context(request: Request, db: Session, capability: str):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id = UUID(context.organization_id)
    try:
        tenant = _tenant_context(request, db, organization_id)
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return context, tenant, organization_id


def _verify_csrf(request: Request, db: Session, context, settings):
    from invoicetruth.db.models import BrowserSession

    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise AppError(
            status=401,
            code="authentication_required",
            title="Authentication required",
            detail="A valid session is required.",
        )
    verify_csrf_request(request, session=record, settings=settings)


@router.post("/integrity", response_model=dict[str, Any])
def verify_integrity(
    request: Request,
    data: VerificationIntegrityRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.verify")

    service = VerificationService(db)
    return service.verify_integrity(
        organization_id, UUID(context.user_id), data.evidence_version_id
    )


@router.post("/source-identity", response_model=dict[str, Any])
def verify_source_identity(
    request: Request,
    data: VerificationSourceIdentityRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.verify")

    service = VerificationService(db)
    return service.verify_source_identity(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_version_id=data.evidence_version_id,
        expected_source_module=data.expected_source_module,
        expected_source_entity_type=data.expected_source_entity_type,
        expected_source_entity_id=data.expected_source_entity_id,
    )


@router.post("/cross-document", response_model=dict[str, Any])
def verify_cross_document(
    request: Request,
    data: VerificationCrossDocumentRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.verify")

    service = VerificationService(db)
    return service.verify_cross_document_consistency(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_version_id=data.evidence_version_id,
        related_version_ids=data.related_version_ids,
    )


@router.post("/human", response_model=dict[str, Any])
def record_human_verification(
    request: Request,
    data: VerificationHumanRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.verify")

    service = VerificationService(db)
    return service.record_human_verification(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_version_id=data.evidence_version_id,
        notes=data.notes,
    )


@router.get("/status/{evidence_record_id}", response_model=dict[str, Any])
def get_verification_status(
    request: Request,
    evidence_record_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = VerificationService(db)
    return service.get_verification_status(
        organization_id, UUID(context.user_id), evidence_record_id
    )


@router.get("", response_model=list[dict])
def list_verifications(
    request: Request,
    evidence_record_id: UUID | None = None,
    verification_type: str | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = VerificationService(db)
    return service.list_verifications(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        evidence_record_id=evidence_record_id,
        verification_type=verification_type,
        status=status_filter,
        limit=limit,
        offset=offset,
    )


@router.post("/batch", response_model=dict[str, Any])
def run_batch_verification(
    request: Request,
    verification_type: str,
    evidence_category: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.verify")

    service = VerificationService(db)
    return service.run_batch_verification(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        verification_type=verification_type,
        evidence_category=evidence_category,
        limit=limit,
    )
