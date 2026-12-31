"""EvidenceVault Versions API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.evidencevault.schemas.records import (
    EvidenceVersionResponse,
)
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-versions"])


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


@router.get("/{record_id}", response_model=list[EvidenceVersionResponse])
def list_versions(
    request: Request,
    record_id: UUID,
    db: Session = Depends(get_session),
) -> list[EvidenceVersionResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    from invoicetruth.evidencevault.repository.records import EvidenceVersionRepository

    repo = EvidenceVersionRepository(db)
    versions = repo.list_versions(record_id)
    return [EvidenceVersionResponse.model_validate(v) for v in versions]


@router.get("/{record_id}/{version_number}", response_model=EvidenceVersionResponse)
def get_version(
    request: Request,
    record_id: UUID,
    version_number: int,
    db: Session = Depends(get_session),
) -> EvidenceVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    from invoicetruth.evidencevault.repository.records import EvidenceVersionRepository

    repo = EvidenceVersionRepository(db)
    version = repo.get_by_record_and_number(record_id, version_number)
    if not version:
        raise AppError(
            status=404,
            code="version_not_found",
            title="Version not found",
            detail="Evidence version not found",
        )
    return EvidenceVersionResponse.model_validate(version)
