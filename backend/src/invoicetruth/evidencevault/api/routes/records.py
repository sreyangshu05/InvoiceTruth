"""EvidenceVault Records API routes."""

from __future__ import annotations

from typing import Any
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
    EvidenceRecordCreate,
    EvidenceRecordResponse,
    EvidenceRecordUpdate,
    EvidenceReferenceCreate,
    EvidenceReferenceResponse,
    EvidenceVersionCreate,
    EvidenceVersionResponse,
)
from invoicetruth.evidencevault.service.records import RecordService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-records"])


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


@router.post("", response_model=EvidenceRecordResponse, status_code=status.HTTP_201_CREATED)
def create_record(
    request: Request,
    data: EvidenceRecordCreate,
    db: Session = Depends(get_session),
) -> EvidenceRecordResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.register")
    _verify_csrf(request, db, context, get_settings())

    service = RecordService(db)
    record = service.register_evidence(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        source_module=data.source_module,
        source_entity_type=data.source_entity_type,
        source_entity_id=data.source_entity_id,
        document_id=data.document_id,
        evidence_type=data.evidence_type,
        category=data.category,
        title=data.title,
        description=data.description,
        financial_period=data.financial_period,
        related_transaction_id=data.related_transaction_id,
        related_entity_type=data.related_entity_type,
        related_entity_id=data.related_entity_id,
    )
    return EvidenceRecordResponse.model_validate(record)


@router.get("", response_model=list[EvidenceRecordResponse])
def list_records(
    request: Request,
    status: str | None = None,
    category: str | None = None,
    source_module: str | None = None,
    evidence_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[EvidenceRecordResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RecordService(db)
    records = service.list_records(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status,
        category=category,
        source_module=source_module,
        evidence_type=evidence_type,
        limit=limit,
        offset=offset,
    )
    return [EvidenceRecordResponse.model_validate(r) for r in records]


@router.get("/{record_id}", response_model=EvidenceRecordResponse)
def get_record(
    request: Request,
    record_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceRecordResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RecordService(db)
    record = service.get_record(organization_id, record_id, UUID(context.user_id))
    return EvidenceRecordResponse.model_validate(record)


@router.patch("/{record_id}", response_model=EvidenceRecordResponse)
def update_record(
    request: Request,
    record_id: UUID,
    data: EvidenceRecordUpdate,
    db: Session = Depends(get_session),
) -> EvidenceRecordResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = RecordService(db)
    record = service.update_record(
        organization_id=organization_id,
        record_id=record_id,
        user_id=UUID(context.user_id),
        title=data.title,
        description=data.description,
        category=data.category,
        status=data.status,
    )
    return EvidenceRecordResponse.model_validate(record)


@router.post(
    "/{record_id}/versions",
    response_model=EvidenceVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_version(
    request: Request,
    record_id: UUID,
    data: EvidenceVersionCreate,
    db: Session = Depends(get_session),
) -> EvidenceVersionResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = RecordService(db)
    version = service.create_version(
        record_id=record_id,
        user_id=UUID(context.user_id),
        document_id=data.document_id,
        version_type=data.version_type,
        change_summary=data.change_summary,
        change_reason=data.change_reason,
    )
    return EvidenceVersionResponse.model_validate(version)


@router.post(
    "/{record_id}/references",
    response_model=EvidenceReferenceResponse,
    status_code=status.HTTP_201_CREATED,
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


@router.get("/{record_id}/provenance")
def get_provenance(
    request: Request,
    record_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RecordService(db)
    provenance = service.get_provenance(organization_id, record_id, UUID(context.user_id))
    return provenance


@router.get("/{record_id}/trace")
def trace_to_source(
    request: Request,
    record_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RecordService(db)
    trace = service.trace_field_to_source(organization_id, record_id, UUID(context.user_id))
    return trace
