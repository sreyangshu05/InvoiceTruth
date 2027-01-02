from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.config import Settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import BrowserSession, User

_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionContext:
    session_id: str
    user_id: str | None
    organization_id: str | None


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def csrf_cookie_name(settings: Settings) -> str:
    del settings
    return "invoicetruth_session_csrf"


def cookie_kwargs(settings: Settings) -> dict[str, object]:
    return {
        "key": settings.session_cookie_name,
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }


def read_session_id(request: Request, settings: Settings) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(csrf_cookie_name(settings), path="/")


def set_session_cookies(
    response: Response,
    *,
    session_secret: str,
    csrf_secret: str,
    settings: Settings,
) -> None:
    response.set_cookie(
        **cookie_kwargs(settings),
        value=session_secret,
        max_age=settings.session_absolute_hours * 60 * 60,
    )
    response.set_cookie(
        key=csrf_cookie_name(settings),
        value=csrf_secret,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
        max_age=settings.session_absolute_hours * 60 * 60,
    )


def create_browser_session(
    db: Session,
    *,
    user: User,
    organization_id: UUID | None,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[BrowserSession, str, str]:
    issued_at = now or datetime.now(UTC)
    raw_session = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_urlsafe(32)
    absolute_expiry = issued_at + timedelta(hours=settings.session_absolute_hours)
    idle_expiry = min(issued_at + timedelta(minutes=settings.session_idle_minutes), absolute_expiry)
    record = BrowserSession(
        user_id=user.id,
        organization_id=organization_id,
        session_digest=_digest(raw_session),
        csrf_digest=_digest(raw_csrf),
        created_at=issued_at,
        last_seen_at=issued_at,
        idle_expires_at=idle_expiry,
        absolute_expires_at=absolute_expiry,
    )
    db.add(record)
    db.flush()
    return record, raw_session, raw_csrf


def rotate_browser_session(
    db: Session,
    *,
    current_session: BrowserSession,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[str, str]:
    """Rotate session and CSRF tokens to prevent session fixation on privilege changes."""
    rotated_at = now or datetime.now(UTC)
    new_raw_session = secrets.token_urlsafe(32)
    new_raw_csrf = secrets.token_urlsafe(32)
    expires_at = _as_utc(current_session.absolute_expires_at)
    current_session.session_digest = _digest(new_raw_session)
    current_session.csrf_digest = _digest(new_raw_csrf)
    current_session.last_seen_at = rotated_at
    current_session.idle_expires_at = min(
        rotated_at + timedelta(minutes=settings.session_idle_minutes),
        expires_at,
    )
    db.flush()
    return new_raw_session, new_raw_csrf


def require_authenticated_session(
    session_id: str | None,
    *,
    db: Session,
    settings: Settings,
    now: datetime | None = None,
) -> SessionContext:
    if not session_id or len(session_id) > 256:
        raise _authentication_required()
    current = now or datetime.now(UTC)
    statement = (
        select(BrowserSession, User)
        .join(User, User.id == BrowserSession.user_id)
        .where(
            BrowserSession.session_digest == _digest(session_id),
            BrowserSession.revoked_at.is_(None),
            BrowserSession.idle_expires_at > current,
            BrowserSession.absolute_expires_at > current,
            User.account_status == "active",
            User.is_deleted.is_(False),
        )
    )
    result = db.execute(statement).one_or_none()
    if result is None:
        raise _authentication_required()

    record, user = result
    expires_at = _as_utc(record.absolute_expires_at)
    record.last_seen_at = current
    record.idle_expires_at = min(
        current + timedelta(minutes=settings.session_idle_minutes), expires_at
    )
    db.commit()
    return SessionContext(
        session_id=str(record.id),
        user_id=str(user.id),
        organization_id=str(record.organization_id) if record.organization_id else None,
    )


def verify_csrf_request(
    request: Request,
    *,
    session: BrowserSession,
    settings: Settings,
) -> None:
    origin = request.headers.get("origin")
    if origin != settings.web_origin:
        _logger.warning("CSRF validation failed: origin mismatch")
        raise _csrf_rejected()
    cookie_value = request.cookies.get(csrf_cookie_name(settings), "")
    header_value = request.headers.get("x-csrf-token", "")
    if (
        not cookie_value
        or not header_value
        or not hmac.compare_digest(cookie_value, header_value)
        or not hmac.compare_digest(_digest(cookie_value), session.csrf_digest)
    ):
        _logger.warning("CSRF validation failed: token mismatch")
        raise _csrf_rejected()


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _authentication_required() -> AppError:
    return AppError(
        status=401,
        code="authentication_required",
        title="Authentication required",
        detail="A valid session is required.",
    )


def _csrf_rejected() -> AppError:
    return AppError(
        status=403,
        code="csrf_validation_failed",
        title="Request rejected",
        detail="The request could not be validated.",
    )
