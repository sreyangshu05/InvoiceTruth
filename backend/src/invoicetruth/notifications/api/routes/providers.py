"""Delivery Provider API Routes.

P18-011 — Transactional Email Provider Adapter Architecture.
P18-020 — Email Provider Failover & Reliability.
P18-037 — Notification Template & Provider Management Workspace.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.service.provider_service import ProviderService

router = APIRouter(prefix="/api/v1/notifications", tags=["notification-providers"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ProviderConfigResponse(BaseModel):
    config_id: UUID
    name: str
    provider_type: str
    is_active: bool
    is_default: bool
    sender_identity: str
    reply_to: str | None
    rate_limit_per_second: int
    rate_limit_per_day: int
    health_status: str
    last_health_check: str | None
    consecutive_failures: int
    circuit_breaker_open: bool
    created_by_user_id: UUID
    updated_by_user_id: UUID | None
    created_at: str
    updated_at: str


class ProviderConfigCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    provider_type: str = Field(pattern="^(ses|resend|postmark|sendgrid|smtp)$")
    config: dict[str, Any]  # Will be encrypted
    sender_identity: str = Field(min_length=1, max_length=255)
    reply_to: str | None = None
    rate_limit_per_second: int = Field(default=10, ge=1)
    rate_limit_per_day: int = Field(default=100000, ge=1)
    is_default: bool = False


class ProviderConfigUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    config: dict[str, Any] | None = None
    sender_identity: str | None = None
    reply_to: str | None = None
    rate_limit_per_second: int | None = Field(default=None, ge=1)
    rate_limit_per_day: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
    is_default: bool | None = None


class TestEmailRequest(BaseModel):
    to_email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    subject: str = "InvoiceTruth Test Email"
    html_body: str = "<p>This is a test email from InvoiceTruth.</p>"
    text_body: str = "This is a test email from InvoiceTruth."


class TestEmailResponse(BaseModel):
    message_id: str | None
    status: str
    error_class: str | None
    error_message: str | None


class ProviderHealthResponse(BaseModel):
    config_id: UUID
    name: str
    provider_type: str
    healthy: bool
    provider: str
    last_check: str | None
    error: str | None
    consecutive_failures: int
    circuit_breaker_open: bool


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_provider_service(
    db: Session = Depends(get_session),
) -> ProviderService:
    return ProviderService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# PROVIDER ENDPOINTS
# =============================================================================


@router.get("/admin/providers", response_model=list[ProviderConfigResponse])
def list_providers(
    request: Request,
    provider_type: str | None = Query(None, pattern="^(ses|resend|postmark|sendgrid|smtp)$"),
    is_active: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[ProviderConfigResponse]:
    """List email provider configurations."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read email provider configurations",
        )

    providers = provider_service.list_provider_configs(
        provider_type=provider_type,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )

    return [
        ProviderConfigResponse(
            config_id=p.config_id,
            name=p.name,
            provider_type=p.provider_type,
            is_active=p.is_active,
            is_default=p.is_default,
            sender_identity=p.sender_identity,
            reply_to=p.reply_to,
            rate_limit_per_second=p.rate_limit_per_second,
            rate_limit_per_day=p.rate_limit_per_day,
            health_status=p.health_status,
            last_health_check=p.last_health_check.isoformat() if p.last_health_check else None,
            consecutive_failures=p.consecutive_failures,
            circuit_breaker_open=p.circuit_breaker_open,
            created_by_user_id=p.created_by_user_id,
            updated_by_user_id=p.updated_by_user_id,
            created_at=p.created_at.isoformat(),
            updated_at=p.updated_at.isoformat(),
        )
        for p in providers
    ]


@router.get("/admin/providers/{config_id}", response_model=ProviderConfigResponse)
def get_provider(
    config_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProviderConfigResponse:
    """Get a provider configuration by ID."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read email provider configurations",
        )

    provider = provider_service.get_provider_config(config_id)
    if not provider:
        raise AppError(
            status=404,
            code="provider_config_not_found",
            title="Provider config not found",
            detail="Provider configuration not found",
        )

    return ProviderConfigResponse(
        config_id=provider.config_id,
        name=provider.name,
        provider_type=provider.provider_type,
        is_active=provider.is_active,
        is_default=provider.is_default,
        sender_identity=provider.sender_identity,
        reply_to=provider.reply_to,
        rate_limit_per_second=provider.rate_limit_per_second,
        rate_limit_per_day=provider.rate_limit_per_day,
        health_status=provider.health_status,
        last_health_check=provider.last_health_check.isoformat()
        if provider.last_health_check
        else None,
        consecutive_failures=provider.consecutive_failures,
        circuit_breaker_open=provider.circuit_breaker_open,
        created_by_user_id=provider.created_by_user_id,
        updated_by_user_id=provider.updated_by_user_id,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.post("/admin/providers", response_model=ProviderConfigResponse, status_code=201)
def create_provider(
    request: Request,
    provider_data: ProviderConfigCreateRequest,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProviderConfigResponse:
    """Create a new email provider configuration."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create email provider configurations",
        )

    provider = provider_service.create_provider_config(
        name=provider_data.name,
        provider_type=provider_data.provider_type,
        config=provider_data.config,
        sender_identity=provider_data.sender_identity,
        created_by_user_id=tenant.user_id,
        reply_to=provider_data.reply_to,
        rate_limit_per_second=provider_data.rate_limit_per_second,
        rate_limit_per_day=provider_data.rate_limit_per_day,
        is_default=provider_data.is_default,
    )

    return ProviderConfigResponse(
        config_id=provider.config_id,
        name=provider.name,
        provider_type=provider.provider_type,
        is_active=provider.is_active,
        is_default=provider.is_default,
        sender_identity=provider.sender_identity,
        reply_to=provider.reply_to,
        rate_limit_per_second=provider.rate_limit_per_second,
        rate_limit_per_day=provider.rate_limit_per_day,
        health_status=provider.health_status,
        last_health_check=provider.last_health_check.isoformat()
        if provider.last_health_check
        else None,
        consecutive_failures=provider.consecutive_failures,
        circuit_breaker_open=provider.circuit_breaker_open,
        created_by_user_id=provider.created_by_user_id,
        updated_by_user_id=provider.updated_by_user_id,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.patch("/admin/providers/{config_id}", response_model=ProviderConfigResponse)
def update_provider(
    config_id: UUID,
    request: Request,
    provider_data: ProviderConfigUpdateRequest,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProviderConfigResponse:
    """Update an email provider configuration."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update email provider configurations",
        )

    provider = provider_service.update_provider_config(
        config_id=config_id,
        updated_by_user_id=tenant.user_id,
        name=provider_data.name,
        config=provider_data.config,
        sender_identity=provider_data.sender_identity,
        reply_to=provider_data.reply_to,
        rate_limit_per_second=provider_data.rate_limit_per_second,
        rate_limit_per_day=provider_data.rate_limit_per_day,
        is_active=provider_data.is_active,
        is_default=provider_data.is_default,
    )

    return ProviderConfigResponse(
        config_id=provider.config_id,
        name=provider.name,
        provider_type=provider.provider_type,
        is_active=provider.is_active,
        is_default=provider.is_default,
        sender_identity=provider.sender_identity,
        reply_to=provider.reply_to,
        rate_limit_per_second=provider.rate_limit_per_second,
        rate_limit_per_day=provider.rate_limit_per_day,
        health_status=provider.health_status,
        last_health_check=provider.last_health_check.isoformat()
        if provider.last_health_check
        else None,
        consecutive_failures=provider.consecutive_failures,
        circuit_breaker_open=provider.circuit_breaker_open,
        created_by_user_id=provider.created_by_user_id,
        updated_by_user_id=provider.updated_by_user_id,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.delete("/admin/providers/{config_id}", response_model=dict[str, bool])
def delete_provider(
    config_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Delete a provider configuration."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot delete email provider configurations",
        )

    deleted = provider_service.delete_provider_config(config_id)
    return {"deleted": deleted}


@router.post("/admin/providers/{config_id}/set-default", response_model=ProviderConfigResponse)
def set_default_provider(
    config_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProviderConfigResponse:
    """Set a provider as the default."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot set default provider",
        )

    provider = provider_service.set_default_provider(config_id)

    return ProviderConfigResponse(
        config_id=provider.config_id,
        name=provider.name,
        provider_type=provider.provider_type,
        is_active=provider.is_active,
        is_default=provider.is_default,
        sender_identity=provider.sender_identity,
        reply_to=provider.reply_to,
        rate_limit_per_second=provider.rate_limit_per_second,
        rate_limit_per_day=provider.rate_limit_per_day,
        health_status=provider.health_status,
        last_health_check=provider.last_health_check.isoformat()
        if provider.last_health_check
        else None,
        consecutive_failures=provider.consecutive_failures,
        circuit_breaker_open=provider.circuit_breaker_open,
        created_by_user_id=provider.created_by_user_id,
        updated_by_user_id=provider.updated_by_user_id,
        created_at=provider.created_at.isoformat(),
        updated_at=provider.updated_at.isoformat(),
    )


@router.post("/admin/providers/{config_id}/test", response_model=TestEmailResponse)
def send_test_email(
    config_id: UUID,
    request: Request,
    test_data: TestEmailRequest,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> TestEmailResponse:
    """Send a test email via a provider."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.test",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot send test emails",
        )

    result = provider_service.send_test_email(
        config_id=config_id,
        to_email=test_data.to_email,
        subject=test_data.subject,
        html_body=test_data.html_body,
        text_body=test_data.text_body,
    )

    return TestEmailResponse(**result)


@router.get("/admin/providers/health", response_model=list[ProviderHealthResponse])
def check_all_providers_health(
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[ProviderHealthResponse]:
    """Check health of all active providers."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot check provider health",
        )

    health_results = provider_service.check_all_providers_health()
    return [ProviderHealthResponse(**h) for h in health_results]


@router.get("/admin/providers/{config_id}/health", response_model=ProviderHealthResponse)
def check_provider_health(
    config_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ProviderHealthResponse:
    """Check health of a specific provider."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.provider.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot check provider health",
        )

    health = provider_service.check_provider_health(config_id)
    return ProviderHealthResponse(
        config_id=config_id,
        name="",  # Would need to fetch
        provider_type="",
        **health,
    )


def get_provider_service(
    db: Session = Depends(get_session),
) -> ProviderService:
    return ProviderService(db)
