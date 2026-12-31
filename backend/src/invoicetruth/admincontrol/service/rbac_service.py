"""AdminControl RBAC Service.

P17-005 — Platform Role-Based Access Control Architecture.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.domain.models import (
    PlatformPermission,
    PlatformRole,
    PlatformUserAssignment,
)
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import User


class RBACService:
    """Platform-level RBAC service for administrative access control."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # PLATFORM ROLES
    # =========================================================================

    def create_role(
        self,
        actor_user_id: UUID,
        name: str,
        display_name: str,
        description: str | None,
        role_type: str,
        permissions: list[str],
    ) -> PlatformRole:
        """Create a new platform role."""
        if not self.user_has_permission(actor_user_id, "platform_role.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create platform roles",
            )

        # Validate permissions exist
        existing_perms = self._session.scalars(
            select(PlatformPermission.code).where(PlatformPermission.code.in_(permissions))
        ).all()
        invalid_perms = set(permissions) - set(existing_perms)
        if invalid_perms:
            raise AppError(
                status=400,
                code="invalid_permissions",
                title="Invalid permissions",
                detail=f"Unknown permissions: {', '.join(invalid_perms)}",
            )

        # Check name uniqueness
        existing = self._session.scalar(select(PlatformRole).where(PlatformRole.name == name))
        if existing:
            raise AppError(
                status=409,
                code="role_name_conflict",
                title="Role name conflict",
                detail="A role with this name already exists",
            )

        role = PlatformRole(
            name=name,
            display_name=display_name,
            description=description,
            role_type=role_type,
            permissions=permissions,
            is_system=False,
            is_active=True,
        )
        self._session.add(role)
        self._session.flush()

        return role

    def get_role(self, role_id: UUID) -> PlatformRole | None:
        """Get platform role by ID."""
        return self._session.get(PlatformRole, role_id)

    def list_roles(
        self,
        role_type: str | None = None,
        is_active: bool | None = None,
    ) -> list[PlatformRole]:
        """List platform roles."""
        query = select(PlatformRole)
        if role_type:
            query = query.where(PlatformRole.role_type == role_type)
        if is_active is not None:
            query = query.where(PlatformRole.is_active.is_(is_active))
        query = query.order_by(PlatformRole.role_type, PlatformRole.display_name)
        return list(self._session.scalars(query).all())

    def update_role(
        self,
        actor_user_id: UUID,
        role_id: UUID,
        display_name: str | None = None,
        description: str | None = None,
        permissions: list[str] | None = None,
        is_active: bool | None = None,
    ) -> PlatformRole:
        """Update a platform role."""
        if not self.user_has_permission(actor_user_id, "platform_role.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update platform roles",
            )

        role = self._session.get(PlatformRole, role_id)
        if not role:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Platform role not found",
            )

        if role.is_system:
            raise AppError(
                status=400,
                code="cannot_modify_system_role",
                title="Cannot modify system role",
                detail="System roles cannot be modified",
            )

        if display_name is not None:
            role.display_name = display_name
        if description is not None:
            role.description = description
        if permissions is not None:
            # Validate permissions exist
            existing_perms = self._session.scalars(
                select(PlatformPermission.code).where(PlatformPermission.code.in_(permissions))
            ).all()
            invalid_perms = set(permissions) - set(existing_perms)
            if invalid_perms:
                raise AppError(
                    status=400,
                    code="invalid_permissions",
                    title="Invalid permissions",
                    detail=f"Unknown permissions: {', '.join(invalid_perms)}",
                )
            role.permissions = permissions
        if is_active is not None:
            role.is_active = is_active

        role.updated_at = datetime.now(UTC)
        self._session.flush()

        return role

    def delete_role(self, actor_user_id: UUID, role_id: UUID) -> None:
        """Delete a platform role (soft delete by deactivating)."""
        if not self.user_has_permission(actor_user_id, "platform_role.delete"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete platform roles",
            )

        role = self._session.get(PlatformRole, role_id)
        if not role:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Platform role not found",
            )

        if role.is_system:
            raise AppError(
                status=400,
                code="cannot_delete_system_role",
                title="Cannot delete system role",
                detail="System roles cannot be deleted",
            )

        # Check for active assignments
        from invoicetruth.admincontrol.domain.models import PlatformUserAssignment

        active_assignments = self._session.scalar(
            select(PlatformUserAssignment.id).where(
                PlatformUserAssignment.role_id == role_id,
                PlatformUserAssignment.status == "active",
            )
        )
        if active_assignments:
            raise AppError(
                status=400,
                code="role_has_active_assignments",
                title="Role has active assignments",
                detail="Cannot delete role with active user assignments",
            )

        role.is_active = False
        role.updated_at = datetime.now(UTC)
        self._session.flush()

    # =========================================================================
    # PLATFORM PERMISSIONS
    # =========================================================================

    def create_permission(
        self,
        actor_user_id: UUID,
        code: str,
        name: str,
        description: str | None,
        category: str,
        risk_level: str = "low",
        requires_mfa: bool = False,
        requires_dual_approval: bool = False,
    ) -> dict[str, Any]:
        """Create a platform permission."""
        # This would typically be done via migration/seeding, not API
        # Included for completeness
        from invoicetruth.admincontrol.domain.models import PlatformPermission

        if not self.user_has_permission(actor_user_id, "platform_permission.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create platform permissions",
            )

        existing = self._session.scalar(
            select(PlatformPermission).where(PlatformPermission.code == code)
        )
        if existing:
            raise AppError(
                status=409,
                code="permission_exists",
                title="Permission exists",
                detail="Permission with this code already exists",
            )

        perm = PlatformPermission(
            code=code,
            name=name,
            description=description,
            category=category,
            risk_level=risk_level,
            requires_mfa=requires_mfa,
            requires_dual_approval=requires_dual_approval,
        )
        self._session.add(perm)
        self._session.flush()

        return {"id": str(perm.id), "code": perm.code}

    def list_permissions(
        self,
        category: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        """List platform permissions."""
        query = select(PlatformPermission)
        if category:
            query = query.where(PlatformPermission.category == category)
        if is_active is not None:
            query = query.where(PlatformPermission.is_active.is_(is_active))
        query = query.order_by(PlatformPermission.category, PlatformPermission.code)

        perms = self._session.scalars(query).all()
        return [
            {
                "id": str(p.id),
                "code": p.code,
                "name": p.name,
                "description": p.description,
                "category": p.category,
                "risk_level": p.risk_level,
                "requires_mfa": p.requires_mfa,
                "requires_dual_approval": p.requires_dual_approval,
                "is_active": p.is_active,
            }
            for p in perms
        ]

    # =========================================================================
    # PLATFORM USER ASSIGNMENTS
    # =========================================================================

    def assign_role(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        role_id: UUID,
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Assign a platform role to a user."""
        if not self.user_has_permission(actor_user_id, "platform_role.assign"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot assign platform roles",
            )

        # Validate user exists
        user = self._session.get(User, user_id)
        if not user:
            raise AppError(
                status=404,
                code="user_not_found",
                title="User not found",
                detail="User not found",
            )

        # Validate role exists and is active
        role = self._session.get(PlatformRole, role_id)
        if not role or not role.is_active:
            raise AppError(
                status=404,
                code="role_not_found",
                title="Role not found",
                detail="Platform role not found or inactive",
            )

        # Check for existing assignment
        existing = self._session.scalar(
            select(PlatformUserAssignment).where(
                PlatformUserAssignment.user_id == user_id,
                PlatformUserAssignment.role_id == role_id,
            )
        )
        if existing:
            if existing.status == "active":
                raise AppError(
                    status=409,
                    code="assignment_exists",
                    title="Assignment exists",
                    detail="User already has this role assigned",
                )
            # Reactivate if revoked/suspended
            existing.status = "active"
            existing.expires_at = None
            existing.revoked_at = None
            existing.revoked_by_user_id = None
            existing.revocation_reason = None
            existing.assigned_by_user_id = UUID(
                "00000000-0000-0000-0000-000000000000"
            )  # Would be actual actor
            existing.assigned_at = datetime.now(UTC)
            self._session.flush()
            return {"id": str(existing.id), "status": "reactivated"}

        assignment = PlatformUserAssignment(
            user_id=user_id,
            role_id=role_id,
            status="active",
            assigned_by_user_id=UUID(
                "00000000-0000-0000-0000-000000000000"
            ),  # Would be actual actor
            expires_at=expires_at,
        )
        self._session.add(assignment)
        self._session.flush()

        return {"id": str(assignment.id), "status": "assigned"}

    def revoke_role(
        self,
        actor_user_id: UUID,
        user_id: UUID,
        role_id: UUID,
        reason: str,
    ) -> None:
        """Revoke a platform role from a user."""
        if not self.user_has_permission(actor_user_id, "platform_role.revoke"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke platform roles",
            )

        assignment = self._session.scalar(
            select(PlatformUserAssignment).where(
                PlatformUserAssignment.user_id == user_id,
                PlatformUserAssignment.role_id == role_id,
                PlatformUserAssignment.status == "active",
            )
        )

        if not assignment:
            raise AppError(
                status=404,
                code="assignment_not_found",
                title="Assignment not found",
                detail="Active role assignment not found",
            )

        assignment.status = "revoked"
        assignment.revoked_at = datetime.now(UTC)
        assignment.revoked_by_user_id = UUID(
            "00000000-0000-0000-0000-000000000000"
        )  # Would be actual actor
        assignment.revocation_reason = reason
        self._session.flush()

    def list_user_assignments(self, user_id: UUID) -> list[dict[str, Any]]:
        """List all active platform role assignments for a user."""
        assignments = self._session.scalars(
            select(PlatformUserAssignment).where(
                PlatformUserAssignment.user_id == user_id,
                PlatformUserAssignment.status == "active",
            )
        ).all()

        return [
            {
                "id": str(a.id),
                "role_id": str(a.role_id),
                "role_name": a.role.name if a.role else None,
                "role_type": a.role.role_type if a.role else None,
                "status": a.status,
                "assigned_at": a.assigned_at.isoformat() if a.assigned_at else None,
                "expires_at": a.expires_at.isoformat() if a.expires_at else None,
            }
            for a in assignments
        ]

    def get_user_permissions(self, user_id: UUID) -> list[str]:
        """Get all effective platform permissions for a user."""
        now = datetime.now(UTC)
        assignments = self._session.scalars(
            select(PlatformUserAssignment).where(
                PlatformUserAssignment.user_id == user_id,
                PlatformUserAssignment.status == "active",
                PlatformUserAssignment.revoked_at.is_(None),
                (PlatformUserAssignment.expires_at.is_(None))
                | (PlatformUserAssignment.expires_at > now),
            )
        ).all()

        permissions = set()
        for assignment in assignments:
            if assignment.role and assignment.role.is_active:
                permissions.update(assignment.role.permissions)

        return list(permissions)

    def user_has_permission(self, user_id: UUID, permission: str) -> bool:
        """Check if user has a specific platform permission."""
        permissions = self.get_user_permissions(user_id)
        return permission in permissions
