"""EvidenceVault Exports API routes."""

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
from invoicetruth.evidencevault.schemas.exports import (
    EvidenceExportCreate,
    EvidenceExportItemResponse,
    EvidenceExportResponse,
    EvidenceExportVerifyResponse,
)
from invoicetruth.evidencevault.service.exports import ExportService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-exports"])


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


@router.post("", response_model=EvidenceExportResponse, status_code=201)
def create_export(
    request: Request,
    data: EvidenceExportCreate,
    db: Session = Depends(get_session),
) -> EvidenceExportResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")
    _verify_csrf(request, db, context, get_settings())

    service = ExportService(db)
    export = service.create_export(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        name=data.name,
        description=data.description,
        export_type=data.export_type,
        scope_definition=data.scope_definition,
    )
    return EvidenceExportResponse.model_validate(export)


@router.get("", response_model=list[EvidenceExportResponse])
def list_exports(
    request: Request,
    status_filter: str | None = None,
    export_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    exports = service.list_exports(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        status=status_filter,
        export_type=export_type,
        limit=limit,
        offset=offset,
    )
    return [EvidenceExportResponse.model_validate(e) for e in exports]


@router.get("/my", response_model=list[EvidenceExportResponse])
def get_my_exports(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[EvidenceExportResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    exports = service.get_my_exports(organization_id, UUID(context.user_id), limit, offset)
    return [EvidenceExportResponse.model_validate(e) for e in exports]


@router.get("/{export_id}", response_model=EvidenceExportResponse)
def get_export(
    request: Request,
    export_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceExportResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    export = service.get_export(organization_id, export_id, UUID(context.user_id))
    return EvidenceExportResponse.model_validate(export)


@router.post("/{export_id}/generate", response_model=EvidenceExportResponse)
def generate_export(
    request: Request,
    export_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceExportResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")
    _verify_csrf(request, db, context, get_settings())

    service = ExportService(db)
    export = service.generate_export(export_id, UUID(context.user_id))
    return EvidenceExportResponse.model_validate(export)


@router.get("/{export_id}/download")
def download_export(
    request: Request,
    export_id: UUID,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    storage_key, storage_bucket, file_size = service.download_export(
        organization_id, export_id, UUID(context.user_id)
    )
    return {
        "storage_key": storage_key,
        "storage_bucket": storage_bucket,
        "file_size_bytes": file_size,
    }


@router.post("/{export_id}/verify", response_model=EvidenceExportVerifyResponse)
def verify_export(
    request: Request,
    export_id: UUID,
    db: Session = Depends(get_session),
) -> EvidenceExportVerifyResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    result = service.verify_export(organization_id, export_id, UUID(context.user_id))
    return EvidenceExportVerifyResponse(**result)


@router.get("/{export_id}/items", response_model=list[EvidenceExportItemResponse])
def list_export_items(
    request: Request,
    export_id: UUID,
    db: Session = Depends(get_session),
) -> list:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.export")

    service = ExportService(db)
    items = service.list_export_items(organization_id, export_id, UUID(context.user_id))
    return [EvidenceExportItemResponse.model_validate(i) for i in items]
