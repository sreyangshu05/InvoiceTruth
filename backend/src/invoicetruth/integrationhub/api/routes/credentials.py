"""IntegrationHub Credential Management API Routes.

P16-006 — Secure Integration Credential Management API.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.integrationhub.domain.models import (
    IntegrationConnection,
    IntegrationDefinition,
    IntegrationProvider,
)
from invoicetruth.integrationhub.sdk.registry import get_provider
from invoicetruth.integrationhub.service.credential_service import CredentialService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-credentials"])


# =============================================================================
# SCHEMAS
# =============================================================================


class CredentialStatusResponse(BaseModel):
    has_credentials: bool
    credential_type: str | None
    encryption_status: str | None
    rotation_count: int
    last_rotated_at: str | None
    next_rotation_at: str | None
    revoked_at: str | None
    access_token_expires_at: str | None
    refresh_token_expires_at: str | None
    oauth_grants: list[dict[str, Any]]


class OAuthTokenStoreRequest(BaseModel):
    access_token: str = Field(min_length=1)
    refresh_token: str | None = None
    id_token: str | None = None
    expires_in: int | None = None
    refresh_expires_in: int | None = None


class ApiKeyStoreRequest(BaseModel):
    api_key: str = Field(min_length=1)
    key_prefix: str | None = None


class RevokeCredentialsRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class RotationScheduleRequest(BaseModel):
    next_rotation_at: str  # ISO datetime


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_credential_service(
    db: Session = Depends(get_session),
) -> CredentialService:
    return CredentialService(db)


# =============================================================================
# CREDENTIAL ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-credentials"])


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials",
    response_model=dict[str, Any],
)
def get_credential_status(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Get credential status without exposing secrets."""
    tenant = _tenant_context(request, db, organization_id)
    return credential_service.get_credential_status(
        connection_id=connection_id,
        user_id=tenant.user_id,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/oauth",
    response_model=dict[str, Any],
    status_code=201,
)
def store_oauth_tokens(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    token_data: OAuthTokenStoreRequest,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Store OAuth2 tokens securely."""
    tenant = _tenant_context(request, db, organization_id)

    # Calculate expiry timestamps
    from datetime import UTC, datetime, timedelta

    expires_at = None
    refresh_expires_at = None
    if token_data.expires_in:
        expires_at = datetime.now(UTC) + timedelta(seconds=token_data.expires_in)
    if token_data.refresh_expires_in:
        refresh_expires_at = datetime.now(UTC) + timedelta(seconds=token_data.refresh_expires_in)

    credential_service.store_oauth_tokens(
        connection_id=connection_id,
        user_id=tenant.user_id,
        access_token=token_data.access_token,
        refresh_token=token_data.refresh_token,
        id_token=token_data.id_token,
        expires_at=expires_at,
        refresh_expires_at=refresh_expires_at,
    )

    return {"message": "OAuth tokens stored successfully"}


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/oauth",
    response_model=dict[str, Any],
)
def get_oauth_tokens(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Retrieve OAuth2 tokens (requires sensitive data permission)."""
    tenant = _tenant_context(request, db, organization_id)
    return credential_service.get_oauth_tokens(
        connection_id=connection_id,
        user_id=tenant.user_id,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/oauth/rotate",
    response_model=dict[str, Any],
)
def rotate_oauth_tokens(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    token_data: OAuthTokenStoreRequest,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Rotate OAuth2 tokens (store new, mark old as rotated)."""
    tenant = _tenant_context(request, db, organization_id)

    from datetime import UTC, datetime, timedelta

    expires_at = None
    refresh_expires_at = None
    if token_data.expires_in:
        expires_at = datetime.now(UTC) + timedelta(seconds=token_data.expires_in)
    if token_data.refresh_expires_in:
        refresh_expires_at = datetime.now(UTC) + timedelta(seconds=token_data.refresh_expires_in)

    credential_service.rotate_oauth_tokens(
        connection_id=connection_id,
        user_id=tenant.user_id,
        access_token=token_data.access_token,
        refresh_token=token_data.refresh_token,
        id_token=token_data.id_token,
        expires_at=expires_at,
        refresh_expires_at=refresh_expires_at,
    )

    return {"message": "OAuth tokens rotated successfully"}


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/api-key",
    response_model=dict[str, Any],
    status_code=201,
)
def store_api_key(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    key_data: ApiKeyStoreRequest,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Store API key securely."""
    tenant = _tenant_context(request, db, organization_id)
    connection = db.get(IntegrationConnection, connection_id)
    definition = db.get(IntegrationDefinition, connection.definition_id) if connection else None
    provider = db.get(IntegrationProvider, definition.provider_id) if definition else None
    if not connection or connection.organization_id != tenant.organization_id or not provider:
        raise AppError(
            status=404,
            code="connection_not_found",
            title="Connection not found",
            detail="Integration connection not found",
        )
    if provider.name not in {"stripe", "razorpay"}:
        raise AppError(
            status=400,
            code="api_key_not_supported",
            title="API key not supported",
            detail="This provider does not use an API key.",
        )
    adapter = get_provider(provider.name)
    if adapter is None:
        raise AppError(
            status=503,
            code="provider_unavailable",
            title="Provider unavailable",
            detail="Configure the provider's test credentials and restart the API.",
        )
    if provider.name == "stripe" and not key_data.api_key.startswith("sk_test_"):
        raise AppError(
            status=422,
            code="test_key_required",
            title="Test key required",
            detail="Only Stripe test-mode secret keys beginning with sk_test_ are accepted here.",
        )
    if provider.name == "razorpay" and not key_data.api_key.partition(":")[0].startswith(
        "rzp_test_"
    ):
        raise AppError(
            status=422,
            code="test_key_required",
            title="Test key required",
            detail=(
                "Only Razorpay test-mode credentials beginning with rzp_test_ are accepted here."
            ),
        )
    validation = asyncio.run(adapter.validate_api_key(connection_id, key_data.api_key))
    if not validation.valid:
        raise AppError(
            status=422,
            code="invalid_provider_credentials",
            title="Test credentials rejected",
            detail=(
                "The provider could not verify these test "
                "credentials. Check the test key and try "
                "again."
            ),
        )
    credential_service.store_api_key(
        connection_id=connection_id,
        user_id=tenant.user_id,
        api_key=key_data.api_key,
        key_prefix=key_data.key_prefix,
    )
    setter = getattr(adapter, "set_connection_api_key", None)
    if setter:
        setter(connection_id, key_data.api_key)
    connection.status = "connected"
    connection.status_reason = "Provider test credentials verified"
    connection.status_updated_at = datetime.now(UTC)
    connection.provider_metadata = (
        {
            **(connection.provider_metadata or {}),
            "provider_organization_id": validation.provider_org_id,
        }
        if validation.provider_org_id
        else connection.provider_metadata
    )
    db.commit()
    return {"message": "API key stored successfully"}


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/api-key",
    response_model=dict[str, Any],
)
def get_api_key(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Retrieve API key (requires sensitive data permission)."""
    tenant = _tenant_context(request, db, organization_id)
    api_key = credential_service.get_api_key(
        connection_id=connection_id,
        user_id=tenant.user_id,
    )

    return {"api_key": api_key}


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/revoke",
    response_model=dict[str, Any],
)
def revoke_credentials(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    revoke_data: RevokeCredentialsRequest,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Revoke all credentials for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    credential_service.revoke_credentials(
        connection_id=connection_id,
        user_id=tenant.user_id,
        reason=revoke_data.reason,
    )

    return {"message": "Credentials revoked successfully"}


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/credentials/rotation-schedule",
    response_model=dict[str, Any],
)
def schedule_rotation(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    rotation_data: RotationScheduleRequest,
    db: Session = Depends(get_session),
    credential_service: CredentialService = Depends(
        lambda db=Depends(get_session): CredentialService(db)
    ),
) -> dict[str, Any]:
    """Schedule next credential rotation."""
    tenant = _tenant_context(request, db, organization_id)

    from datetime import datetime

    next_rotation = datetime.fromisoformat(rotation_data.next_rotation_at.replace("Z", "+00:00"))

    credential_service.schedule_rotation(
        connection_id=connection_id,
        user_id=tenant.user_id,
        next_rotation_at=next_rotation,
    )

    return {"message": "Credential rotation scheduled successfully"}
