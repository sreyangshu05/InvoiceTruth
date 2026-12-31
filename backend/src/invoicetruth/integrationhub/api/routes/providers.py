"""IntegrationHub Provider API Routes.

P16-005 — Provider Registry & Capability Discovery API.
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
from invoicetruth.integrationhub.service.provider_service import ProviderService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-providers"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ProviderResponse(BaseModel):
    id: UUID
    name: str
    display_name: str
    category: str
    auth_method: str
    description: str | None
    website_url: str | None
    documentation_url: str | None
    logo_url: str | None
    supported_countries: list[str]
    supported_currencies: list[str]
    supported_resources: list[str]
    webhook_support: bool
    webhook_events: list[str] | None
    historical_data_access: bool
    max_historical_days: int | None
    rate_limit_requests_per_minute: int | None
    rate_limit_requests_per_day: int | None
    sandbox_available: bool
    known_restrictions: str | None
    compliance_notes: str | None
    status: str
    version: str


class ProviderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=255)
    category: str = Field(pattern="^(banking|accounting|payment_gateway|erp|business_app)$")
    auth_method: str = Field(pattern="^(oauth2|api_key|basic|certificate|custom)$")
    description: str | None = None
    website_url: str | None = None
    documentation_url: str | None = None
    logo_url: str | None = None
    oauth2_config: dict[str, Any] | None = None
    api_key_config: dict[str, Any] | None = None
    supported_countries: list[str] = Field(default_factory=list)
    supported_currencies: list[str] = Field(default_factory=list)
    supported_resources: list[str] = Field(default_factory=list)
    webhook_support: bool = False
    webhook_events: list[str] | None = None
    historical_data_access: bool = False
    max_historical_days: int | None = None
    rate_limit_requests_per_minute: int | None = None
    rate_limit_requests_per_day: int | None = None
    sandbox_available: bool = False
    known_restrictions: str | None = None
    compliance_notes: str | None = None


class ProviderUpdateRequest(BaseModel):
    display_name: str | None = None
    description: str | None = None
    website_url: str | None = None
    documentation_url: str | None = None
    logo_url: str | None = None
    oauth2_config: dict[str, Any] | None = None
    api_key_config: dict[str, Any] | None = None
    supported_countries: list[str] | None = None
    supported_currencies: list[str] | None = None
    supported_resources: list[str] | None = None
    webhook_support: bool | None = None
    webhook_events: list[str] | None = None
    historical_data_access: bool | None = None
    max_historical_days: int | None = None
    rate_limit_requests_per_minute: int | None = None
    rate_limit_requests_per_day: int | None = None
    sandbox_available: bool | None = None
    known_restrictions: str | None = None
    compliance_notes: str | None = None
    status: str | None = None
    version: str | None = None


class DefinitionResponse(BaseModel):
    id: UUID
    provider_id: UUID
    code: str
    name: str
    description: str | None
    connection_type: str
    sync_direction: str
    default_sync_interval_minutes: int
    supported_sync_strategies: list[str]
    required_scopes: list[str] | None
    optional_scopes: list[str] | None
    supports_incremental_sync: bool
    supports_full_sync: bool
    supports_real_time: bool
    is_active: bool
    version: str


class DefinitionCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    connection_type: str = Field(pattern="^(oauth2|api_key|webhook_only|hybrid)$")
    sync_direction: str = Field(default="pull", pattern="^(pull|push|bidirectional)$")
    default_sync_interval_minutes: int = Field(default=60, ge=1, le=10080)
    supported_sync_strategies: list[str] = Field(default_factory=lambda: ["incremental", "full"])
    required_scopes: list[str] | None = None
    optional_scopes: list[str] | None = None
    resource_mappings: dict[str, Any] | None = None
    default_field_mappings: dict[str, Any] | None = None
    status_mappings: dict[str, Any] | None = None
    webhook_config: dict[str, Any] | None = None
    supports_incremental_sync: bool = True
    supports_full_sync: bool = True
    supports_real_time: bool = False


class CapabilityMatrixResponse(BaseModel):
    providers: list[dict[str, Any]]
    categories: list[str]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_provider_service(
    db: Session = Depends(get_session),
) -> ProviderService:
    return ProviderService(db)


# =============================================================================
# PROVIDER ENDPOINTS
# =============================================================================


@router.get(
    "/{organization_id}/integrationhub/providers",
    response_model=list[ProviderResponse],
)
def list_providers(
    organization_id: UUID,
    request: Request,
    category: str | None = Query(None),
    status: str | None = Query(None),
    country: str | None = Query(None),
    currency: str | None = Query(None),
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> list[ProviderResponse]:
    """List available integration providers."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="integration.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list integration providers",
        )

    providers = provider_service.list_providers(
        category=category,
        status=status,
        country=country,
        currency=currency,
    )

    return [
        ProviderResponse(
            id=p.id,
            name=p.name,
            display_name=p.display_name,
            category=p.category,
            auth_method=p.auth_method,
            description=p.description,
            website_url=p.website_url,
            documentation_url=p.documentation_url,
            logo_url=p.logo_url,
            supported_countries=p.supported_countries,
            supported_currencies=p.supported_currencies,
            supported_resources=p.supported_resources,
            webhook_support=p.webhook_support,
            webhook_events=p.webhook_events,
            historical_data_access=p.historical_data_access,
            max_historical_days=p.max_historical_days,
            rate_limit_requests_per_minute=p.rate_limit_requests_per_minute,
            rate_limit_requests_per_day=p.rate_limit_requests_per_day,
            sandbox_available=p.sandbox_available,
            known_restrictions=p.known_restrictions,
            compliance_notes=p.compliance_notes,
            status=p.status,
            version=p.version,
        )
        for p in providers
    ]


@router.get(
    "/{organization_id}/integrationhub/providers/{provider_id}",
    response_model=ProviderResponse,
)
def get_provider(
    organization_id: UUID,
    provider_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> ProviderResponse:
    """Get provider details."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="integration.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read integration provider",
        )

    provider = provider_service.get_provider(provider_id)

    return ProviderResponse(
        id=provider.id,
        name=provider.name,
        display_name=provider.display_name,
        category=provider.category,
        auth_method=provider.auth_method,
        description=provider.description,
        website_url=provider.website_url,
        documentation_url=provider.documentation_url,
        logo_url=provider.logo_url,
        supported_countries=provider.supported_countries,
        supported_currencies=provider.supported_currencies,
        supported_resources=provider.supported_resources,
        webhook_support=provider.webhook_support,
        webhook_events=provider.webhook_events,
        historical_data_access=provider.historical_data_access,
        max_historical_days=provider.max_historical_days,
        rate_limit_requests_per_minute=provider.rate_limit_requests_per_minute,
        rate_limit_requests_per_day=provider.rate_limit_requests_per_day,
        sandbox_available=provider.sandbox_available,
        known_restrictions=provider.known_restrictions,
        compliance_notes=provider.compliance_notes,
        status=provider.status,
        version=provider.version,
    )


@router.post(
    "/{organization_id}/integrationhub/providers",
    response_model=ProviderResponse,
    status_code=201,
)
def create_provider(
    organization_id: UUID,
    request: Request,
    provider_data: ProviderCreateRequest,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> ProviderResponse:
    """Create a new integration provider (admin only)."""
    tenant = _tenant_context(request, db, organization_id)
    provider = provider_service.create_provider(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        **provider_data.model_dump(),
    )

    return ProviderResponse(
        id=provider.id,
        name=provider.name,
        display_name=provider.display_name,
        category=provider.category,
        auth_method=provider.auth_method,
        description=provider.description,
        website_url=provider.website_url,
        documentation_url=provider.documentation_url,
        logo_url=provider.logo_url,
        supported_countries=provider.supported_countries,
        supported_currencies=provider.supported_currencies,
        supported_resources=provider.supported_resources,
        webhook_support=provider.webhook_support,
        webhook_events=provider.webhook_events,
        historical_data_access=provider.historical_data_access,
        max_historical_days=provider.max_historical_days,
        rate_limit_requests_per_minute=provider.rate_limit_requests_per_minute,
        rate_limit_requests_per_day=provider.rate_limit_requests_per_day,
        sandbox_available=provider.sandbox_available,
        known_restrictions=provider.known_restrictions,
        compliance_notes=provider.compliance_notes,
        status=provider.status,
        version=provider.version,
    )


@router.patch(
    "/{organization_id}/integrationhub/providers/{provider_id}",
    response_model=ProviderResponse,
)
def update_provider(
    organization_id: UUID,
    provider_id: UUID,
    request: Request,
    provider_data: ProviderUpdateRequest,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> ProviderResponse:
    """Update provider metadata (admin only)."""
    tenant = _tenant_context(request, db, organization_id)
    provider = provider_service.update_provider(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        provider_id=provider_id,
        **provider_data.model_dump(exclude_unset=True),
    )

    return ProviderResponse(
        id=provider.id,
        name=provider.name,
        display_name=provider.display_name,
        category=provider.category,
        auth_method=provider.auth_method,
        description=provider.description,
        website_url=provider.website_url,
        documentation_url=provider.documentation_url,
        logo_url=provider.logo_url,
        supported_countries=provider.supported_countries,
        supported_currencies=provider.supported_currencies,
        supported_resources=provider.supported_resources,
        webhook_support=provider.webhook_support,
        webhook_events=provider.webhook_events,
        historical_data_access=provider.historical_data_access,
        max_historical_days=provider.max_historical_days,
        rate_limit_requests_per_minute=provider.rate_limit_requests_per_minute,
        rate_limit_requests_per_day=provider.rate_limit_requests_per_day,
        sandbox_available=provider.sandbox_available,
        known_restrictions=provider.known_restrictions,
        compliance_notes=provider.compliance_notes,
        status=provider.status,
        version=provider.version,
    )


@router.delete(
    "/{organization_id}/integrationhub/providers/{provider_id}",
    status_code=204,
)
def delete_provider(
    organization_id: UUID,
    provider_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> None:
    """Delete a provider (admin only)."""
    tenant = _tenant_context(request, db, organization_id)
    provider_service.delete_provider(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        provider_id=provider_id,
    )


# =============================================================================
# DEFINITION ENDPOINTS
# =============================================================================


@router.get(
    "/{organization_id}/integrationhub/definitions",
    response_model=list[DefinitionResponse],
)
def list_definitions(
    organization_id: UUID,
    request: Request,
    provider_id: UUID | None = Query(None),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> list[DefinitionResponse]:
    """List integration definitions."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="integration.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot list integration definitions",
        )

    definitions = provider_service.list_definitions(
        provider_id=provider_id,
        is_active=is_active,
    )

    return [
        DefinitionResponse(
            id=d.id,
            provider_id=d.provider_id,
            code=d.code,
            name=d.name,
            description=d.description,
            connection_type=d.connection_type,
            sync_direction=d.sync_direction,
            default_sync_interval_minutes=d.default_sync_interval_minutes,
            supported_sync_strategies=d.supported_sync_strategies,
            required_scopes=d.required_scopes,
            optional_scopes=d.optional_scopes,
            supports_incremental_sync=d.supports_incremental_sync,
            supports_full_sync=d.supports_full_sync,
            supports_real_time=d.supports_real_time,
            is_active=d.is_active,
            version=d.version,
        )
        for d in definitions
    ]


@router.post(
    "/{organization_id}/integrationhub/definitions",
    response_model=DefinitionResponse,
    status_code=201,
)
def create_definition(
    organization_id: UUID,
    request: Request,
    definition_data: DefinitionCreateRequest,
    provider_id: UUID = Query(...),
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> DefinitionResponse:
    """Create an integration definition."""
    tenant = _tenant_context(request, db, organization_id)
    definition = provider_service.create_definition(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        provider_id=provider_id,
        **definition_data.model_dump(),
    )

    return DefinitionResponse(
        id=definition.id,
        provider_id=definition.provider_id,
        code=definition.code,
        name=definition.name,
        description=definition.description,
        connection_type=definition.connection_type,
        sync_direction=definition.sync_direction,
        default_sync_interval_minutes=definition.default_sync_interval_minutes,
        supported_sync_strategies=definition.supported_sync_strategies,
        required_scopes=definition.required_scopes,
        optional_scopes=definition.optional_scopes,
        supports_incremental_sync=definition.supports_incremental_sync,
        supports_full_sync=definition.supports_full_sync,
        supports_real_time=definition.supports_real_time,
        is_active=definition.is_active,
        version=definition.version,
    )


@router.get(
    "/{organization_id}/integrationhub/capability-matrix",
    response_model=CapabilityMatrixResponse,
)
def get_capability_matrix(
    organization_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> CapabilityMatrixResponse:
    """Get full capability matrix for all registered providers."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="integration.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read capability matrix",
        )

    matrix = provider_service.get_capability_matrix()
    return CapabilityMatrixResponse(**matrix)


@router.get(
    "/{organization_id}/integrationhub/find-providers",
    response_model=list[dict[str, Any]],
)
def find_providers(
    organization_id: UUID,
    request: Request,
    category: str | None = Query(None),
    country: str | None = Query(None),
    currency: str | None = Query(None),
    resource: str | None = Query(None),
    capability: str | None = Query(None),
    db: Session = Depends(get_session),
    provider_service: ProviderService = Depends(get_provider_service),
) -> list[dict[str, Any]]:
    """Find providers matching criteria."""
    tenant = _tenant_context(request, db, organization_id)
    if not AuthorizationService(db).has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="integration.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot search providers",
        )

    return provider_service.find_providers(
        category=category,
        country=country,
        currency=currency,
        resource=resource,
        capability=capability,
    )
