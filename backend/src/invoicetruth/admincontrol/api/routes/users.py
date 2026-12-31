"""AdminControl User Administration API Routes.

P17-010 to P17-014 — User & Access Governance API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.user_service import UserAdminService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-users"])


# =============================================================================
# SCHEMAS
# =============================================================================


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    account_status: str
    verification_state: str
    last_login_at: datetime | None
    created_at: datetime
    organization_count: int


class UserDetailResponse(BaseModel):
    id: UUID
    email: str
    account_status: str
    verification_state: str
    last_login_at: datetime | None
    created_at: datetime
    memberships: list[dict[str, Any]]
    active_sessions: list[dict[str, Any]]


class SuspendUserRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class ReactivateUserRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class CloseUserRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class MembershipListResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    user_email: str
    organization_id: UUID
    organization_name: str
    role: str
    status: str
    created_at: datetime


class RoleResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_system: bool
    permissions: list[dict[str, Any]]


class SeparationOfDutiesCheckResponse(BaseModel):
    allowed: bool
    conflicts: list[dict[str, Any]]


class AdminSessionResponse(BaseModel):
    id: UUID
    user_id: UUID
    status: str
    mfa_verified: bool
    mfa_verified_at: datetime | None
    created_at: datetime
    last_seen_at: datetime | None
    idle_expires_at: datetime | None
    absolute_expires_at: datetime | None
    revoked_at: datetime | None


class RevokeSessionsRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_user_service(
    db: Session = Depends(get_session),
) -> UserAdminService:
    return UserAdminService(db)


# =============================================================================
# USER ADMINISTRATION
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-users"])


@router.get(
    "/users",
    response_model=list[UserResponse],
)
def list_users(
    request: Request,
    organization_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> list[UserResponse]:
    """List users with optional organization filter."""
    tenant = _tenant_context(request)
    users = user_service.list_users(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [UserResponse(**u) for u in users]


@router.get(
    "/users/{user_id}",
    response_model=UserDetailResponse,
)
def get_user_details(
    user_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> UserDetailResponse:
    """Get detailed user information including memberships and sessions."""
    tenant = _tenant_context(request)
    user = user_service.get_user_details(
        actor_user_id=tenant.user_id,
        user_id=user_id,
    )
    return UserDetailResponse(**user)


@router.post(
    "/users/{user_id}/suspend",
    response_model=dict[str, Any],
)
def suspend_user(
    user_id: UUID,
    request: Request,
    suspend_data: SuspendUserRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Suspend a user account."""
    tenant = _tenant_context(request)
    return user_service.suspend_user(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        reason=suspend_data.reason,
    )


@router.post(
    "/users/{user_id}/reactivate",
    response_model=dict[str, Any],
)
def reactivate_user(
    user_id: UUID,
    request: Request,
    reactivate_data: ReactivateUserRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Reactivate a suspended user account."""
    tenant = _tenant_context(request)
    return user_service.reactivate_user(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        reason=reactivate_data.reason,
    )


@router.post(
    "/users/{user_id}/close",
    response_model=dict[str, Any],
)
def close_user_account(
    user_id: UUID,
    request: Request,
    close_data: CloseUserRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Permanently close a user account."""
    tenant = _tenant_context(request)
    return user_service.close_user_account(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        reason=close_data.reason,
    )


# =============================================================================
# MEMBERSHIP & INVITATION ADMINISTRATION
# =========================================================================


@router.get(
    "/memberships",
    response_model=list[MembershipListResponse],
)
def list_memberships(
    request: Request,
    organization_id: UUID | None = Query(None),
    user_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> list[MembershipListResponse]:
    """List memberships with optional filters."""
    tenant = _tenant_context(request)
    memberships = user_service.list_memberships(
        actor_user_id=tenant.user_id,
        organization_id=organization_id,
        user_id=user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [MembershipListResponse(**m) for m in memberships]


class InviteUserRequest(BaseModel):
    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    role_id: UUID


@router.post(
    "/connections/{connection_id}/accounts/{resource_id}/invite",
    response_model=dict[str, Any],
    status_code=201,
)
def invite_user(
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    invite_data: InviteUserRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Invite a user to an organization."""
    tenant = _tenant_context(request)
    return user_service.invite_user(
        actor_user_id=tenant.user_id,
        organization_id=resource_id,  # Using resource_id as organization_id
        email=invite_data.email,
        role_id=invite_data.role_id,
    )


@router.post(
    "/connections/{connection_id}/accounts/{invitation_id}/revoke",
    status_code=204,
)
def revoke_invitation(
    connection_id: UUID,
    invitation_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> None:
    """Revoke an organization invitation."""
    tenant = _tenant_context(request)
    user_service.revoke_invitation(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        invitation_id=invitation_id,
    )


@router.post(
    "/connections/{connection_id}/accounts/{membership_id}/revoke",
    response_model=dict[str, Any],
)
def revoke_membership(
    connection_id: UUID,
    membership_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Revoke a user's membership in an organization."""
    tenant = _tenant_context(request)
    return user_service.revoke_membership(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        membership_id=membership_id,
    )


# =============================================================================
# ROLE & PERMISSION GOVERNANCE
# =========================================================================


@router.get(
    "/connections/{connection_id}/roles",
    response_model=list[RoleResponse],
)
def list_organization_roles(
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> list[RoleResponse]:
    """List all roles in an organization with their permissions."""
    tenant = _tenant_context(request)
    roles = user_service.list_organization_roles(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
    )
    return [RoleResponse(**r) for r in roles]


class RoleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64, pattern="^[A-Za-z][A-Za-z0-9_-]+$")
    description: str | None = Field(default=None, max_length=256)
    permissions: list[str] = Field(min_length=1, max_length=64)


class RoleUpdateRequest(BaseModel):
    name: str | None = Field(
        default=None, min_length=1, max_length=64, pattern="^[A-Za-z][A-Za-z0-9_-]+$"
    )
    description: str | None = None
    permissions: list[str] | None = None


@router.post(
    "/connections/{connection_id}/roles",
    response_model=dict[str, Any],
    status_code=201,
)
def create_organization_role(
    connection_id: UUID,
    request: Request,
    role_data: RoleCreateRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Create a new organization role."""
    tenant = _tenant_context(request)
    return user_service.create_organization_role(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        name=role_data.name,
        description=role_data.description,
        permissions=role_data.permissions,
    )


@router.patch(
    "/connections/{connection_id}/roles/{role_id}",
    response_model=dict[str, Any],
)
def update_organization_role(
    connection_id: UUID,
    role_id: UUID,
    request: Request,
    role_data: RoleUpdateRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, Any]:
    """Update an organization role."""
    tenant = _tenant_context(request)
    return user_service.update_organization_role(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        role_id=role_id,
        name=role_data.name,
        description=role_data.description,
        permissions=role_data.permissions,
    )


@router.delete(
    "/connections/{connection_id}/roles/{role_id}",
    status_code=204,
)
def delete_organization_role(
    connection_id: UUID,
    role_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> None:
    """Delete an organization role."""
    tenant = _tenant_context(request)
    user_service.delete_organization_role(
        actor_user_id=tenant.user_id,
        organization_id=connection_id,
        role_id=role_id,
    )


# =============================================================================
# PRIVILEGED ACCESS & SEPARATION OF DUTIES
# =========================================================================


class CapabilityCheckRequest(BaseModel):
    capability: str


class CapabilityCheckResponse(BaseModel):
    has_capability: bool


@router.post(
    "/users/{user_id}/check-capability",
    response_model=CapabilityCheckResponse,
)
def check_user_capability(
    user_id: UUID,
    request: Request,
    check_data: CapabilityCheckRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> CapabilityCheckResponse:
    """Check if a user has a privileged capability."""
    tenant = _tenant_context(request)
    has_cap = user_service.check_privileged_access(
        actor_user_id=tenant.user_id,
        required_capability=check_data.capability,
    )
    return CapabilityCheckResponse(has_capability=has_cap)


class SeparationOfDutiesRequest(BaseModel):
    action: str
    target_user_id: UUID | None = None


class SeparationOfDutiesResponse(BaseModel):
    allowed: bool
    conflicts: list[dict[str, Any]]


@router.post(
    "/users/{user_id}/separation-of-duties",
    response_model=SeparationOfDutiesResponse,
)
def check_separation_of_duties(
    user_id: UUID,
    request: Request,
    check_data: SeparationOfDutiesRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> SeparationOfDutiesResponse:
    """Check if an action violates separation of duties."""
    tenant = _tenant_context(request)
    return user_service.check_separation_of_duties(
        actor_user_id=tenant.user_id,
        action=check_data.action,
        target_user_id=check_data.target_user_id,
    )


# =============================================================================
# ADMINISTRATIVE SESSION MONITORING & REVOCATION
# =========================================================================


@router.get(
    "/admin-sessions",
    response_model=list[AdminSessionResponse],
)
def list_admin_sessions(
    request: Request,
    user_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> list[AdminSessionResponse]:
    """List administrative sessions."""
    tenant = _tenant_context(request)
    sessions = user_service.list_admin_sessions(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [AdminSessionResponse(**s) for s in sessions]


@router.post(
    "/admin-sessions/{session_id}/revoke",
    status_code=204,
)
def revoke_admin_session(
    session_id: UUID,
    request: Request,
    revoke_data: RevokeSessionsRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> None:
    """Revoke an administrative session."""
    tenant = _tenant_context(request)
    user_service.revoke_admin_session(
        actor_user_id=tenant.user_id,
        session_id=session_id,
        reason=revoke_data.reason,
    )


@router.post(
    "/users/{user_id}/sessions/revoke-all",
    response_model=dict[str, int],
)
def revoke_all_user_sessions(
    user_id: UUID,
    request: Request,
    revoke_data: RevokeSessionsRequest,
    db: Session = Depends(get_session),
    user_service: UserAdminService = Depends(get_user_service),
) -> dict[str, int]:
    """Revoke all sessions for a user (admin + browser)."""
    tenant = _tenant_context(request)
    count = user_service.revoke_all_user_sessions(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        reason=revoke_data.reason,
    )
    return {"revoked_count": count}


def get_user_service(
    db: Session = Depends(get_session),
) -> UserAdminService:
    return UserAdminService(db)
