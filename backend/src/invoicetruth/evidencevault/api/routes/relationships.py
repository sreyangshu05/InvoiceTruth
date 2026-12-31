"""EvidenceVault Relationships API routes."""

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
from invoicetruth.evidencevault.schemas.relationships import (
    EvidenceRelationshipCreate,
    EvidenceRelationshipResponse,
)
from invoicetruth.evidencevault.service.relationships import RelationshipService
from invoicetruth.identity.tenant_context import TenantContextError

router = APIRouter(tags=["evidencevault-relationships"])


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


@router.post("", response_model=EvidenceRelationshipResponse, status_code=status.HTTP_201_CREATED)
def create_relationship(
    request: Request,
    data: EvidenceRelationshipCreate,
    db: Session = Depends(get_session),
) -> EvidenceRelationshipResponse:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = RelationshipService(db)
    relationship = service.create_relationship(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        source_evidence_id=data.source_evidence_id,
        target_evidence_id=data.target_evidence_id,
        relationship_type=data.relationship_type,
        metadata=data.metadata,
        confidence=data.confidence,
    )
    return EvidenceRelationshipResponse.model_validate(relationship)


@router.get("", response_model=list[EvidenceRelationshipResponse])
def list_relationships(
    request: Request,
    source_evidence_id: UUID | None = None,
    target_evidence_id: UUID | None = None,
    relationship_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_session),
) -> list[EvidenceRelationshipResponse]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RelationshipService(db)
    relationships = service.list_relationships(
        organization_id=organization_id,
        user_id=UUID(context.user_id),
        source_evidence_id=source_evidence_id,
        target_evidence_id=target_evidence_id,
        relationship_type=relationship_type,
        limit=limit,
        offset=offset,
    )
    return [EvidenceRelationshipResponse.model_validate(r) for r in relationships]


@router.get("/provenance/{evidence_record_id}")
def get_provenance_chain(
    request: Request,
    evidence_record_id: UUID,
    direction: str = "both",
    max_depth: int = 10,
    db: Session = Depends(get_session),
) -> list[dict]:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.read")

    service = RelationshipService(db)
    chain = service.get_provenance_chain(
        organization_id=organization_id,
        evidence_record_id=evidence_record_id,
        user_id=UUID(context.user_id),
        direction=direction,
        max_depth=max_depth,
    )
    return chain


@router.delete("/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_relationship(
    request: Request,
    relationship_id: UUID,
    db: Session = Depends(get_session),
) -> None:
    context, tenant, organization_id = _authorized_context(request, db, "evidence.manage")
    _verify_csrf(request, db, context, get_settings())

    service = RelationshipService(db)
    service.delete_relationship(
        organization_id=organization_id,
        relationship_id=relationship_id,
        user_id=UUID(context.user_id),
    )
