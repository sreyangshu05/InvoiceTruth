"""Authentication boundary for platform-staff routes."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Depends, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.domain.models import (
    AdministrativeSession,
    PlatformRole,
    PlatformStaffIdentity,
    PlatformUserAssignment,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import User
from invoicetruth.db.session import get_session


@dataclass(frozen=True)
class PlatformStaffContext:
    session_id: str
    user_id: str
    organization_id: str | None = None


def _unauthenticated() -> AppError:
    return AppError(
        status=401,
        code="platform_staff_session_required",
        title="Platform staff sign-in required",
        detail="A verified platform staff session is required.",
    )


def require_platform_staff_session(
    request: Request,
    db: Session = Depends(get_session),
) -> PlatformStaffContext:
    """Resolve the independent admin cookie and recheck live staff grants."""
    settings = getattr(request.app.state, "settings", None) or get_settings()
    raw_session = request.cookies.get(settings.platform_session_cookie_name, "")
    if not raw_session or len(raw_session) > 256:
        raise _unauthenticated()
    digest = hashlib.sha256(raw_session.encode("utf-8")).hexdigest()
    now = datetime.now(UTC)
    admin_session = db.scalar(
        select(AdministrativeSession).where(
            AdministrativeSession.session_digest == digest,
            AdministrativeSession.status == "active",
            AdministrativeSession.mfa_verified.is_(True),
            AdministrativeSession.revoked_at.is_(None),
            AdministrativeSession.idle_expires_at > now,
            AdministrativeSession.absolute_expires_at > now,
        )
    )
    if admin_session is None:
        raise _unauthenticated()
    user = db.scalar(
        select(User).where(
            User.id == admin_session.user_id,
            User.account_status == "active",
            User.is_deleted.is_(False),
        )
    )
    active_assignment = db.scalar(
        select(PlatformUserAssignment.id)
        .join(PlatformRole, PlatformRole.id == PlatformUserAssignment.role_id)
        .where(
            PlatformUserAssignment.user_id == admin_session.user_id,
            PlatformUserAssignment.status == "active",
            PlatformUserAssignment.revoked_at.is_(None),
            or_(
                PlatformUserAssignment.expires_at.is_(None), PlatformUserAssignment.expires_at > now
            ),
            PlatformRole.is_active.is_(True),
        )
        .limit(1)
    )
    active_staff_identity = db.scalar(
        select(PlatformStaffIdentity.id).where(
            PlatformStaffIdentity.user_id == admin_session.user_id,
            PlatformStaffIdentity.status == "active",
        )
    )
    if user is None or active_assignment is None or active_staff_identity is None:
        raise _unauthenticated()
    if request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        csrf = request.cookies.get(settings.platform_csrf_cookie_name, "")
        supplied = request.headers.get("x-csrf-token", "")
        if (
            not csrf
            or not supplied
            or not hmac.compare_digest(csrf, supplied)
            or not hmac.compare_digest(
                hashlib.sha256(csrf.encode("utf-8")).hexdigest(), admin_session.csrf_digest
            )
        ):
            raise AppError(
                status=403,
                code="csrf_validation_failed",
                title="Request rejected",
                detail="The security token is invalid.",
            )

    admin_session.last_seen_at = now
    admin_session.idle_expires_at = min(
        now + timedelta(minutes=settings.platform_session_idle_minutes),
        admin_session.absolute_expires_at,
    )
    db.commit()
    context = PlatformStaffContext(session_id=str(admin_session.id), user_id=str(user.id))
    request.state.platform_staff_context = context
    return context
