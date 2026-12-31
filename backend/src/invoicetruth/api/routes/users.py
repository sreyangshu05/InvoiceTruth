from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import BrowserSession, EmailVerificationChallenge, User
from invoicetruth.db.session import get_session
from invoicetruth.identity.email_delivery import (
    deliver_verification_email,
    local_verification_link_allowed,
)
from invoicetruth.identity.schemas import (
    EmailVerificationConfirmRequest,
    EmailVerificationStartResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from invoicetruth.identity.workflows import consume_email_verification, issue_email_verification

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.post(
    "",
    summary="Create a user identity",
    description="Registration remains unavailable until a trusted OIDC callback is configured.",
    responses={503: {"description": "Registration is not configured."}},
)
def create_user(body: UserCreate) -> None:
    del body
    raise AppError(
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
        code="registration_not_configured",
        title="Registration unavailable",
        detail="Registration is currently unavailable.",
    )


def _authentication_unavailable() -> AppError:
    return AppError(
        status=status.HTTP_401_UNAUTHORIZED,
        code="authentication_required",
        title="Authentication required",
        detail="A valid session is required.",
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
    description="Returns the authenticated user's identity record.",
)
def read_current_user(
    request: Request,
    db: Session = Depends(get_session),
) -> UserResponse:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    user = db.get(User, UUID(context.user_id)) if context.user_id else None
    if user is None:
        raise _authentication_unavailable()
    return UserResponse.model_validate(user)


@router.patch(
    "/me",
    response_model=EmailVerificationStartResponse,
    summary="Update current user",
    description=(
        "Updates the authenticated user's profile. Only mutable contact fields are accepted."
    ),
)
def update_current_user(
    body: UserUpdate,
    request: Request,
    db: Session = Depends(get_session),
) -> EmailVerificationStartResponse:
    if not body.email:
        raise AppError(
            status=422,
            code="email_required",
            title="Email required",
            detail="Provide the email address you want to verify.",
        )
    settings = getattr(request.app.state, "settings", None) or get_settings()
    context = require_authenticated_session(
        read_session_id(request, settings), db=db, settings=settings
    )
    session_record = db.get(BrowserSession, UUID(context.session_id))
    if session_record is None:
        raise _authentication_unavailable()
    verify_csrf_request(request, session=session_record, settings=settings)
    user = db.get(User, UUID(context.user_id)) if context.user_id else None
    if user is None:
        raise _authentication_unavailable()
    target_email = str(body.email).strip().lower()
    if target_email == user.email_lower:
        return EmailVerificationStartResponse(
            detail="That email address is already on your account.",
        )
    last_request_at = db.scalar(
        select(func.max(EmailVerificationChallenge.created_at)).where(
            EmailVerificationChallenge.user_id == user.id
        )
    )
    if last_request_at is not None:
        if last_request_at.tzinfo is None:
            last_request_at = last_request_at.replace(tzinfo=UTC)
        if datetime.now(UTC) - last_request_at < timedelta(seconds=60):
            raise AppError(
                status=429,
                code="email_verification_rate_limited",
                title="Please wait before requesting another link",
                detail="A verification link was requested recently. Try again in one minute.",
            )
    expires_at = datetime.now(UTC) + timedelta(minutes=30)
    try:
        _, raw_token = issue_email_verification(
            db,
            user_id=user.id,
            email=target_email,
            expires_at=expires_at,
            correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
        )
        verification_url = settings.web_origin.rstrip("/") + "/verify-email?token=" + raw_token
        sent = deliver_verification_email(
            settings=settings, recipient=target_email, verification_url=verification_url
        )
        if not sent and not local_verification_link_allowed(settings):
            db.rollback()
            raise AppError(
                status=503,
                code="email_delivery_unavailable",
                title="Email delivery unavailable",
                detail="Email verification is temporarily unavailable.",
            )
        db.commit()
    except AppError:
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            status=503,
            code="email_delivery_unavailable",
            title="Email delivery unavailable",
            detail="Email verification is temporarily unavailable.",
        ) from exc
    return EmailVerificationStartResponse(
        detail=(
            "A verification link has been sent to the requested address."
            if sent
            else "Open this local development link to verify the requested address."
        ),
        verification_url=verification_url if not sent else None,
        expires_at=expires_at,
    )


@router.post("/email-verification/confirm")
def confirm_email_verification(
    body: EmailVerificationConfirmRequest,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, bool]:
    success = consume_email_verification(
        db,
        token=body.token,
        correlation_id=str(getattr(request.state, "correlation_id", "identity"))[:64],
    )
    if not success:
        db.rollback()
        raise AppError(
            status=400,
            code="email_verification_invalid",
            title="Verification link unavailable",
            detail="This verification link is invalid, expired, or already used.",
        )
    db.commit()
    return {"verified": True}


@router.post(
    "/me/deactivate",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate current user",
    description="Account deactivation requires an authenticated session.",
)
def deactivate_current_user(request: Request) -> None:
    del request
    raise _authentication_unavailable()


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID (administrative)",
    description="Returns a user by internal ID. Administrative use only.",
)
def read_user(user_id: UUID, request: Request) -> None:
    del user_id, request
    raise _authentication_unavailable()


@router.get("/me/memberships")
def read_my_organizations(request: Request) -> None:
    del request
    raise _authentication_unavailable()
