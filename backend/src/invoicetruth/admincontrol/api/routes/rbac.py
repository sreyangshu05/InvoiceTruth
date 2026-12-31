"""AdminControl RBAC API Routes.

P17-005 — Platform Role-Based Access Control Architecture.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.rbac_service import RBACService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-rbac"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PlatformRoleResponse(BaseModel):
    id: UUID
    name: str
    display_name: str
    description: str | None
    role_type: str
    permissions: list[str]
    is_system: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PlatformRoleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64, pattern="^[A-Za-z][A-Za-z0-9_-]+$")
    display_name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1024)
    role_type: str = Field(
        pattern="^(super_admin|platform_admin|security_admin|operations_admin|support_operator|billing_admin|read_only_auditor)$"
    )
    permissions: list[str] = Field(min_length=1, max_length=64)


class PlatformRoleUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1024)
    permissions: list[str] | None = None
    is_active: bool | None = None


class PlatformPermissionResponse(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    category: str
    risk_level: str
    requires_mfa: bool
    requires_dual_approval: bool
    is_active: bool


class PlatformUserAssignmentResponse(BaseModel):
    id: UUID
    user_id: UUID
    role_id: UUID
    role_name: str
    role_type: str
    status: str
    assigned_at: datetime
    expires_at: datetime | None


class AssignRoleRequest(BaseModel):
    user_id: UUID
    role_id: UUID
    expires_at: datetime | None = None


class RevokeRoleRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class PermissionResponse(BaseModel):
    permission: str
    has_permission: bool


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_rbac_service(
    db: Session = Depends(get_session),
) -> RBACService:
    return RBACService(db)


# =============================================================================
# PLATFORM ROLES
# =============================================================================


@router.get(
    "/roles",
    response_model=list[PlatformRoleResponse],
)
def list_platform_roles(
    request: Request,
    role_type: str | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> list[PlatformRoleResponse]:
    """List platform roles."""
    tenant = _tenant_context(request, db)
    if not rbac_service.user_has_permission(UUID(tenant.user_id), "platform_role.list"):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list platform roles",
        )

    roles = rbac_service.list_roles(
        role_type=role_type,
        is_active=is_active,
    )

    return [
        PlatformRoleResponse(
            id=role.id,
            name=role.name,
            display_name=role.display_name,
            description=role.description,
            role_type=role.role_type,
            permissions=role.permissions,
            is_system=role.is_system,
            is_active=role.is_active,
            created_at=role.created_at,
            updated_at=role.updated_at,
        )
        for role in roles
    ]


@router.post(
    "/roles",
    response_model=PlatformRoleResponse,
    status_code=201,
)
def create_platform_role(
    request: Request,
    role_data: PlatformRoleCreateRequest,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> PlatformRoleResponse:
    """Create a new platform role."""
    tenant = _tenant_context(request, db)
    role = rbac_service.create_role(
        actor_user_id=tenant.user_id,
        name=role_data.name,
        display_name=role_data.display_name,
        description=role_data.description,
        role_type=role_data.role_type,
        permissions=role_data.permissions,
    )

    return PlatformRoleResponse(
        id=role.id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        role_type=role.role_type,
        permissions=role.permissions,
        is_system=role.is_system,
        is_active=role.is_active,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


@router.get(
    "/roles/{role_id}",
    response_model=PlatformRoleResponse,
)
def get_platform_role(
    role_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> PlatformRoleResponse:
    """Get a platform role by ID."""
    tenant = _tenant_context(request, db)
    if not rbac_service.user_has_permission(UUID(tenant.user_id), "platform_role.read"):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read platform roles",
        )

    role = rbac_service.get_role(role_id)
    if not role:
        raise AppError(
            status=404,
            code="role_not_found",
            title="Role not found",
            detail="Platform role not found",
        )

    return PlatformRoleResponse(
        id=role.id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        role_type=role.role_type,
        permissions=role.permissions,
        is_system=role.is_system,
        is_active=role.is_active,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


@router.patch(
    "/roles/{role_id}",
    response_model=PlatformRoleResponse,
)
def update_platform_role(
    role_id: UUID,
    request: Request,
    role_data: PlatformRoleUpdateRequest,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> PlatformRoleResponse:
    """Update a platform role."""
    tenant = _tenant_context(request)
    role = rbac_service.update_role(
        actor_user_id=tenant.user_id,
        role_id=role_id,
        display_name=role_data.display_name,
        description=role_data.description,
        permissions=role_data.permissions,
        is_active=role_data.is_active,
    )

    return PlatformRoleResponse(
        id=role.id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        role_type=role.role_type,
        permissions=role.permissions,
        is_system=role.is_system,
        is_active=role.is_active,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


@router.delete(
    "/roles/{role_id}",
    status_code=204,
)
def delete_platform_role(
    role_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> None:
    """Delete (deactivate) a platform role."""
    tenant = _tenant_context(request)
    rbac_service.delete_role(
        actor_user_id=tenant.user_id,
        role_id=role_id,
    )


# =========================================================================
# PLATFORM PERMISSIONS
# =========================================================================


@router.get(
    "/permissions",
    response_model=list[PlatformPermissionResponse],
)
def list_platform_permissions(
    request: Request,
    category: str | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> list[PlatformPermissionResponse]:
    """List platform permissions."""
    tenant = _tenant_context(request)
    if not rbac_service.user_has_permission(UUID(tenant.user_id), "platform_permission.list"):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list platform permissions",
        )

    permissions = rbac_service.list_permissions(
        category=category,
        is_active=is_active,
    )

    return [
        PlatformPermissionResponse(
            id=p["id"],
            code=p["code"],
            name=p["name"],
            description=p["description"],
            category=p["category"],
            risk_level=p["risk_level"],
            requires_mfa=p["requires_mfa"],
            requires_dual_approval=p["requires_dual_approval"],
            is_active=p["is_active"],
        )
        for p in permissions
    ]


# =========================================================================
# PLATFORM USER ASSIGNMENTS
# =========================================================================


@router.post(
    "/users/{user_id}/roles",
    response_model=dict[str, Any],
    status_code=201,
)
def assign_role(
    user_id: UUID,
    request: Request,
    assign_data: AssignRoleRequest,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> dict[str, Any]:
    """Assign a platform role to a user."""
    tenant = _tenant_context(request)
    result = rbac_service.assign_role(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        role_id=assign_data.role_id,
        expires_at=assign_data.expires_at,
    )
    return result


@router.delete(
    "/users/{user_id}/roles/{role_id}",
    status_code=204,
)
def revoke_role(
    user_id: UUID,
    role_id: UUID,
    request: Request,
    revoke_data: RevokeRoleRequest,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> None:
    """Revoke a platform role from a user."""
    tenant = _tenant_context(request)
    rbac_service.revoke_role(
        actor_user_id=tenant.user_id,
        user_id=user_id,
        role_id=role_id,
        reason=revoke_data.reason,
    )


@router.get(
    "/users/{user_id}/roles",
    response_model=list[PlatformUserAssignmentResponse],
)
def list_user_roles(
    user_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> list[PlatformUserAssignmentResponse]:
    """List all active platform role assignments for a user."""
    tenant = _tenant_context(request)
    if not rbac_service.user_has_permission(UUID(tenant.user_id), "platform_role.list_assignments"):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list role assignments",
        )

    assignments = rbac_service.list_user_assignments(user_id)
    return [
        PlatformUserAssignmentResponse(
            id=a["id"],
            user_id=a["user_id"],
            role_id=a["role_id"],
            role_name=a["role_name"],
            role_type=a["role_type"],
            status=a["status"],
            assigned_at=a["assigned_at"],
            expires_at=a["expires_at"],
        )
        for a in assignments
    ]


@router.get(
    "/users/{user_id}/permissions",
    response_model=list[PermissionResponse],
)
def check_user_permissions(
    user_id: UUID,
    request: Request,
    permissions: list[str] = Query(...),
    db: Session = Depends(get_session),
    rbac_service: RBACService = Depends(get_rbac_service),
) -> list[PermissionResponse]:
    """Check if a user has specific platform permissions."""
    tenant = _tenant_context(request)
    if not rbac_service.user_has_permission(UUID(tenant.user_id), "platform_permission.check"):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot check platform permissions",
        )

    results = []
    for perm in permissions:
        has_perm = rbac_service.user_has_permission(user_id=user_id, permission=perm)
        results.append(PermissionResponse(permission=perm, has_permission=has_perm))

    return results
