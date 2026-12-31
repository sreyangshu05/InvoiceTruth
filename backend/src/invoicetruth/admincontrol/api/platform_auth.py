"""Independent OIDC login and opaque sessions for platform staff."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
from base64 import urlsafe_b64encode
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID

from authlib.integrations.starlette_client import OAuth
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.api.dependencies import require_platform_staff_session
from invoicetruth.admincontrol.domain.models import (
    AdministrativeAuditEvent,
    AdministrativeSession,
    PlatformRole,
    PlatformStaffIdentity,
    PlatformUserAssignment,
)
from invoicetruth.core.config import Settings, get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import OidcLoginTransaction, User
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin/auth", tags=["platform-staff-auth"])
logger = logging.getLogger(__name__)
TRANSACTION_COOKIE = "invoicetruth_platform_oidc_transaction"
TRANSACTION_TTL = timedelta(minutes=10)


class PlatformStaffSessionResponse(BaseModel):
    authenticated: bool
    user_id: UUID | None = None
    roles: list[str] = []


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    return settings if settings is not None else get_settings()


def _oidc_client(settings: Settings):
    if not all(
        (
            settings.platform_oidc_issuer,
            settings.platform_oidc_client_id,
            settings.platform_oidc_client_secret,
        )
    ):
        raise AppError(
            status=503,
            code="platform_identity_provider_not_configured",
            title="Platform sign-in unavailable",
            detail="Platform staff sign-in is not configured.",
        )
    oauth = OAuth()
    oauth.register(
        name="invoicetruth_platform",
        client_id=settings.platform_oidc_client_id,
        client_secret=settings.platform_oidc_client_secret,
        server_metadata_url=(
            settings.platform_oidc_issuer.rstrip("/") + "/.well-known/openid-configuration"
        ),
        client_kwargs={"scope": "openid profile email", "code_challenge_method": "S256"},
    )
    return oauth.create_client("invoicetruth_platform")


def _transaction_cipher(settings: Settings) -> Fernet:
    material = hashlib.sha256(
        b"invoicetruth-platform-oidc-transaction:" + settings.session_secret.encode("utf-8")
    ).digest()
    return Fernet(urlsafe_b64encode(material))


def _login_rejected() -> AppError:
    return AppError(
        status=401,
        code="platform_authentication_failed",
        title="Platform sign-in failed",
        detail="Platform staff authentication could not be completed.",
    )


def _cookie_kwargs(settings: Settings) -> dict[str, object]:
    return {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/api/v1/admin/auth/oidc/callback",
        "max_age": int(TRANSACTION_TTL.total_seconds()),
    }


@router.get("/oidc/login")
async def start_platform_login(
    request: Request,
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    client = _oidc_client(settings)
    request.scope["session"] = {}
    try:
        redirect = await client.authorize_redirect(request, settings.platform_oidc_redirect_uri)
    except Exception as exc:
        raise AppError(
            status=503,
            code="platform_identity_provider_unavailable",
            title="Platform sign-in unavailable",
            detail="The platform identity provider is not available.",
        ) from exc
    state = parse_qs(urlparse(redirect.headers["location"]).query).get("state", [None])[0]
    if not state:
        raise AppError(
            status=503,
            code="platform_identity_provider_error",
            title="Platform sign-in unavailable",
            detail="The platform identity provider could not start sign-in.",
        )
    binding = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    db.add(
        OidcLoginTransaction(
            state_digest=_digest(state),
            browser_binding_digest=_digest(binding),
            session_data={
                "ciphertext": _transaction_cipher(settings)
                .encrypt(json.dumps(dict(request.session)).encode("utf-8"))
                .decode("ascii")
            },
            created_at=now,
            expires_at=now + TRANSACTION_TTL,
        )
    )
    db.commit()
    redirect.set_cookie(key=TRANSACTION_COOKIE, value=binding, **_cookie_kwargs(settings))
    return redirect


@router.get("/oidc/callback")
async def complete_platform_login(
    request: Request,
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    state = request.query_params.get("state", "")
    binding = request.cookies.get(TRANSACTION_COOKIE, "")
    if not state or not binding:
        raise _login_rejected()
    now = datetime.now(UTC)
    transaction = db.execute(
        update(OidcLoginTransaction)
        .where(
            OidcLoginTransaction.state_digest == _digest(state),
            OidcLoginTransaction.browser_binding_digest == _digest(binding),
            OidcLoginTransaction.consumed_at.is_(None),
            OidcLoginTransaction.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(OidcLoginTransaction.session_data)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if transaction is None:
        db.rollback()
        raise _login_rejected()
    db.commit()
    try:
        ciphertext = transaction.get("ciphertext")
        if not isinstance(ciphertext, str):
            raise _login_rejected()
        state_data = json.loads(_transaction_cipher(settings).decrypt(ciphertext.encode("ascii")))
        if not isinstance(state_data, dict):
            raise _login_rejected()
        request.scope["session"] = state_data
        token = await _oidc_client(settings).authorize_access_token(request, leeway=60)
        claims = token.get("userinfo") or await _oidc_client(settings).userinfo(token=token)
    except (InvalidToken, ValueError, TypeError) as exc:
        logger.warning(
            "Platform OIDC callback failed claim/session processing (%s)", type(exc).__name__
        )
        db.rollback()
        raise _login_rejected() from exc
    except Exception as exc:
        logger.warning("Platform OIDC callback failed provider processing (%s)", type(exc).__name__)
        db.rollback()
        raise _login_rejected() from exc

    if not isinstance(claims, Mapping):
        raise _login_rejected()
    issuer = claims.get("iss")
    subject = claims.get("sub")
    amr = claims.get("amr")
    assurance = (
        set(value for value in amr if isinstance(value, str)) if isinstance(amr, list) else set()
    )
    if (
        issuer != settings.platform_oidc_issuer
        or not isinstance(subject, str)
        or not subject
        or len(subject) > 255
        or not settings.required_platform_oidc_amr.intersection(assurance)
    ):
        raise _login_rejected()

    identity = db.scalar(
        select(PlatformStaffIdentity).where(
            PlatformStaffIdentity.issuer == issuer,
            PlatformStaffIdentity.subject == subject,
            PlatformStaffIdentity.status == "active",
        )
    )
    user = (
        db.scalar(
            select(User).where(
                User.id == identity.user_id,
                User.account_status == "active",
                User.is_deleted.is_(False),
            )
        )
        if identity is not None
        else None
    )
    role_ids = list(
        db.scalars(
            select(PlatformRole.id)
            .join(PlatformUserAssignment, PlatformUserAssignment.role_id == PlatformRole.id)
            .where(
                PlatformUserAssignment.user_id == identity.user_id if identity else False,
                PlatformUserAssignment.status == "active",
                PlatformUserAssignment.revoked_at.is_(None),
                or_(
                    PlatformUserAssignment.expires_at.is_(None),
                    PlatformUserAssignment.expires_at > now,
                ),
                PlatformRole.is_active.is_(True),
            )
        ).all()
    )
    if user is None or not role_ids:
        raise _login_rejected()

    raw_session = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_urlsafe(32)
    session = AdministrativeSession(
        user_id=user.id,
        session_digest=_digest(raw_session),
        csrf_digest=_digest(raw_csrf),
        elevated_role_ids=[str(role_id) for role_id in role_ids],
        mfa_verified=True,
        mfa_verified_at=now,
        mfa_method=next(iter(assurance.intersection(settings.required_platform_oidc_amr))),
        status="active",
        created_at=now,
        last_seen_at=now,
        idle_expires_at=now + timedelta(minutes=settings.platform_session_idle_minutes),
        absolute_expires_at=now + timedelta(hours=settings.platform_session_absolute_hours),
        user_agent=(request.headers.get("user-agent") or "")[:1024] or None,
        ip_address=request.client.host if request.client else None,
    )
    db.add(session)
    db.flush()
    db.add(
        AdministrativeAuditEvent(
            event_type="administrative_session.created",
            outcome="success",
            actor_user_id=user.id,
            actor_type="platform_admin",
            resource_type="administrative_session",
            resource_id=session.id,
            correlation_id=str(getattr(request.state, "correlation_id", "platform-login"))[:64],
            details={"mfa_method": session.mfa_method, "role_count": len(role_ids)},
        )
    )
    db.commit()

    response = RedirectResponse(settings.web_origin.rstrip("/") + "/admin", status_code=303)
    response.set_cookie(
        key=settings.platform_session_cookie_name,
        value=raw_session,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/api/v1/admin",
        max_age=int(timedelta(hours=settings.platform_session_absolute_hours).total_seconds()),
    )
    response.set_cookie(
        key=settings.platform_csrf_cookie_name,
        value=raw_csrf,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="strict",
        path="/api/v1/admin",
        max_age=int(timedelta(hours=settings.platform_session_absolute_hours).total_seconds()),
    )
    response.delete_cookie(TRANSACTION_COOKIE, path="/api/v1/admin/auth/oidc/callback")
    return response


@router.get("/session", response_model=PlatformStaffSessionResponse)
def platform_session(
    request: Request,
    db: Session = Depends(get_session),
) -> PlatformStaffSessionResponse:
    try:
        context = require_platform_staff_session(request, db)
    except AppError:
        return PlatformStaffSessionResponse(authenticated=False)
    assignment_rows = (
        db.execute(
            select(PlatformRole.name)
            .join(PlatformUserAssignment, PlatformUserAssignment.role_id == PlatformRole.id)
            .where(
                PlatformUserAssignment.user_id == UUID(context.user_id),
                PlatformUserAssignment.status == "active",
                PlatformRole.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    return PlatformStaffSessionResponse(
        authenticated=True,
        user_id=UUID(context.user_id),
        roles=sorted(set(assignment_rows)),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def platform_logout(
    request: Request,
    response: Response,
    context=Depends(require_platform_staff_session),
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    session = db.get(AdministrativeSession, UUID(context.session_id))
    csrf = request.cookies.get(settings.platform_csrf_cookie_name, "")
    supplied = request.headers.get("x-csrf-token", "")
    if session is None or not csrf or not secrets.compare_digest(csrf, supplied):
        raise AppError(
            status=403,
            code="csrf_validation_failed",
            title="Request rejected",
            detail="The security token is invalid.",
        )
    if not secrets.compare_digest(_digest(csrf), session.csrf_digest):
        raise AppError(
            status=403,
            code="csrf_validation_failed",
            title="Request rejected",
            detail="The security token is invalid.",
        )
    now = datetime.now(UTC)
    session.status = "revoked"
    session.revoked_at = now
    session.revocation_reason = "staff_logout"
    db.add(
        AdministrativeAuditEvent(
            event_type="administrative_session.revoked",
            outcome="success",
            actor_user_id=UUID(context.user_id),
            actor_type="platform_admin",
            resource_type="administrative_session",
            resource_id=session.id,
            correlation_id=str(getattr(request.state, "correlation_id", "platform-logout"))[:64],
            reason_code="staff_logout",
        )
    )
    db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(settings.platform_session_cookie_name, path="/api/v1/admin")
    response.delete_cookie(settings.platform_csrf_cookie_name, path="/api/v1/admin")
    return response
