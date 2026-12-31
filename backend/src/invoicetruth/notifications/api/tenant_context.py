"""Authenticated tenant and CSRF context for notification routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _authenticated_context
from invoicetruth.core.errors import AppError
from invoicetruth.identity.tenant_context import TenantContextError, resolve_tenant_context


def notification_tenant_context(
    request: Request,
    db: Session,
    organization_id: UUID | None = None,
    *,
    mutation: bool = False,
):
    """Resolve a notification tenant from the authenticated session."""
    session = _authenticated_context(request, db, mutation=mutation)
    selected_organization_id = organization_id
    if selected_organization_id is None and session.organization_id:
        try:
            selected_organization_id = UUID(session.organization_id)
        except ValueError:
            selected_organization_id = None
    if selected_organization_id is None:
        raise AppError(
            status=409,
            code="organization_context_required",
            title="Choose an organization",
            detail="Select an organization before accessing organization notifications.",
        )

    try:
        return resolve_tenant_context(
            session_context=session,
            requested_organization_id=selected_organization_id,
            db=db,
        )
    except TenantContextError as exc:
        raise AppError(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
        ) from exc


def notification_mutation_context(request: Request, db: Session):
    """Resolve notification tenant and validate the session CSRF token."""
    return notification_tenant_context(request, db, mutation=True)
