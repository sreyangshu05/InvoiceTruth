from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    clear_session_cookie,
    read_session_id,
    require_authenticated_session,
    set_session_cookies,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    BrowserSession,
    IdentityAuditEvent,
    Membership,
    Organization,
    OrganizationInvitation,
    Role,
    User,
)
from invoicetruth.db.organization_repository import OrganizationRepository
from invoicetruth.db.session import get_session
from invoicetruth.identity.schemas import (
    MembershipResponse,
    OrganizationCreate,
    OrganizationResponse,
)
from invoicetruth.identity.tenant_context import TenantContextError, resolve_tenant_context
from invoicetruth.identity.workflows import (
    accept_organization_invitation,
    create_organization_for_verified_user,
    create_organization_invitation,
    create_organization_role,
    list_assignable_organization_roles,
    list_current_organization_permissions,
    list_manageable_organization_permissions,
    manage_organization_member,
    revoke_organization_invitation,
    transfer_organization_ownership,
)

router = APIRouter(prefix="/api/v1/organizations", tags=["organizations"])


class MembershipWithOrganization(MembershipResponse):
    organization: OrganizationResponse


class MembershipListResponse(BaseModel):
    items: list[MembershipWithOrganization]


class OrganizationMemberResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    email: EmailStr
    role: str
    role_id: UUID | None
    status: str
    created_at: datetime
    updated_at: datetime


class OrganizationMemberListResponse(BaseModel):
    items: list[OrganizationMemberResponse]


class OrganizationRoleChoice(BaseModel):
    id: UUID
    name: str
    description: str | None


class OrganizationRoleChoiceListResponse(BaseModel):
    items: list[OrganizationRoleChoice]
    available_permissions: list[str]


class OrganizationCapabilitiesResponse(BaseModel):
    items: list[str]


class OrganizationRoleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=64, pattern="^[A-Za-z][A-Za-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=256)
    permissions: list[str] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_role_policy(self) -> OrganizationRoleCreateRequest:
        if self.name.lower() in {"owner", "member"}:
            raise ValueError("The built-in owner and member role names are reserved.")
        if len(set(self.permissions)) != len(self.permissions):
            raise ValueError("Permission values must be unique.")
        return self


class OrganizationMemberUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(default=None, pattern="^(active|suspended|revoked)$")
    role_id: UUID | None = None

    @model_validator(mode="after")
    def require_one_change(self) -> OrganizationMemberUpdateRequest:
        if (self.status is None) == (self.role_id is None):
            raise ValueError("Specify exactly one membership change.")
        return self


class OrganizationOwnershipTransferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_membership_id: UUID
    confirmation: str = Field(pattern="^TRANSFER_OWNERSHIP$")


class OrganizationOwnershipTransferResponse(BaseModel):
    organization_id: UUID
    previous_owner_membership_id: UUID
    new_owner_membership_id: UUID
    status: str = "transferred"


class InvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_id: UUID
    invited_email: EmailStr


class InvitationCreateResponse(BaseModel):
    invitation_id: UUID
    expires_at: datetime
    acceptance_url: str


class OrganizationInvitationResponse(BaseModel):
    id: UUID
    invited_email: EmailStr
    role: str
    expires_at: datetime
    created_at: datetime
    consumed_at: datetime | None
    revoked_at: datetime | None


class OrganizationInvitationListResponse(BaseModel):
    items: list[OrganizationInvitationResponse]


class InvitationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=32, max_length=256)


class InvitationAcceptResponse(MembershipResponse):
    pass


class OrganizationOnboardingResponse(BaseModel):
    organization: OrganizationResponse
    membership: MembershipResponse


def _authenticated_context(request: Request, db: Session, *, mutation: bool = False):
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise _access_denied()
    if mutation:
        from invoicetruth.auth.session import verify_csrf_request

        verify_csrf_request(request, session=record, settings=settings)
    return context


def _tenant_context(
    request: Request,
    db: Session | None = None,
    organization_id: UUID | None = None,
):
    if db is None or organization_id is None:
        platform_context = getattr(request.state, "platform_staff_context", None)
        if platform_context is not None:
            return platform_context
        raise AppError(
            status=401,
            code="platform_staff_session_required",
            title="Platform staff sign-in required",
            detail="A verified platform staff session is required.",
        )
    context = _authenticated_context(request, db)
    try:
        return resolve_tenant_context(
            session_context=context,
            requested_organization_id=organization_id,
            db=db,
        )
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc


@router.get("/users/me/memberships", response_model=MembershipListResponse)
def list_my_memberships(
    request: Request,
    db: Session = Depends(get_session),
) -> MembershipListResponse:
    context = _authenticated_context(request, db)
    user_id = UUID(context.user_id) if context.user_id else None
    rows = db.execute(
        select(Membership, Organization)
        .join(Organization, Organization.id == Membership.organization_id)
        .where(
            Membership.user_id == user_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
            Organization.status == "active",
            Organization.is_deleted.is_(False),
        )
        .order_by(Organization.name, Organization.id)
    ).all()
    return MembershipListResponse(
        items=[
            MembershipWithOrganization(
                **MembershipResponse.model_validate(membership).model_dump(),
                organization=OrganizationResponse.model_validate(organization),
            )
            for membership, organization in rows
        ]
    )


@router.get(
    "/{organization_id}/capabilities",
    response_model=OrganizationCapabilitiesResponse,
)
def list_my_organization_capabilities(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationCapabilitiesResponse:
    actor = _authenticated_context(request, db)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    return OrganizationCapabilitiesResponse(
        items=list_current_organization_permissions(
            db, actor=actor, organization_id=organization_id
        )
    )


@router.post(
    "",
    response_model=OrganizationOnboardingResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_organization(
    body: OrganizationCreate,
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
) -> OrganizationOnboardingResponse:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = _authenticated_context(request, db, mutation=True)
    user_id = UUID(context.user_id) if context.user_id else None
    if user_id is None:
        raise _access_denied()
    try:
        organization, membership = create_organization_for_verified_user(
            db,
            user_id=user_id,
            name=body.name,
            slug=body.slug,
            country=body.country,
            timezone=body.timezone,
            default_currency=body.default_currency,
            correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
        )
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status=409,
            code="organization_slug_unavailable",
            title="Organization name unavailable",
            detail="Choose a different organization address and try again.",
        ) from exc
    current_session = db.get(BrowserSession, UUID(context.session_id))
    if current_session is None:
        db.rollback()
        raise _access_denied()
    now = datetime.now(UTC)
    raw_session = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_urlsafe(32)
    current_session.organization_id = organization.id
    current_session.session_digest = hashlib.sha256(raw_session.encode()).hexdigest()
    current_session.csrf_digest = hashlib.sha256(raw_csrf.encode()).hexdigest()
    current_session.last_seen_at = now
    db.add(
        IdentityAuditEvent(
            event_type="identity.session.rotated",
            outcome="success",
            actor_user_id=user_id,
            subject_user_id=user_id,
            organization_id=organization.id,
            correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
        )
    )
    db.commit()
    set_session_cookies(
        response,
        session_secret=raw_session,
        csrf_secret=raw_csrf,
        settings=settings,
    )
    return OrganizationOnboardingResponse(
        organization=OrganizationResponse.model_validate(organization),
        membership=MembershipResponse.model_validate(membership),
    )


@router.get("/{organization_id}/members", response_model=OrganizationMemberListResponse)
def list_organization_members(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationMemberListResponse:
    tenant = _tenant_context(request, db, organization_id)
    authorization = AuthorizationService(db)
    if not (
        authorization.has_capability(
            user_id=tenant.user_id,
            organization_id=tenant.organization_id,
            capability="membership.read",
        )
        or authorization.has_capability(
            user_id=tenant.user_id,
            organization_id=tenant.organization_id,
            capability="membership.manage",
        )
    ):
        raise _access_denied()
    rows = db.execute(
        select(Membership, User, Role)
        .join(User, User.id == Membership.user_id)
        .outerjoin(
            Role,
            and_(
                Role.organization_id == Membership.organization_id,
                Role.name == Membership.role,
                Role.is_deleted.is_(False),
            ),
        )
        .where(
            Membership.organization_id == organization_id,
            Membership.is_deleted.is_(False),
            User.is_deleted.is_(False),
        )
        .order_by(User.email_lower, Membership.id)
    ).all()
    return OrganizationMemberListResponse(
        items=[
            OrganizationMemberResponse(
                membership_id=membership.id,
                user_id=user.id,
                email=user.email,
                role=membership.role,
                role_id=role.id if role is not None else None,
                status=membership.status,
                created_at=membership.created_at,
                updated_at=membership.updated_at,
            )
            for membership, user, role in rows
        ]
    )


@router.get(
    "/{organization_id}/assignable-roles",
    response_model=OrganizationRoleChoiceListResponse,
)
def list_assignable_roles(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationRoleChoiceListResponse:
    actor = _authenticated_context(request, db)
    roles = list_assignable_organization_roles(
        db,
        actor=actor,
        organization_id=organization_id,
    )
    return OrganizationRoleChoiceListResponse(
        items=[
            OrganizationRoleChoice(id=role.id, name=role.name, description=role.description)
            for role in roles
        ],
        available_permissions=list_manageable_organization_permissions(
            db, actor=actor, organization_id=organization_id
        ),
    )


@router.post(
    "/{organization_id}/roles",
    response_model=OrganizationRoleChoice,
    status_code=status.HTTP_201_CREATED,
)
def create_organization_role_route(
    organization_id: UUID,
    body: OrganizationRoleCreateRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationRoleChoice:
    actor = _authenticated_context(request, db, mutation=True)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    try:
        role = create_organization_role(
            db,
            actor=actor,
            organization_id=organization_id,
            name=body.name,
            description=body.description,
            permissions=set(body.permissions),
            correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise AppError(
            status=409,
            code="role_name_conflict",
            title="Role unavailable",
            detail="A role with that name already exists or cannot be used.",
        ) from exc
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status=409,
            code="role_name_conflict",
            title="Role unavailable",
            detail="A role with that name already exists or cannot be used.",
        ) from exc
    return OrganizationRoleChoice(id=role.id, name=role.name, description=role.description)


@router.patch(
    "/{organization_id}/members/{membership_id}",
    response_model=OrganizationMemberResponse,
)
def update_organization_member(
    organization_id: UUID,
    membership_id: UUID,
    body: OrganizationMemberUpdateRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationMemberResponse:
    actor = _authenticated_context(request, db, mutation=True)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    membership = manage_organization_member(
        db,
        actor=actor,
        organization_id=organization_id,
        membership_id=membership_id,
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
        new_status=body.status,
        new_role_id=body.role_id,
    )
    user = db.get(User, membership.user_id)
    if user is None:
        db.rollback()
        raise _access_denied()
    db.commit()
    return OrganizationMemberResponse(
        membership_id=membership.id,
        user_id=user.id,
        email=user.email,
        role=membership.role,
        role_id=db.scalar(
            select(Role.id).where(
                Role.organization_id == organization_id,
                Role.name == membership.role,
                Role.is_deleted.is_(False),
            )
        ),
        status=membership.status,
        created_at=membership.created_at,
        updated_at=membership.updated_at,
    )


@router.post(
    "/{organization_id}/ownership-transfer",
    response_model=OrganizationOwnershipTransferResponse,
)
def transfer_organization_owner(
    organization_id: UUID,
    body: OrganizationOwnershipTransferRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
) -> OrganizationOwnershipTransferResponse:
    actor = _authenticated_context(request, db, mutation=True)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    previous_owner, new_owner = transfer_organization_ownership(
        db,
        actor=actor,
        organization_id=organization_id,
        target_membership_id=body.target_membership_id,
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
    )
    db.commit()
    clear_session_cookie(response, get_settings())
    return OrganizationOwnershipTransferResponse(
        organization_id=organization_id,
        previous_owner_membership_id=previous_owner.id,
        new_owner_membership_id=new_owner.id,
    )


@router.post(
    "/{organization_id}/invitations",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invitation(
    organization_id: UUID,
    body: InvitationCreateRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> InvitationCreateResponse:
    actor = _authenticated_context(request, db, mutation=True)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    invitation_id, token = create_organization_invitation(
        db,
        actor=actor,
        organization_id=organization_id,
        role_id=body.role_id,
        invited_email=str(body.invited_email).lower(),
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
    )
    invitation = db.get(OrganizationInvitation, invitation_id)
    if invitation is None:
        db.rollback()
        raise AppError(
            status=503,
            code="invitation_unavailable",
            title="Invitation unavailable",
            detail="The invitation could not be created.",
        )
    expires_at = invitation.expires_at
    settings = getattr(request.app.state, "settings", None) or get_settings()
    db.commit()
    return InvitationCreateResponse(
        invitation_id=invitation_id,
        expires_at=expires_at,
        acceptance_url=(f"{settings.web_origin}/invitations/accept#token={token}"),
    )


@router.get(
    "/{organization_id}/invitations",
    response_model=OrganizationInvitationListResponse,
)
def list_invitations(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationInvitationListResponse:
    tenant = _tenant_context(request, db, organization_id)
    authorization = AuthorizationService(db)
    can_invite = authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="membership.invite",
    )
    can_manage = authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="membership.manage",
    )
    if not (can_invite or can_manage):
        raise _access_denied()
    rows = db.execute(
        select(OrganizationInvitation, Role)
        .join(Role, Role.id == OrganizationInvitation.role_id)
        .where(OrganizationInvitation.organization_id == tenant.organization_id)
        .order_by(OrganizationInvitation.created_at.desc(), OrganizationInvitation.id.desc())
        .limit(100)
    ).all()
    return OrganizationInvitationListResponse(
        items=[
            OrganizationInvitationResponse(
                id=invitation.id,
                invited_email=invitation.invited_email_lower,
                role=role.name,
                expires_at=invitation.expires_at,
                created_at=invitation.created_at,
                consumed_at=invitation.consumed_at,
                revoked_at=invitation.revoked_at,
            )
            for invitation, role in rows
        ]
    )


@router.post(
    "/invitations/accept",
    response_model=InvitationAcceptResponse,
    status_code=status.HTTP_201_CREATED,
)
def accept_invitation(
    body: InvitationAcceptRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> InvitationAcceptResponse:
    actor = _authenticated_context(request, db, mutation=True)
    user_id = UUID(actor.user_id) if actor.user_id else None
    user = db.get(User, user_id) if user_id else None
    if user is None or user.verification_state != "verified":
        raise AppError(
            status=403,
            code="verified_identity_required",
            title="Verified account required",
            detail="A verified account is required to accept an invitation.",
        )
    membership = accept_organization_invitation(
        db,
        token=body.token,
        authenticated_user_id=user.id,
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
    )
    db.commit()
    return InvitationAcceptResponse.model_validate(membership)


@router.delete(
    "/{organization_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def revoke_invitation(
    organization_id: UUID,
    invitation_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> None:
    actor = _authenticated_context(request, db, mutation=True)
    if actor.organization_id != str(organization_id):
        raise _access_denied()
    revoke_organization_invitation(
        db,
        actor=actor,
        invitation_id=invitation_id,
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
    )
    db.commit()


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationResponse:
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="organization.read",
    ):
        raise _access_denied()
    organization = OrganizationRepository(db).get_by_id(organization_id)
    if organization is None or organization.status != "active":
        raise _access_denied()
    return OrganizationResponse.model_validate(organization)


@router.get("/slug/{slug}", response_model=OrganizationResponse)
def get_organization_by_slug(
    slug: str,
    request: Request,
    db: Session = Depends(get_session),
) -> OrganizationResponse:
    context = _authenticated_context(request, db)
    organization = OrganizationRepository(db).get_by_slug(slug)
    if organization is None:
        raise _access_denied()
    tenant = _tenant_context(request, db, organization.id)
    if context.organization_id != str(organization.id) or not AuthorizationService(
        db
    ).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="organization.read",
    ):
        raise _access_denied()
    return OrganizationResponse.model_validate(organization)


def _access_denied() -> AppError:
    return AppError(
        status=404,
        code="organization_unavailable",
        title="Organization unavailable",
        detail="The organization is unavailable.",
    )
