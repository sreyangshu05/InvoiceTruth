"""IntegrationHub OAuth2 Authorization API Routes.

P16-007 — OAuth 2.0 Authorization & Connection Framework API.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session
from invoicetruth.integrationhub.service.oauth_service import OAuthService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-oauth"])


# =============================================================================
# SCHEMAS
# =============================================================================


class InitiateAuthRequest(BaseModel):
    redirect_uri: str = Field(min_length=1)
    scopes: list[str] | None = None


class InitiateAuthResponse(BaseModel):
    authorization_url: str
    state: str
    code_verifier: str | None = None
    grant_id: str
    scopes: list[str]
    expires_at: str


class CallbackRequest(BaseModel):
    code: str = Field(min_length=1)
    state: str = Field(min_length=1)
    redirect_uri: str = Field(min_length=1)
    code_verifier: str | None = None
    provider_org_id: str | None = None


class CallbackResponse(BaseModel):
    success: bool
    connection_status: str
    scopes: list[str]
    expires_in: int | None


class PlaidLinkTokenResponse(BaseModel):
    link_token: str
    state: str


class PlaidLinkTokenRequest(BaseModel):
    redirect_uri: str = ""


class PlaidExchangeRequest(BaseModel):
    public_token: str = Field(min_length=1)
    state: str = Field(min_length=20)


class RefreshTokenResponse(BaseModel):
    success: bool
    expires_in: int | None


class RevokeAuthRequest(BaseModel):
    revoke_at_provider: bool = True


class AuthStatusResponse(BaseModel):
    connection_status: str
    has_active_grant: bool
    grant: dict[str, Any] | None
    credentials: dict[str, Any]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_oauth_service(
    db: Session = Depends(get_session),
) -> OAuthService:
    return OAuthService(db)


# =============================================================================
# OAUTH ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-oauth"])


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/oauth/authorize",
    response_model=InitiateAuthResponse,
)
def initiate_authorization(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    auth_data: InitiateAuthRequest,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> InitiateAuthResponse:
    """Initiate OAuth2 authorization code flow with PKCE."""
    tenant = _tenant_context(request, db, organization_id)
    result = oauth_service.initiate_authorization(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        redirect_uri=auth_data.redirect_uri,
        scopes=auth_data.scopes,
    )
    db.commit()
    return result


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/oauth/callback",
    response_model=CallbackResponse,
)
def handle_callback(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    callback_data: CallbackRequest,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> CallbackResponse:
    """Handle OAuth2 authorization code callback."""
    tenant = _tenant_context(request, db, organization_id)
    result = oauth_service.handle_callback(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        code=callback_data.code,
        state=callback_data.state,
        redirect_uri=callback_data.redirect_uri,
        code_verifier=callback_data.code_verifier,
        provider_org_id=callback_data.provider_org_id,
    )
    db.commit()
    return result


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/plaid/link-token",
    response_model=PlaidLinkTokenResponse,
)
def create_plaid_link_token(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    auth_data: PlaidLinkTokenRequest,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> PlaidLinkTokenResponse:
    tenant = _tenant_context(request, db, organization_id)
    result = oauth_service.create_plaid_link_token(
        tenant.organization_id, tenant.user_id, connection_id, auth_data.redirect_uri
    )
    db.commit()
    return result


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/plaid/exchange",
    response_model=dict[str, Any],
)
def exchange_plaid_public_token(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    exchange_data: PlaidExchangeRequest,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> dict[str, Any]:
    tenant = _tenant_context(request, db, organization_id)
    result = oauth_service.exchange_plaid_public_token(
        tenant.organization_id,
        tenant.user_id,
        connection_id,
        exchange_data.public_token,
        exchange_data.state,
    )
    db.commit()
    return result


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/oauth/refresh",
    response_model=RefreshTokenResponse,
)
def refresh_access_token(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> RefreshTokenResponse:
    """Refresh OAuth2 access token using refresh token."""
    tenant = _tenant_context(request, db, organization_id)
    result = oauth_service.refresh_access_token(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
    db.commit()
    return result


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/oauth/revoke",
    response_model=dict[str, Any],
)
def revoke_authorization(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    revoke_data: RevokeAuthRequest,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> dict[str, Any]:
    """Revoke OAuth2 authorization."""
    tenant = _tenant_context(request, db, organization_id)
    oauth_service.revoke_authorization(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        revoke_at_provider=revoke_data.revoke_at_provider,
    )
    db.commit()
    return {"message": "Authorization revoked successfully"}


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/oauth/status",
    response_model=AuthStatusResponse,
)
def get_authorization_status(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    oauth_service: OAuthService = Depends(lambda db=Depends(get_session): OAuthService(db)),
) -> AuthStatusResponse:
    """Get current OAuth2 authorization status."""
    tenant = _tenant_context(request, db, organization_id)
    return oauth_service.get_authorization_status(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
