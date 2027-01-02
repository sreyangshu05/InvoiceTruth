from __future__ import annotations

import hashlib
import json
import logging
import secrets
from base64 import urlsafe_b64encode
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlencode, urlparse
from uuid import UUID

import httpx
from authlib.integrations.starlette_client import OAuth
from cryptography.fernet import Fernet
from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from invoicetruth.auth.session import (
    clear_session_cookie,
    create_browser_session,
    read_session_id,
    require_authenticated_session,
    set_session_cookies,
    verify_csrf_request,
)
from invoicetruth.core.config import Settings, get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import (
    BrowserSession,
    IdentityAuditEvent,
    Membership,
    OidcLoginTransaction,
    Organization,
    User,
)
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
_logger = logging.getLogger(__name__)
OIDC_TRANSACTION_COOKIE = "invoicetruth_oidc_transaction"
OIDC_TRANSACTION_LIFETIME = timedelta(minutes=10)


class SessionResponse(BaseModel):
    authenticated: bool
    user_id: UUID | None = None
    organization_id: UUID | None = None


class OrganizationSwitchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: UUID


class OrganizationSwitchResponse(BaseModel):
    organization_id: UUID


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _oidc_transaction_cipher(settings: Settings) -> Fernet:
    key_material = hashlib.sha256(
        b"invoicetruth-oidc-transaction:" + settings.session_secret.encode("utf-8")
    ).digest()
    return Fernet(urlsafe_b64encode(key_material))


def _settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    return settings if settings is not None else get_settings()


def _safe_local_path(value: str | None) -> str:
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value:
        return "/"
    parsed = urlparse(value)
    if parsed.scheme or parsed.netloc or any(ord(character) < 32 for character in value):
        return "/"
    return value


def _satisfies_mfa_assurance(claims: object, required_amr: frozenset[str]) -> bool:
    if not required_amr:
        return True
    if not isinstance(claims, Mapping):
        return False
    amr = claims.get("amr")
    return isinstance(amr, list) and bool(
        required_amr.intersection(method for method in amr if isinstance(method, str))
    )


def _oidc_client(settings: Settings, *, keycloak_metadata_fallback: bool = False):
    if not settings.oidc_issuer or not settings.oidc_client_id or not settings.oidc_client_secret:
        raise AppError(
            status=503,
            code="identity_provider_not_configured",
            title="Sign in unavailable",
            detail="Sign in is not configured.",
        )
    oauth = OAuth()
    issuer = settings.oidc_issuer.rstrip("/")
    registration: dict[str, object] = {
        "name": "invoicetruth",
        "client_id": settings.oidc_client_id,
        "client_secret": settings.oidc_client_secret,
        "client_kwargs": {
            "scope": "openid email profile",
            "code_challenge_method": "S256",
        },
    }
    if keycloak_metadata_fallback:
        parsed_issuer = urlparse(issuer)
        realm_path = parsed_issuer.path.rstrip("/")
        if not parsed_issuer.scheme or not parsed_issuer.netloc or "/realms/" not in realm_path:
            raise ValueError("Keycloak fallback requires a realm issuer URL")
        endpoint = issuer + "/protocol/openid-connect"
        registration["server_metadata"] = {
            "issuer": issuer,
            "authorization_endpoint": endpoint + "/auth",
            "token_endpoint": endpoint + "/token",
            "userinfo_endpoint": endpoint + "/userinfo",
            "jwks_uri": endpoint + "/certs",
        }
    else:
        registration["server_metadata_url"] = issuer + "/.well-known/openid-configuration"
    oauth.register(**registration)
    return oauth.create_client("invoicetruth")


def _keycloak_discovery_unavailable(exc: Exception) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code >= 500
    return isinstance(exc, httpx.RequestError)


def _browser_binding_cookie_kwargs(settings: Settings) -> dict[str, object]:
    return {
        "key": OIDC_TRANSACTION_COOKIE,
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/api/v1/auth/oidc/callback",
        "max_age": int(OIDC_TRANSACTION_LIFETIME.total_seconds()),
    }


def _audit(
    db: Session,
    *,
    event_type: str,
    outcome: str,
    request: Request,
    user: User | None = None,
) -> None:
    correlation_id = getattr(request.state, "correlation_id", "identity")
    db.add(
        IdentityAuditEvent(
            event_type=event_type,
            outcome=outcome,
            actor_user_id=user.id if user else None,
            subject_user_id=user.id if user else None,
            correlation_id=str(correlation_id)[:64],
        )
    )


def _resolve_identity(db: Session, claims: object, settings: Settings) -> User:
    if not isinstance(claims, Mapping):
        raise _login_rejected()
    issuer = claims.get("iss")
    subject = claims.get("sub")
    email = claims.get("email")
    email_verified = claims.get("email_verified")
    issuer_matches = issuer == settings.oidc_issuer
    subject_valid = isinstance(subject, str) and bool(subject) and len(subject) <= 255
    email_present = isinstance(email, str)
    if not issuer_matches or not subject_valid or not email_present or email_verified is not True:
        _logger.warning(
            "OIDC claims rejected: issuer_matches=%s subject_valid=%s "
            "email_present=%s email_verified=%s",
            issuer_matches,
            subject_valid,
            email_present,
            email_verified is True,
        )
        raise _login_rejected()
    try:
        normalized_email = validate_email(email, check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        _logger.warning("OIDC claims rejected: contact email failed format validation")
        raise _login_rejected() from exc

    user = db.scalar(
        select(User).where(
            User.external_identity_issuer == issuer,
            User.external_identity_subject == subject,
            User.is_deleted.is_(False),
        )
    )
    if user is None:
        try:
            user = User(
                email=normalized_email,
                email_lower=normalized_email,
                verification_state="verified",
                external_identity_issuer=issuer,
                external_identity_subject=subject,
            )
            db.add(user)
            db.flush()
        except Exception as exc:
            _logger.warning("OIDC account bootstrap failed (%s)", type(exc).__name__)
            db.rollback()
            user = db.scalar(
                select(User).where(
                    User.external_identity_issuer == issuer,
                    User.external_identity_subject == subject,
                    User.is_deleted.is_(False),
                )
            )
            if user is None:
                raise _login_rejected() from exc
    if user.account_status != "active":
        _logger.warning("OIDC account denied with status=%s", user.account_status)
        raise _login_rejected()
    return user


def _initial_organization_id(db: Session, user_id: UUID) -> UUID | None:
    memberships = list(
        db.scalars(
            select(Membership.organization_id)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(
                Membership.user_id == user_id,
                Membership.status == "active",
                Membership.is_deleted.is_(False),
                Organization.status == "active",
                Organization.is_deleted.is_(False),
            )
        ).all()
    )
    unique_memberships = set(memberships)
    return next(iter(unique_memberships)) if len(unique_memberships) == 1 else None


def _login_rejected() -> AppError:
    return AppError(
        status=401,
        code="authentication_failed",
        title="Sign in failed",
        detail="The sign-in could not be completed.",
    )


@router.get("/session", response_model=SessionResponse)
def current_session(
    request: Request,
    db: Session = Depends(get_session),
) -> SessionResponse:
    settings = _settings(request)
    try:
        context = require_authenticated_session(
            read_session_id(request, settings), db=db, settings=settings
        )
    except AppError as exc:
        if exc.status == 401:
            return SessionResponse(authenticated=False)
        raise
    return SessionResponse(
        authenticated=True,
        user_id=UUID(context.user_id) if context.user_id else None,
        organization_id=UUID(context.organization_id) if context.organization_id else None,
    )


@router.get("/oidc/login")
async def start_oidc_login(
    request: Request,
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    client = _oidc_client(settings)
    request.scope["session"] = {}
    request.session["invoicetruth_next"] = _safe_local_path(request.query_params.get("next"))
    try:
        redirect = await client.authorize_redirect(request, settings.oidc_redirect_uri)
    except Exception as exc:
        if _keycloak_discovery_unavailable(exc):
            try:
                fallback_client = _oidc_client(settings, keycloak_metadata_fallback=True)
                redirect = await fallback_client.authorize_redirect(
                    request, settings.oidc_redirect_uri
                )
                _logger.warning(
                    "OIDC discovery unavailable; using Keycloak authorization endpoint fallback",
                    extra={"error_class": type(exc).__name__},
                )
            except Exception as fallback_exc:
                _logger.warning(
                    "OIDC login authorization setup failed",
                    extra={"error_class": type(fallback_exc).__name__},
                )
                raise AppError(
                    status=503,
                    code="identity_provider_unavailable",
                    title="Sign in unavailable",
                    detail="Sign in is not available right now.",
                ) from fallback_exc
        else:
            _logger.warning(
                "OIDC login authorization setup failed",
                extra={"error_class": type(exc).__name__},
            )
            raise AppError(
                status=503,
                code="identity_provider_unavailable",
                title="Sign in unavailable",
                detail="Sign in is not available right now.",
            ) from exc
    state = parse_qs(urlparse(redirect.headers["location"]).query).get("state", [None])[0]
    if not state:
        raise AppError(
            status=503,
            code="identity_provider_error",
            title="Sign in unavailable",
            detail="Sign in is not available right now.",
        )
    browser_binding = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    try:
        db.add(
            OidcLoginTransaction(
                state_digest=_digest(state),
                browser_binding_digest=_digest(browser_binding),
                session_data={
                    "ciphertext": _oidc_transaction_cipher(settings)
                    .encrypt(json.dumps(dict(request.session)).encode("utf-8"))
                    .decode("ascii")
                },
                created_at=now,
                expires_at=now + OIDC_TRANSACTION_LIFETIME,
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        _logger.exception("OIDC login transaction persistence failed")
        raise AppError(
            status=503,
            code="identity_provider_unavailable",
            title="Sign in unavailable",
            detail="Sign in is not available right now.",
        ) from exc
    redirect.set_cookie(**_browser_binding_cookie_kwargs(settings), value=browser_binding)
    return redirect


@router.get("/register")
def begin_registration() -> RedirectResponse:
    """Start account registration through the configured OIDC provider.

    A verified provider identity creates the local account on first sign-in;
    this endpoint never accepts a browser-supplied identity or password.
    """
    return RedirectResponse("/api/v1/auth/oidc/login", status_code=307)


@router.get("/recovery")
def provider_recovery(request: Request) -> RedirectResponse:
    settings = _settings(request)
    recovery_url = settings.oidc_recovery_url
    if not recovery_url and settings.oidc_issuer and settings.oidc_client_id:
        query = urlencode(
            {
                "client_id": settings.oidc_client_id,
                "redirect_uri": settings.oidc_redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "prompt": "login",
            }
        )
        recovery_url = settings.oidc_issuer.rstrip("/") + "/protocol/openid-connect/auth?" + query
    if not recovery_url:
        raise AppError(
            status=503,
            code="recovery_not_configured",
            title="Recovery unavailable",
            detail="Account recovery is not configured.",
        )
    return RedirectResponse(recovery_url, status_code=303)


@router.get("/mfa")
def provider_mfa(request: Request) -> RedirectResponse:
    settings = _settings(request)
    mfa_url = settings.oidc_mfa_url
    issuer = urlparse(settings.oidc_issuer)
    if not mfa_url and issuer.hostname in {"127.0.0.1", "localhost"} and "/realms/" in issuer.path:
        mfa_url = settings.oidc_issuer.rstrip("/") + "/account/"
    if not mfa_url:
        raise AppError(
            status=503,
            code="mfa_not_configured",
            title="Multi-factor authentication unavailable",
            detail="Multi-factor authentication is not configured.",
        )
    return RedirectResponse(mfa_url, status_code=303)


@router.get("/oidc/callback")
async def complete_oidc_login(
    request: Request,
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    state = request.query_params.get("state", "")
    browser_binding = request.cookies.get(OIDC_TRANSACTION_COOKIE, "")
    if not state or not browser_binding:
        _logger.warning("OIDC callback rejected: missing state or browser binding cookie")
        raise _login_rejected()

    now = datetime.now(UTC)
    transaction_data = db.execute(
        update(OidcLoginTransaction)
        .where(
            OidcLoginTransaction.state_digest == _digest(state),
            OidcLoginTransaction.browser_binding_digest == _digest(browser_binding),
            OidcLoginTransaction.consumed_at.is_(None),
            OidcLoginTransaction.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(OidcLoginTransaction.session_data)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if transaction_data is None:
        db.rollback()
        _logger.warning(
            "OIDC callback rejected: transaction not found, expired, or already consumed"
        )
        raise _login_rejected()
    db.commit()

    failure_stage = "transaction_validation"
    try:
        ciphertext = transaction_data.get("ciphertext")
        if not isinstance(ciphertext, str):
            raise _login_rejected()
        cleartext = _oidc_transaction_cipher(settings).decrypt(ciphertext.encode("ascii"))
        state_session = json.loads(cleartext)
        if not isinstance(state_session, dict):
            raise _login_rejected()
        next_path = _safe_local_path(state_session.pop("invoicetruth_next", None))
        request.scope["session"] = state_session
        failure_stage = "token_exchange"
        oidc_client = _oidc_client(settings)
        token = await oidc_client.authorize_access_token(request, leeway=60)
        claims = token.get("userinfo")
        if not claims:
            failure_stage = "userinfo_request"
            claims = await oidc_client.userinfo(token=token)
        failure_stage = "mfa_assurance_check"
        if not _satisfies_mfa_assurance(claims, settings.required_oidc_amr):
            raise _login_rejected()
        failure_stage = "identity_validation"
        user = _resolve_identity(db, claims, settings)
    except Exception as exc:
        _logger.warning(
            "OIDC callback failed at stage %s (%s)",
            failure_stage,
            type(exc).__name__,
        )
        db.rollback()
        _audit(
            db,
            event_type="auth.login.failed",
            outcome="failure",
            request=request,
        )
        db.commit()
        raise _login_rejected() from exc

    failure_stage = "session_creation"
    user.last_login_at = now
    organization_id = _initial_organization_id(db, user.id)
    _, raw_session, raw_csrf = create_browser_session(
        db, user=user, organization_id=organization_id, settings=settings, now=now
    )
    _audit(db, event_type="auth.login.succeeded", outcome="success", request=request, user=user)
    _audit(
        db,
        event_type="identity.session.created",
        outcome="success",
        request=request,
        user=user,
    )
    db.commit()

    response = RedirectResponse(
        settings.web_origin.rstrip("/") + next_path,
        status_code=status.HTTP_303_SEE_OTHER,
    )
    set_session_cookies(
        response,
        session_secret=raw_session,
        csrf_secret=raw_csrf,
        settings=settings,
    )
    response.delete_cookie(OIDC_TRANSACTION_COOKIE, path="/api/v1/auth/oidc/callback")
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
) -> Response:
    settings = _settings(request)
    raw_session = read_session_id(request, settings)
    context = require_authenticated_session(raw_session, db=db, settings=settings)
    record = db.get(BrowserSession, UUID(context.session_id))
    if record is None:
        raise _login_rejected()
    verify_csrf_request(request, session=record, settings=settings)
    record.revoked_at = datetime.now(UTC)
    _audit(
        db,
        event_type="identity.session.revoked",
        outcome="success",
        request=request,
        user=db.get(User, UUID(context.user_id)) if context.user_id else None,
    )
    db.commit()
    clear_session_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/organizations/switch", response_model=OrganizationSwitchResponse)
def switch_organization(
    body: OrganizationSwitchRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
) -> OrganizationSwitchResponse:
    settings = _settings(request)
    raw_session = read_session_id(request, settings)
    context = require_authenticated_session(raw_session, db=db, settings=settings)
    current = db.get(BrowserSession, UUID(context.session_id))
    if current is None:
        raise _login_rejected()
    verify_csrf_request(request, session=current, settings=settings)
    user_id = UUID(context.user_id) if context.user_id else None
    organization = db.scalar(
        select(Organization)
        .join(Membership, Membership.organization_id == Organization.id)
        .where(
            Organization.id == body.organization_id,
            Organization.status == "active",
            Organization.is_deleted.is_(False),
            Membership.user_id == user_id,
            Membership.status == "active",
            Membership.is_deleted.is_(False),
        )
    )
    if organization is None:
        raise AppError(
            status=403,
            code="organization_access_denied",
            title="Organization unavailable",
            detail="The requested organization is unavailable.",
        )

    now = datetime.now(UTC)
    new_session = secrets.token_urlsafe(32)
    new_csrf = secrets.token_urlsafe(32)
    current.session_digest = _digest(new_session)
    current.csrf_digest = _digest(new_csrf)
    current.organization_id = organization.id
    current.last_seen_at = now
    current.idle_expires_at = min(
        now + timedelta(minutes=settings.session_idle_minutes),
        current.absolute_expires_at.replace(tzinfo=UTC)
        if current.absolute_expires_at.tzinfo is None
        else current.absolute_expires_at,
    )
    _audit(
        db,
        event_type="identity.session.rotated",
        outcome="success",
        request=request,
        user=db.get(User, user_id) if user_id else None,
    )
    db.commit()
    set_session_cookies(
        response,
        session_secret=new_session,
        csrf_secret=new_csrf,
        settings=settings,
    )
    return OrganizationSwitchResponse(organization_id=organization.id)
