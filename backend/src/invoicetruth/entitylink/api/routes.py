"""EntityLink API routes.

P08-028 — EntityLink API, Authorization & Tenant Isolation

Implements API contracts for entity management, matching, and review.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import Settings, get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import BrowserSession, Document
from invoicetruth.db.session import get_session
from invoicetruth.entitylink.domain.models import (
    Entity,
    EntityAddress,
    EntityAlias,
    EntityContact,
    EntityIdentifier,
    EntityRelationship,
    EntityRole,
    IdentityCandidate,
    MatchCandidate,
    MatchDecision,
)
from invoicetruth.entitylink.matching.composite_match import composite_match
from invoicetruth.entitylink.matching.explanation import explain_match
from invoicetruth.entitylink.pipeline.address_contact_management import (
    manage_addresses,
    manage_contacts,
    verify_address,
    verify_contact,
)
from invoicetruth.entitylink.pipeline.alias_management import (
    confirm_alias,
    manage_aliases,
    reject_alias,
)
from invoicetruth.entitylink.pipeline.identifier_management import (
    manage_identifiers,
    verify_identifier,
)
from invoicetruth.entitylink.pipeline.preparation import prepare_entity_processing
from invoicetruth.storage.adapter import create_storage_adapter

router = APIRouter(prefix="/api/v1/entitylink", tags=["entitylink"])


# =============================================================================
# Request/Response Models
# =============================================================================


class EntityCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str = Field(..., min_length=1, max_length=255)
    roles: list[str] = Field(default_factory=list)  # supplier, customer
    aliases: list[dict[str, Any]] = Field(default_factory=list)
    identifiers: list[dict[str, Any]] = Field(default_factory=list)
    addresses: list[dict[str, Any]] = Field(default_factory=list)
    contacts: list[dict[str, Any]] = Field(default_factory=list)


class EntityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    legal_name: str
    normalized_legal_name: str
    status: str
    verification_status: str
    data_quality_score: float | None
    roles: list[str]
    created_at: str
    updated_at: str


class EntityListResponse(BaseModel):
    items: list[EntityResponse]
    total: int
    limit: int
    offset: int


class AliasCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alias: str = Field(..., min_length=1, max_length=255)
    alias_type: str = Field(default="trading_name")
    confirmation_status: str = Field(default="unconfirmed")


class AliasResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_id: UUID
    alias: str
    normalized_alias: str
    alias_type: str
    confirmation_status: str
    source: str
    created_at: str


class IdentifierCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier_type: str = Field(..., min_length=1)
    identifier_value: str = Field(..., min_length=1)
    jurisdiction: str | None = None
    is_primary: bool = False


class IdentifierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_id: UUID
    identifier_type: str
    identifier_value: str
    normalized_value: str
    jurisdiction: str | None
    format_valid: bool
    verification_status: str
    is_primary: bool
    source: str
    created_at: str


class AddressCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_type: str = Field(
        ..., pattern="^(billing|shipping|registered|branch|operational|other)$"
    )
    line1: str = Field(..., min_length=1)
    line2: str | None = None
    city: str = Field(..., min_length=1)
    state: str | None = None
    postal_code: str | None = None
    country: str = Field(..., min_length=2, max_length=2)
    is_primary: bool = False


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_id: UUID
    address_type: str
    line1: str
    line2: str | None
    city: str
    state: str | None
    postal_code: str | None
    country: str
    normalized_full: str
    is_primary: bool
    verified: bool
    created_at: str


class ContactCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_type: str = Field(..., pattern="^(email|phone|fax|website|contact_person)$")
    value: str = Field(..., min_length=1)
    contact_role: str = Field(default="general")
    person_name: str | None = None
    person_title: str | None = None
    is_primary: bool = False


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_id: UUID
    contact_type: str
    value: str
    normalized_value: str
    contact_role: str | None
    person_name: str | None
    person_title: str | None
    is_primary: bool
    verified: bool
    created_at: str


class MatchCandidatesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_id: UUID
    weights: dict[str, float] | None = None
    thresholds: dict[str, float] | None = None


class MatchDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    match_candidate_id: UUID
    action: str = Field(..., pattern="^(confirm|reject|mark_uncertain|link_existing|create_new)$")
    target_entity_id: UUID | None = None
    new_entity_data: dict[str, Any] | None = None
    note: str | None = None


class MatchDecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    match_candidate_id: UUID
    action: str
    previous_value: str | None
    corrected_value: str | None
    reviewer_user_id: UUID
    note: str | None
    created_at: str


class EntitySearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1)
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class CandidateListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    limit: int
    offset: int


class CandidateEntityCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    legal_name: str | None = Field(default=None, min_length=1, max_length=255)


# =============================================================================
# Dependencies
# =============================================================================


def _get_truthocr_context(
    request: Request,
    db: Session = Depends(get_session),
    capability: str = "document.read",
) -> tuple[Document, Any, Settings]:
    """Get document and verify TruthOCR access permissions."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    session_id = read_session_id(request, settings)
    context = require_authenticated_session(session_id, db=db, settings=settings)

    if not context.user_id or not context.organization_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )

    organization_id = UUID(context.organization_id)
    actor_user_id = UUID(context.user_id)

    # Verify CSRF for mutating operations
    if capability in ("document.ocr", "extraction.correct"):
        record = db.get(BrowserSession, UUID(context.session_id))
        if record is None:
            raise AppError(
                status=401,
                code="authentication_required",
                title="Authentication required",
                detail="A valid session is required.",
            )
        verify_csrf_request(request, session=record, settings=settings)

    # Check capability
    if not AuthorizationService(db).has_capability(
        user_id=actor_user_id,
        organization_id=organization_id,
        capability=capability,
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )

    return None, context, settings  # Document will be fetched per endpoint


# =============================================================================
# Entity CRUD
# =============================================================================


@router.post("/entities", response_model=EntityResponse, status_code=status.HTTP_201_CREATED)
async def create_entity(
    payload: EntityCreateRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> EntityResponse:
    """Create a new entity."""
    _, context, settings = _get_truthocr_context(request, db, "document.ocr")

    organization_id = UUID(context.organization_id)
    actor_user_id = UUID(context.user_id)

    entity = Entity(
        organization_id=organization_id,
        legal_name=payload.legal_name,
        normalized_legal_name=payload.legal_name.upper().strip(),
        status="draft",
        verification_status="unverified",
        created_by_user_id=actor_user_id,
    )
    db.add(entity)
    db.flush()

    # Add roles
    for role_name in payload.roles:
        if role_name in ("supplier", "customer", "both"):
            from invoicetruth.entitylink.domain.models import EntityRole

            role = EntityRole(
                entity_id=entity.id,
                organization_id=organization_id,
                role=role_name,
                status="active",
                assigned_by_user_id=actor_user_id,
            )
            db.add(role)

    # Add aliases
    if payload.aliases:
        from invoicetruth.entitylink.pipeline.alias_management import manage_aliases

        manage_aliases(db, entity.id, organization_id, payload.aliases, actor_user_id=actor_user_id)

    # Add identifiers
    if payload.identifiers:
        from invoicetruth.entitylink.pipeline.identifier_management import manage_identifiers

        manage_identifiers(
            db, entity.id, organization_id, payload.identifiers, actor_user_id=actor_user_id
        )

    # Add addresses
    if payload.addresses:
        from invoicetruth.entitylink.pipeline.address_contact_management import manage_addresses

        manage_addresses(
            db, entity.id, organization_id, payload.addresses, actor_user_id=actor_user_id
        )

    # Add contacts
    if payload.contacts:
        from invoicetruth.entitylink.pipeline.address_contact_management import manage_contacts

        manage_contacts(
            db, entity.id, organization_id, payload.contacts, actor_user_id=actor_user_id
        )

    db.commit()
    db.refresh(entity)

    # Get roles
    roles_stmt = select(EntityRole.role).where(
        EntityRole.entity_id == entity.id,
        EntityRole.is_deleted.is_(False),
        EntityRole.status == "active",
    )
    roles = db.execute(roles_stmt).scalars().all()

    return EntityResponse(
        id=entity.id,
        legal_name=entity.legal_name,
        normalized_legal_name=entity.normalized_legal_name,
        status=entity.status,
        verification_status=entity.verification_status,
        data_quality_score=entity.data_quality_score,
        roles=roles,
        created_at=entity.created_at.isoformat(),
        updated_at=entity.updated_at.isoformat(),
    )


@router.get("/entities", response_model=EntityListResponse)
async def list_entities(
    request: Request,
    db: Session = Depends(get_session),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None),
    role: str | None = Query(None),
) -> EntityListResponse:
    """List entities for the active organization."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    organization_id = UUID(context.organization_id)

    stmt = select(Entity).where(
        Entity.organization_id == organization_id,
        Entity.is_deleted.is_(False),
    )

    if status:
        stmt = stmt.where(Entity.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    stmt = stmt.order_by(Entity.created_at.desc()).limit(limit).offset(offset)

    entities = db.execute(stmt).scalars().all()

    items = []
    for entity in entities:
        roles_stmt = select(EntityRole.role).where(
            EntityRole.entity_id == entity.id,
            EntityRole.is_deleted.is_(False),
            EntityRole.status == "active",
        )
        roles = db.execute(roles_stmt).scalars().all()

        items.append(
            EntityResponse(
                id=entity.id,
                legal_name=entity.legal_name,
                normalized_legal_name=entity.normalized_legal_name,
                status=entity.status,
                verification_status=entity.verification_status,
                data_quality_score=entity.data_quality_score,
                roles=roles,
                created_at=entity.created_at.isoformat(),
                updated_at=entity.updated_at.isoformat(),
            )
        )

    return EntityListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/entities/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> EntityResponse:
    """Get entity by ID."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    organization_id = UUID(context.organization_id)

    entity = db.get(Entity, entity_id)
    if not entity or entity.organization_id != organization_id or entity.is_deleted:
        raise HTTPException(status_code=404, detail="Entity not found")

    roles_stmt = select(EntityRole.role).where(
        EntityRole.entity_id == entity.id,
        EntityRole.is_deleted.is_(False),
        EntityRole.status == "active",
    )
    roles = db.execute(roles_stmt).scalars().all()

    return EntityResponse(
        id=entity.id,
        legal_name=entity.legal_name,
        normalized_legal_name=entity.normalized_legal_name,
        status=entity.status,
        verification_status=entity.verification_status,
        data_quality_score=entity.data_quality_score,
        roles=roles,
        created_at=entity.created_at.isoformat(),
        updated_at=entity.updated_at.isoformat(),
    )


@router.patch("/entities/{entity_id}", response_model=EntityResponse)
async def update_entity(
    entity_id: UUID,
    payload: dict[str, Any],
    request: Request,
    db: Session = Depends(get_session),
) -> EntityResponse:
    """Update entity (partial update)."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    organization_id = UUID(context.organization_id)
    UUID(context.user_id)

    entity = db.get(Entity, entity_id)
    if not entity or entity.organization_id != organization_id or entity.is_deleted:
        raise HTTPException(status_code=404, detail="Entity not found")

    # Update allowed fields
    allowed_fields = ["legal_name", "status", "verification_status", "notes"]
    for field, value in payload.items():
        if field in allowed_fields:
            setattr(entity, field, value)

    if "legal_name" in payload:
        entity.normalized_legal_name = payload["legal_name"].upper().strip()

    db.commit()
    db.refresh(entity)

    roles_stmt = select(EntityRole.role).where(
        EntityRole.entity_id == entity.id,
        EntityRole.is_deleted.is_(False),
        EntityRole.status == "active",
    )
    roles = db.execute(roles_stmt).scalars().all()

    return EntityResponse(
        id=entity.id,
        legal_name=entity.legal_name,
        normalized_legal_name=entity.normalized_legal_name,
        status=entity.status,
        verification_status=entity.verification_status,
        data_quality_score=entity.data_quality_score,
        roles=roles,
        created_at=entity.created_at.isoformat(),
        updated_at=entity.updated_at.isoformat(),
    )


# =============================================================================
# Alias Management
# =============================================================================


@router.post("/entities/{entity_id}/aliases", response_model=dict)
async def add_aliases(
    entity_id: UUID,
    payload: list[AliasCreateRequest],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Add aliases to an entity."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    UUID(context.organization_id)
    actor_user_id = UUID(context.user_id)

    result = manage_aliases(
        db,
        entity_id,
        UUID(context.organization_id),
        [a.model_dump() for a in payload],
        actor_user_id=actor_user_id,
    )

    return result


@router.post("/aliases/{alias_id}/confirm")
async def confirm_alias_endpoint(
    alias_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Confirm an alias."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    return confirm_alias(db, alias_id, UUID(context.organization_id), UUID(context.user_id))


@router.post("/aliases/{alias_id}/reject")
async def reject_alias_endpoint(
    alias_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Reject an alias."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    return reject_alias(db, alias_id, UUID(context.organization_id), UUID(context.user_id))


# =============================================================================
# Identifier Management
# =============================================================================


@router.post("/entities/{entity_id}/identifiers", response_model=dict)
async def add_identifiers(
    entity_id: UUID,
    payload: list[IdentifierCreateRequest],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Add identifiers to an entity."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    return manage_identifiers(
        db,
        entity_id,
        UUID(context.organization_id),
        [i.model_dump() for i in payload],
        actor_user_id=UUID(context.user_id),
    )


@router.post("/identifiers/{identifier_id}/verify")
async def verify_identifier_endpoint(
    identifier_id: UUID,
    payload: dict[str, str],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Verify an identifier."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    return verify_identifier(
        db,
        identifier_id,
        UUID(context.organization_id),
        UUID(context.user_id),
        payload.get("verification_status", "verified"),
        payload.get("verification_source", "manual"),
    )


# =============================================================================
# Address & Contact Management
# =============================================================================


@router.post("/entities/{entity_id}/addresses", response_model=dict)
async def add_addresses(
    entity_id: UUID,
    payload: list[AddressCreateRequest],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Add addresses to an entity."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    return manage_addresses(
        db,
        entity_id,
        UUID(context.organization_id),
        [a.model_dump() for a in payload],
        actor_user_id=UUID(context.user_id),
    )


@router.post("/entities/{entity_id}/contacts", response_model=dict)
async def add_contacts(
    entity_id: UUID,
    payload: list[ContactCreateRequest],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Add contacts to an entity."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    return manage_contacts(
        db,
        entity_id,
        UUID(context.organization_id),
        [c.model_dump() for c in payload],
        actor_user_id=UUID(context.user_id),
    )


@router.post("/addresses/{address_id}/verify")
async def verify_address_endpoint(
    address_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Verify an address."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    return verify_address(db, address_id, UUID(context.organization_id), UUID(context.user_id))


@router.post("/contacts/{contact_id}/verify")
async def verify_contact_endpoint(
    contact_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Verify a contact."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    return verify_contact(db, contact_id, UUID(context.organization_id), UUID(context.user_id))


# =============================================================================
# Identity Candidate & Matching
# =============================================================================


@router.get("/candidates", response_model=CandidateListResponse)
async def list_identity_candidates(
    request: Request,
    db: Session = Depends(get_session),
    match_status: str | None = Query(
        None, pattern="^(pending|matched|no_match|conflict|resolved)$"
    ),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> CandidateListResponse:
    """List identity candidates belonging to the active organization."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")
    organization_id = UUID(context.organization_id)
    stmt = select(IdentityCandidate).where(IdentityCandidate.organization_id == organization_id)
    if match_status:
        stmt = stmt.where(IdentityCandidate.match_status == match_status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    candidates = (
        db.execute(stmt.order_by(IdentityCandidate.created_at.desc()).limit(limit).offset(offset))
        .scalars()
        .all()
    )
    items: list[dict[str, Any]] = []
    for candidate in candidates:
        proposal = db.execute(
            select(MatchCandidate)
            .where(
                MatchCandidate.organization_id == organization_id,
                MatchCandidate.identity_candidate_id == candidate.id,
                MatchCandidate.status == "proposed",
            )
            .order_by(MatchCandidate.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        items.append(
            {
                "id": str(candidate.id),
                "document_id": str(candidate.document_id),
                "candidate_role": candidate.candidate_role,
                "raw_name": candidate.raw_name,
                "raw_address": candidate.raw_address,
                "raw_tax_id": candidate.raw_tax_id,
                "raw_email": candidate.raw_email,
                "raw_phone": candidate.raw_phone,
                "source_page": candidate.source_page,
                "source_snippet": candidate.source_snippet,
                "extraction_confidence": candidate.extraction_confidence,
                "match_status": candidate.match_status,
                "matched_entity_id": str(candidate.matched_entity_id)
                if candidate.matched_entity_id
                else None,
                "created_at": candidate.created_at.isoformat(),
                "match_candidate_id": str(proposal.id) if proposal else None,
                "proposed_entity_id": str(proposal.proposed_entity_id) if proposal else None,
                "composite_score": proposal.composite_score if proposal else None,
                "match_category": proposal.match_category if proposal else None,
            }
        )
    return CandidateListResponse(items=items, total=total, limit=limit, offset=offset)


@router.post("/candidates/{candidate_id}/create-entity", response_model=EntityResponse)
async def create_entity_from_candidate(
    candidate_id: UUID,
    payload: CandidateEntityCreateRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> EntityResponse:
    """Create a tenant entity from an extracted identity candidate."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")
    organization_id = UUID(context.organization_id)
    candidate = db.get(IdentityCandidate, candidate_id)
    if candidate is None or candidate.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Identity candidate not found")
    if candidate.match_status == "matched" and candidate.matched_entity_id:
        raise HTTPException(status_code=409, detail="Candidate is already linked to an entity")
    legal_name = (payload.legal_name or candidate.raw_name or "").strip()
    if not legal_name:
        raise HTTPException(status_code=422, detail="A legal name is required")
    entity = Entity(
        organization_id=organization_id,
        legal_name=legal_name,
        normalized_legal_name=legal_name.upper().strip(),
        created_by_user_id=UUID(context.user_id),
        status="draft",
        verification_status="unverified",
    )
    db.add(entity)
    db.flush()
    role = (
        candidate.candidate_role if candidate.candidate_role in {"supplier", "customer"} else None
    )
    if role:
        db.add(
            EntityRole(
                organization_id=organization_id,
                entity_id=entity.id,
                role=role,
                status="active",
                assigned_by_user_id=UUID(context.user_id),
            )
        )
    candidate.matched_entity_id = entity.id
    candidate.match_status = "matched"
    db.commit()
    db.refresh(entity)
    roles = [role] if role else []
    return EntityResponse(
        id=entity.id,
        legal_name=entity.legal_name,
        normalized_legal_name=entity.normalized_legal_name,
        status=entity.status,
        verification_status=entity.verification_status,
        data_quality_score=entity.data_quality_score,
        roles=roles,
        created_at=entity.created_at.isoformat(),
        updated_at=entity.updated_at.isoformat(),
    )


@router.post("/candidates/{candidate_id}/match", response_model=dict)
async def match_candidate(
    candidate_id: UUID,
    payload: MatchCandidatesRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Run composite matching for an identity candidate."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    from invoicetruth.entitylink.domain.models import IdentityCandidate

    candidate = db.get(IdentityCandidate, candidate_id)
    if not candidate or candidate.organization_id != UUID(context.organization_id):
        raise HTTPException(status_code=404, detail="Candidate not found")

    result = composite_match(db, candidate, payload.weights, payload.thresholds)

    proposal_id = None
    if result.best_entity_id:
        proposal = db.execute(
            select(MatchCandidate)
            .where(
                MatchCandidate.organization_id == candidate.organization_id,
                MatchCandidate.identity_candidate_id == candidate.id,
                MatchCandidate.proposed_entity_id == result.best_entity_id,
                MatchCandidate.status == "proposed",
            )
            .order_by(MatchCandidate.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if proposal is None:
            proposal = MatchCandidate(
                organization_id=candidate.organization_id,
                identity_candidate_id=candidate.id,
                proposed_entity_id=result.best_entity_id,
                match_category=result.match_category.value,
                composite_score=result.composite_score,
                name_match_score=result.name_score,
                identifier_match_score=result.identifier_score,
                address_match_score=result.address_score,
                contact_match_score=result.contact_score,
                conflicting_fields=result.conflicting_signals or None,
                matched_fields=result.matched_signals or None,
                matching_rules_triggered=result.matched_signals or None,
                status="proposed",
            )
            db.add(proposal)
            db.flush()
        proposal_id = str(proposal.id)

    return {
        "candidate_id": str(result.candidate_id),
        "match_candidate_id": proposal_id,
        "match_category": result.match_category.value,
        "composite_score": result.composite_score,
        "identifier_score": result.identifier_score,
        "name_score": result.name_score,
        "address_score": result.address_score,
        "contact_score": result.contact_score,
        "best_entity_id": str(result.best_entity_id) if result.best_entity_id else None,
        "best_entity_name": result.best_entity_name,
        "suggested_action": result.suggested_action,
        "explanation": result.explanation,
    }


@router.post("/candidates/{candidate_id}/explain")
async def explain_candidate_match(
    candidate_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Get detailed explanation for a candidate match."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    from invoicetruth.entitylink.domain.models import IdentityCandidate

    candidate = db.get(IdentityCandidate, candidate_id)
    if not candidate or candidate.organization_id != UUID(context.organization_id):
        raise HTTPException(status_code=404, detail="Candidate not found")

    # Run matching to get explanation
    result = composite_match(db, candidate)

    # Get detailed explanation
    explanation = explain_match(
        candidate_id=candidate.id,
        candidate_role=candidate.candidate_role,
        composite_result=result,
    )

    return explanation.to_dict()


@router.post("/match-decisions", response_model=MatchDecisionResponse)
async def create_match_decision(
    payload: MatchDecisionRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> MatchDecisionResponse:
    """Record a match decision (confirm, reject, link, create_new)."""
    _, context, _ = _get_truthocr_context(request, db, "extraction.correct")

    from invoicetruth.entitylink.domain.models import MatchCandidate

    candidate = db.get(MatchCandidate, payload.match_candidate_id)
    if not candidate or candidate.organization_id != UUID(context.organization_id):
        raise HTTPException(status_code=404, detail="Match candidate not found")

    identity_candidate = db.get(IdentityCandidate, candidate.identity_candidate_id)
    if identity_candidate is None or identity_candidate.organization_id != UUID(
        context.organization_id
    ):
        raise HTTPException(status_code=404, detail="Identity candidate not found")
    target_id = payload.target_entity_id
    if payload.action == "confirm" and target_id is None:
        target_id = candidate.proposed_entity_id
    if payload.action in {"confirm", "link_existing"}:
        target = db.get(Entity, target_id) if target_id else None
        if (
            target is None
            or target.organization_id != UUID(context.organization_id)
            or target.is_deleted
        ):
            raise HTTPException(status_code=404, detail="Target entity not found")
    if payload.action == "create_new":
        legal_name = str(
            (payload.new_entity_data or {}).get("legal_name", identity_candidate.raw_name or "")
        ).strip()
        if not legal_name:
            raise HTTPException(
                status_code=422, detail="A legal name is required to create an entity"
            )
        target = Entity(
            organization_id=UUID(context.organization_id),
            legal_name=legal_name,
            normalized_legal_name=legal_name.upper().strip(),
            created_by_user_id=UUID(context.user_id),
            status="draft",
            verification_status="unverified",
        )
        db.add(target)
        db.flush()
        target_id = target.id
    decision = MatchDecision(
        organization_id=UUID(context.organization_id),
        match_candidate_id=payload.match_candidate_id,
        action=payload.action,
        target_entity_id=target_id,
        new_entity_data=payload.new_entity_data,
        previous_value=str(candidate.proposed_entity_id),
        reviewer_user_id=UUID(context.user_id),
        note=payload.note,
        correlation_id=__import__("uuid").uuid4().hex,
    )
    db.add(decision)
    candidate.status = {
        "confirm": "confirmed",
        "link_existing": "confirmed",
        "reject": "rejected",
        "mark_uncertain": "uncertain",
        "create_new": "confirmed",
    }[payload.action]
    if payload.action in {"confirm", "link_existing", "create_new"}:
        identity_candidate.matched_entity_id = target_id
        identity_candidate.match_status = "matched"
    elif payload.action == "reject":
        identity_candidate.match_status = "no_match"
    db.commit()
    db.refresh(decision)

    return MatchDecisionResponse.model_validate(decision)


# =============================================================================
# Search
# =============================================================================


@router.post("/search", response_model=EntityListResponse)
async def search_entities(
    payload: EntitySearchRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> EntityListResponse:
    """Search entities by name/alias/identifier."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    UUID(context.organization_id)

    # Search across legal name, aliases, identifiers
    from invoicetruth.entitylink.domain.models import Entity

    query = payload.query.strip().lower()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    # Search legal name
    name_stmt = select(Entity.id).where(
        Entity.organization_id == UUID(context.organization_id),
        Entity.is_deleted.is_(False),
        Entity.normalized_legal_name.ilike(f"%{query.upper()}%"),
    )

    # Search aliases
    alias_stmt = select(EntityAlias.entity_id).where(
        EntityAlias.organization_id == UUID(context.organization_id),
        EntityAlias.is_deleted.is_(False),
        EntityAlias.normalized_alias.ilike(f"%{query.upper()}%"),
    )

    # Search identifiers
    ident_stmt = select(EntityIdentifier.entity_id).where(
        EntityIdentifier.organization_id == UUID(context.organization_id),
        EntityIdentifier.is_deleted.is_(False),
        EntityIdentifier.normalized_value.ilike(f"%{query}%"),
    )

    # Union all
    from sqlalchemy import union

    combined = union(name_stmt, alias_stmt, ident_stmt).subquery()

    stmt = (
        select(Entity)
        .where(Entity.id.in_(select(combined.c.id)))
        .limit(payload.limit)
        .offset(payload.offset)
    )

    total = db.scalar(select(func.count()).select_from(combined)) or 0
    entities = db.execute(stmt).scalars().all()

    items = []
    for entity in entities:
        roles_stmt = select(EntityRole.role).where(
            EntityRole.entity_id == entity.id,
            EntityRole.is_deleted.is_(False),
            EntityRole.status == "active",
        )
        roles = db.execute(roles_stmt).scalars().all()

        items.append(
            EntityResponse(
                id=entity.id,
                legal_name=entity.legal_name,
                normalized_legal_name=entity.normalized_legal_name,
                status=entity.status,
                verification_status=entity.verification_status,
                data_quality_score=entity.data_quality_score,
                roles=roles,
                created_at=entity.created_at.isoformat(),
                updated_at=entity.updated_at.isoformat(),
            )
        )

    return EntityListResponse(items=items, total=total, limit=payload.limit, offset=payload.offset)


# =============================================================================
# Entity Relationships
# =============================================================================


@router.post("/entities/{entity_id}/relationships")
async def add_relationship(
    entity_id: UUID,
    payload: dict[str, Any],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Add a relationship between entities."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    relationship = EntityRelationship(
        organization_id=UUID(context.organization_id),
        from_entity_id=entity_id,
        to_entity_id=UUID(payload["to_entity_id"]),
        relationship_type=payload["relationship_type"],
        direction_context=payload.get("direction_context"),
        source=payload.get("source", "manual"),
        source_document_id=UUID(payload["source_document_id"])
        if payload.get("source_document_id")
        else None,
        created_by_user_id=UUID(context.user_id),
    )
    db.add(relationship)
    db.commit()
    db.refresh(relationship)

    return {"relationship_id": str(relationship.id), "status": "created"}


# =============================================================================
# Merge / Split
# =============================================================================


@router.post("/entities/merge")
async def merge_entities(
    payload: dict[str, Any],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Merge two entities."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    from invoicetruth.entitylink.domain.models import Entity, MergeHistory

    source_id = UUID(payload["source_entity_id"])
    surviving_id = UUID(payload["surviving_entity_id"])

    source = db.get(Entity, source_id)
    surviving = db.get(Entity, surviving_id)

    if not source or not surviving:
        raise HTTPException(status_code=404, detail="Entity not found")

    if source.organization_id != UUID(context.organization_id) or surviving.organization_id != UUID(
        context.organization_id
    ):
        raise HTTPException(status_code=403, detail="Cross-tenant merge not allowed")

    # Collect affected records (simplified)

    affected = {}
    for model in [EntityAlias, EntityIdentifier, EntityAddress, EntityContact, EntityRelationship]:
        records = (
            db.execute(
                select(model).where(
                    (model.entity_id == source_id)
                    | (model.from_entity_id == source_id)
                    | (model.to_entity_id == source_id),
                    model.organization_id == UUID(context.organization_id),
                    model.is_deleted.is_(False),
                )
            )
            .scalars()
            .all()
        )
        affected[model.__tablename__] = len(records)

    merge = MergeHistory(
        organization_id=UUID(context.organization_id),
        source_entity_id=source_id,
        surviving_entity_id=surviving_id,
        affected_records=affected,
        merged_by_user_id=UUID(context.user_id),
        reason=payload["reason"],
    )
    db.add(merge)
    db.flush()

    # Reassign records to surviving entity
    for model in [EntityAlias, EntityIdentifier, EntityAddress, EntityContact, EntityRelationship]:
        db.execute(
            model.__table__.update()
            .where(
                (model.entity_id == source_id)
                | (model.from_entity_id == source_id)
                | (model.to_entity_id == source_id),
                model.organization_id == UUID(context.organization_id),
            )
            .values(
                entity_id=surviving_id,
                from_entity_id=surviving_id,
                to_entity_id=surviving_id,
            )
        )

    # Mark source as inactive
    source.status = "inactive"
    source.is_deleted = True

    db.commit()

    return {"merge_id": str(merge.id), "status": "merged"}


@router.post("/entities/split")
async def split_entity(
    payload: dict[str, Any],
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Split an entity (recover from incorrect merge)."""
    _, context, _ = _get_truthocr_context(request, db, "document.ocr")

    from invoicetruth.entitylink.domain.models import Entity, MergeHistory, SplitHistory

    original_id = UUID(payload["original_entity_id"])
    split_id = UUID(payload["split_entity_id"])
    merge_id = UUID(payload["merge_history_id"])

    original = db.get(Entity, original_id)
    split = db.get(Entity, split_id)
    merge = db.get(MergeHistory, merge_id)

    if not original or not split or not merge:
        raise HTTPException(status_code=404, detail="Entity or merge not found")

    # Create split record
    split_record = SplitHistory(
        organization_id=UUID(context.organization_id),
        original_entity_id=original_id,
        split_entity_id=split_id,
        merge_history_id=merge_id,
        moved_records=payload["moved_records"],
        split_by_user_id=UUID(context.user_id),
        reason=payload["reason"],
    )
    db.add(split_record)
    db.commit()

    return {"split_id": str(split_record.id), "status": "split"}


# =============================================================================
# Audit History
# =============================================================================


@router.get("/entities/{entity_id}/audit")
async def get_entity_audit(
    entity_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict:
    """Get audit history for an entity."""
    _, context, _ = _get_truthocr_context(request, db, "document.read")

    from invoicetruth.entitylink.domain.models import EntityAuditEvent

    entity = db.get(Entity, entity_id)
    if not entity or entity.organization_id != UUID(context.organization_id):
        raise HTTPException(status_code=404, detail="Entity not found")

    stmt = (
        select(EntityAuditEvent)
        .where(
            EntityAuditEvent.entity_id == entity_id,
            EntityAuditEvent.organization_id == UUID(context.organization_id),
        )
        .order_by(EntityAuditEvent.occurred_at.desc())
        .limit(limit)
        .offset(offset)
    )

    events = db.execute(stmt).scalars().all()

    total = (
        db.scalar(
            select(func.count()).where(
                EntityAuditEvent.entity_id == entity_id,
                EntityAuditEvent.organization_id == UUID(context.organization_id),
            )
        )
        or 0
    )

    return {
        "items": [
            {
                "id": str(e.id),
                "event_type": e.event_type,
                "outcome": e.outcome,
                "actor_user_id": str(e.actor_user_id) if e.actor_user_id else None,
                "previous_values": e.previous_values,
                "new_values": e.new_values,
                "reason_code": e.reason_code,
                "occurred_at": e.occurred_at.isoformat(),
            }
            for e in events
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


# =============================================================================
# Document -> EntityLink Trigger
# =============================================================================


@router.post("/documents/{document_id}/process")
async def trigger_entitylink_processing(
    document_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict:
    """Trigger EntityLink processing for a document."""
    _, context, settings = _get_truthocr_context(request, db, "document.ocr")

    storage = create_storage_adapter(settings)

    result = prepare_entity_processing(
        db,
        storage,
        document_id,
        UUID(context.organization_id),
        UUID(context.user_id),
        idempotency_key=__import__("uuid").uuid4().hex,
        correlation_id=__import__("uuid").uuid4().hex,
    )

    return {
        "job_id": str(result.job_id),
        "status": result.status,
        "message": result.message,
    }
