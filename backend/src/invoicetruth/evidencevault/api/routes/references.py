"""EvidenceVault References API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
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
from invoicetruth.evidencevault.schemas.records import (
    EvidenceReferenceCreate,
    EvidenceReferenceResponse,
)
from invoicetruth.evidencevault.service.records import RecordService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-references"])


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


@router.post(
    "/{record_id}", response_model=EvidenceReferenceResponse, status_code=status.HTTP_201_CREATED
)
def add_reference(
    request: Request,
    record_id: UUID,
    data: EvidenceReferenceCreate,
    db: Session = Depends(get_session),
) -> EvidenceReferenceResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.register")
    _verify_csrf(request, db, context, get_settings())

    service = RecordService(db)
    reference = service.add_reference(
        record_id=record_id,
        user_id=UUID(context.user_id),
        source_module=data.source_module,
        source_entity_type=data.source_entity_type,
        source_entity_id=data.source_entity_id,
        reference_key=data.reference_key,
        reference_metadata=data.reference_metadata,
    )
    return EvidenceReferenceResponse.model_validate(reference)


@router.get("/{record_id}", response_model=list[EvidenceReferenceResponse])
def list_references(
    request: Request,
    record_id: UUID,
    db: Session = Depends(get_session),
) -> list[EvidenceReferenceResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    from invoicetruth.evidencevault.repository.records import EvidenceReferenceRepository

    repo = EvidenceReferenceRepository(db)
    references = repo.list_by_record(record_id)
    return [EvidenceReferenceResponse.model_validate(r) for r in references]
