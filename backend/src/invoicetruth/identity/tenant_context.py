"""Tenant context for multi-tenant authorization.

P04-014 — Active Organization Context & Tenant-Aware Request Resolution

STATUS: Validation value object only; request/session/database resolution is not wired.

TenantContext is a server-only, request-scoped value object that represents the
verified organization context for an authenticated actor. It is constructed only
after server-side validation of:

1. The authenticated session/user
2. The user's active membership in the requested organization
3. The organization's active status

It is never derived from client-supplied values alone. Missing or invalid
context must fail closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from invoicetruth.auth.session import SessionContext
from invoicetruth.db.organization_repository import MembershipRepository


@dataclass(frozen=True)
class TenantContext:
    """Trusted tenant context for a protected request.

    Attributes:
        user_id: Stable internal user identifier.
        organization_id: Stable internal organization identifier.
        organization_slug: URL-safe organization selector (display only).
        role: Role assigned to the user within this organization.
        membership_id: Stable internal membership identifier.
    """

    user_id: UUID
    organization_id: UUID
    organization_slug: str
    role: str
    membership_id: UUID

    @property
    def tenant_id(self) -> UUID:
        """Alias for organization_id, used by tenant-aware repositories."""
        return self.organization_id


class TenantContextError(Exception):
    """Raised when tenant context cannot be established or is invalid."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 403,
    ) -> None:
        self.code = code
        self.title = title
        self.detail = detail
        self.status = status
        super().__init__(detail)


class TenantContextResolver:
    """Resolves and validates tenant context from trusted server-side state.

    The resolver is the single source of truth for establishing tenant context.
    It does not accept client-supplied organization IDs as authorization.
    """

    def __init__(
        self,
        *,
        user_id: UUID | None,
        organization_id: UUID | None,
        organization_slug: str,
        role: str,
        membership_id: UUID | None,
    ) -> None:
        self._user_id = user_id
        self._organization_id = organization_id
        self._organization_slug = organization_slug
        self._role = role
        self._membership_id = membership_id

    def resolve(self) -> TenantContext:
        """Return the validated tenant context.

        Callers must have already verified membership and organization status
        before constructing this resolver. The resolver performs a final
        integrity check and returns an immutable context.
        """
        if self._user_id is None:
            raise TenantContextError(
                code="invalid_tenant_context",
                title="Invalid tenant context",
                detail="User identity is required for tenant context.",
                status=401,
            )
        if self._organization_id is None:
            raise TenantContextError(
                code="invalid_tenant_context",
                title="Invalid tenant context",
                detail="Organization identity is required for tenant context.",
                status=401,
            )
        if self._membership_id is None:
            raise TenantContextError(
                code="invalid_tenant_context",
                title="Invalid tenant context",
                detail="Verified membership identity is required for tenant context.",
                status=403,
            )
        if not self._organization_slug or not self._role:
            raise TenantContextError(
                code="invalid_tenant_context",
                title="Invalid tenant context",
                detail="Verified organization and role data are required for tenant context.",
                status=403,
            )
        return TenantContext(
            user_id=self._user_id,
            organization_id=self._organization_id,
            organization_slug=self._organization_slug,
            role=self._role,
            membership_id=self._membership_id,
        )


def resolve_tenant_context(
    *,
    session_context: SessionContext,
    requested_organization_id: UUID,
    db: Session,
) -> TenantContext:
    """Resolve an untrusted tenant selector through current database state."""
    try:
        user_id = UUID(session_context.user_id) if session_context.user_id else None
    except ValueError:
        user_id = None
    if user_id is None:
        raise TenantContextError(
            code="invalid_tenant_context",
            title="Invalid tenant context",
            detail="Authenticated user identity is required.",
            status=401,
        )
    try:
        selected_organization_id = (
            UUID(session_context.organization_id) if session_context.organization_id else None
        )
    except ValueError:
        selected_organization_id = None
    if selected_organization_id != requested_organization_id:
        raise TenantContextError(
            code="tenant_context_mismatch",
            title="Tenant context mismatch",
            detail="The requested organization is not the active session organization.",
            status=403,
        )

    result = MembershipRepository(db).get_verified_tenant_context_values(
        user_id=user_id,
        organization_id=requested_organization_id,
    )
    if result is None:
        raise TenantContextError(
            code="tenant_access_denied",
            title="Tenant access denied",
            detail="An active organization membership is required.",
            status=403,
        )
    user, organization, membership = result
    tenant = TenantContextResolver(
        user_id=user.id,
        organization_id=organization.id,
        organization_slug=organization.slug,
        role=membership.role,
        membership_id=membership.id,
    ).resolve()
    set_database_tenant_context(db, tenant.organization_id)
    return tenant


def set_database_tenant_context(db: Session, organization_id: UUID) -> None:
    """Set transaction-local PostgreSQL RLS context for a verified tenant.

    This must only receive an organization ID resolved from current server-side
    membership state (or a persisted job's verified tenant). `is_local=true`
    clears the value when the transaction ends, preventing pooled connections
    from carrying a tenant into a later request.
    """
    if db.get_bind().dialect.name != "postgresql":
        return
    db.execute(
        text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
        {"tenant_id": str(organization_id)},
    )
