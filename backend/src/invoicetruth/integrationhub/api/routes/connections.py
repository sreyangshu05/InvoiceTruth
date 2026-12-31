"""IntegrationHub Connection API Routes.

P16-008 — Integration Connection Lifecycle Management API.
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
from invoicetruth.integrationhub.service.connection_service import ConnectionService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-connections"])


# =============================================================================
# SCHEMAS
# =============================================================================


class ConnectionResponse(BaseModel):
    id: UUID
    definition_id: UUID
    name: str
    description: str | None
    status: str
    status_reason: str | None
    status_updated_at: str
    sync_strategy: str
    sync_interval_minutes: int
    sync_enabled: bool
    last_sync_at: str | None
    last_sync_status: str | None
    last_sync_record_count: int
    next_sync_at: str | None
    consecutive_failures: int
    last_error_at: str | None
    last_error_class: str | None
    last_error_message: str | None
    provider_metadata: dict[str, Any] | None
    selected_accounts: list[str] | None
    created_at: str
    updated_at: str
    disconnected_at: str | None


class ConnectionCreateRequest(BaseModel):
    definition_id: UUID
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    sync_strategy: str = Field(
        default="incremental", pattern="^(incremental|full|event_driven|hybrid)$"
    )
    sync_interval_minutes: int = Field(default=60, ge=1, le=10080)


class ConnectionUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    sync_strategy: str | None = Field(None, pattern="^(incremental|full|event_driven|hybrid)$")
    sync_interval_minutes: int | None = None
    sync_enabled: bool | None = None
    selected_accounts: list[str] | None = None


class ConnectionStatusResponse(BaseModel):
    connection: dict[str, Any]
    health: dict[str, Any] | None
    recent_executions: list[dict[str, Any]]
    capabilities: list[dict[str, Any]]


class ExternalResourceResponse(BaseModel):
    id: UUID
    resource_type: str
    external_id: str
    external_parent_id: str | None
    display_name: str | None
    status: str
    metadata: dict[str, Any] | None
    mapped_entity_type: str | None
    mapped_entity_id: UUID | None
    mapping_confirmed_at: str | None
    mapping_confirmed_by_user_id: UUID | None
    selected_for_sync: bool
    last_synced_at: str | None
    sync_hash: str | None


class CapabilityResponse(BaseModel):
    id: UUID
    capability_code: str
    display_name: str
    description: str | None
    is_granted: bool
    granted_at: str | None
    granted_by_user_id: UUID | None
    required_scopes: list[str] | None
    rate_limit_per_minute: int | None
    rate_limit_per_day: int | None


class CapabilityGrantRequest(BaseModel):
    capability_code: str


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_connection_service(
    db: Session = Depends(get_session),
) -> ConnectionService:
    return ConnectionService(db)


# =============================================================================
# CONNECTION ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-connections"])


@router.get(
    "/{organization_id}/integrationhub/connections",
    response_model=list[ConnectionResponse],
)
def list_connections(
    organization_id: UUID,
    request: Request,
    status: str | None = Query(None),
    definition_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[ConnectionResponse]:
    """List integration connections for an organization."""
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
            detail="Cannot list integration connections",
        )

    connections = connection_service.list_connections(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        status=status,
        definition_id=definition_id,
    )

    return [
        ConnectionResponse(
            id=c.id,
            definition_id=c.definition_id,
            name=c.name,
            description=c.description,
            status=c.status,
            status_reason=c.status_reason,
            status_updated_at=c.status_updated_at.isoformat() if c.status_updated_at else None,
            sync_strategy=c.sync_strategy,
            sync_interval_minutes=c.sync_interval_minutes,
            sync_enabled=c.sync_enabled,
            last_sync_at=c.last_sync_at.isoformat() if c.last_sync_at else None,
            last_sync_status=c.last_sync_status,
            last_sync_record_count=c.last_sync_record_count,
            next_sync_at=c.next_sync_at.isoformat() if c.next_sync_at else None,
            consecutive_failures=c.consecutive_failures,
            last_error_at=c.last_error_at.isoformat() if c.last_error_at else None,
            last_error_class=c.last_error_class,
            last_error_message=c.last_error_message,
            provider_metadata=c.provider_metadata,
            selected_accounts=c.selected_accounts,
            created_at=c.created_at.isoformat(),
            updated_at=c.updated_at.isoformat(),
            disconnected_at=c.disconnected_at.isoformat() if c.disconnected_at else None,
        )
        for c in connections
    ]


@router.post(
    "/{organization_id}/integrationhub/connections",
    response_model=ConnectionResponse,
    status_code=201,
)
def create_connection(
    organization_id: UUID,
    request: Request,
    connection_data: ConnectionCreateRequest,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> ConnectionResponse:
    """Create a new integration connection."""
    tenant = _tenant_context(request, db, organization_id)
    connection = connection_service.create_connection(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        definition_id=connection_data.definition_id,
        name=connection_data.name,
        description=connection_data.description,
        sync_strategy=connection_data.sync_strategy,
        sync_interval_minutes=connection_data.sync_interval_minutes,
    )

    return ConnectionResponse(
        id=connection.id,
        definition_id=connection.definition_id,
        name=connection.name,
        description=connection.description,
        status=connection.status,
        status_reason=connection.status_reason,
        status_updated_at=connection.status_updated_at.isoformat()
        if connection.status_updated_at
        else None,
        sync_strategy=connection.sync_strategy,
        sync_interval_minutes=connection.sync_interval_minutes,
        sync_enabled=connection.sync_enabled,
        last_sync_at=connection.last_sync_at.isoformat() if connection.last_sync_at else None,
        last_sync_status=connection.last_sync_status,
        last_sync_record_count=connection.last_sync_record_count,
        next_sync_at=connection.next_sync_at.isoformat() if connection.next_sync_at else None,
        consecutive_failures=connection.consecutive_failures,
        last_error_at=connection.last_error_at.isoformat() if connection.last_error_at else None,
        last_error_class=connection.last_error_class,
        last_error_message=connection.last_error_message,
        provider_metadata=connection.provider_metadata,
        selected_accounts=connection.selected_accounts,
        created_at=connection.created_at.isoformat(),
        updated_at=connection.updated_at.isoformat(),
        disconnected_at=connection.disconnected_at.isoformat()
        if connection.disconnected_at
        else None,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}",
    response_model=ConnectionResponse,
)
def get_connection(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> ConnectionResponse:
    """Get connection by ID."""
    tenant = _tenant_context(request, db, organization_id)
    connection = connection_service.get_connection(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )

    return ConnectionResponse(
        id=connection.id,
        definition_id=connection.definition_id,
        name=connection.name,
        description=connection.description,
        status=connection.status,
        status_reason=connection.status_reason,
        status_updated_at=connection.status_updated_at.isoformat()
        if connection.status_updated_at
        else None,
        sync_strategy=connection.sync_strategy,
        sync_interval_minutes=connection.sync_interval_minutes,
        sync_enabled=connection.sync_enabled,
        last_sync_at=connection.last_sync_at.isoformat() if connection.last_sync_at else None,
        last_sync_status=connection.last_sync_status,
        last_sync_record_count=connection.last_sync_record_count,
        next_sync_at=connection.next_sync_at.isoformat() if connection.next_sync_at else None,
        consecutive_failures=connection.consecutive_failures,
        last_error_at=connection.last_error_at.isoformat() if connection.last_error_at else None,
        last_error_class=connection.last_error_class,
        last_error_message=connection.last_error_message,
        provider_metadata=connection.provider_metadata,
        selected_accounts=connection.selected_accounts,
        created_at=connection.created_at.isoformat(),
        updated_at=connection.updated_at.isoformat(),
        disconnected_at=connection.disconnected_at.isoformat()
        if connection.disconnected_at
        else None,
    )


@router.patch(
    "/{organization_id}/integrationhub/connections/{connection_id}",
    response_model=ConnectionResponse,
)
def update_connection(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    connection_data: ConnectionUpdateRequest,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> ConnectionResponse:
    """Update connection configuration."""
    tenant = _tenant_context(request, db, organization_id)
    connection = connection_service.update_connection(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        **connection_data.model_dump(exclude_unset=True),
    )

    return ConnectionResponse(
        id=connection.id,
        definition_id=connection.definition_id,
        name=connection.name,
        description=connection.description,
        status=connection.status,
        status_reason=connection.status_reason,
        status_updated_at=connection.status_updated_at.isoformat()
        if connection.status_updated_at
        else None,
        sync_strategy=connection.sync_strategy,
        sync_interval_minutes=connection.sync_interval_minutes,
        sync_enabled=connection.sync_enabled,
        last_sync_at=connection.last_sync_at.isoformat() if connection.last_sync_at else None,
        last_sync_status=connection.last_sync_status,
        last_sync_record_count=connection.last_sync_record_count,
        next_sync_at=connection.next_sync_at.isoformat() if connection.next_sync_at else None,
        consecutive_failures=connection.consecutive_failures,
        last_error_at=connection.last_error_at.isoformat() if connection.last_error_at else None,
        last_error_class=connection.last_error_class,
        last_error_message=connection.last_error_message,
        provider_metadata=connection.provider_metadata,
        selected_accounts=connection.selected_accounts,
        created_at=connection.created_at.isoformat(),
        updated_at=connection.updated_at.isoformat(),
        disconnected_at=connection.disconnected_at.isoformat()
        if connection.disconnected_at
        else None,
    )


@router.delete(
    "/{organization_id}/integrationhub/connections/{connection_id}",
    status_code=204,
)
def delete_connection(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    preserve_history: bool = Query(True),
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> None:
    """Disconnect and delete a connection."""
    tenant = _tenant_context(request, db, organization_id)
    connection_service.delete_connection(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        preserve_history=preserve_history,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/status",
    response_model=ConnectionStatusResponse,
)
def get_connection_status(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> ConnectionStatusResponse:
    """Get detailed connection status including health."""
    tenant = _tenant_context(request, db, organization_id)
    status = connection_service.get_connection_status(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
    return ConnectionStatusResponse(**status)


# =============================================================================
# EXTERNAL RESOURCES (ACCOUNT DISCOVERY)
# =============================================================================


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources",
    response_model=list[ExternalResourceResponse],
)
def list_external_resources(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    resource_type: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[ExternalResourceResponse]:
    """List discovered external resources."""
    tenant = _tenant_context(request, db, organization_id)
    resources = connection_service.list_external_resources(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_type=resource_type,
        status=status,
    )

    return [
        ExternalResourceResponse(
            id=r.id,
            resource_type=r.resource_type,
            external_id=r.external_id,
            external_parent_id=r.external_parent_id,
            display_name=r.display_name,
            status=r.status,
            metadata=r.resource_metadata,
            mapped_entity_type=r.mapped_entity_type,
            mapped_entity_id=r.mapped_entity_id,
            mapping_confirmed_at=r.mapping_confirmed_at.isoformat()
            if r.mapping_confirmed_at
            else None,
            mapping_confirmed_by_user_id=r.mapping_confirmed_by_user_id,
            selected_for_sync=r.selected_for_sync,
            last_synced_at=r.last_synced_at.isoformat() if r.last_synced_at else None,
            sync_hash=r.sync_hash,
        )
        for r in resources
    ]


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/refresh",
    response_model=dict[str, Any],
)
def refresh_resources(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Trigger account/resource discovery from provider."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.refresh_resources(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/{resource_id}",
    response_model=ExternalResourceResponse,
)
def get_resource(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> ExternalResourceResponse:
    """Get detailed information for a discovered account."""
    tenant = _tenant_context(request, db, organization_id)
    resource = connection_service.get_account_details(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
    )
    return ExternalResourceResponse(**resource)


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/select",
    response_model=dict[str, Any],
)
def select_accounts_for_sync(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    resource_ids: list[str],  # UUIDs as strings
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Select which discovered accounts to synchronize."""
    tenant = _tenant_context(request, db, organization_id)

    uuid_ids = [UUID(r) for r in resource_ids]
    return connection_service.select_accounts_for_sync(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_ids=uuid_ids,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/deselect",
    response_model=dict[str, Any],
)
def deselect_accounts(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    resource_ids: list[str],
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Deselect accounts from synchronization."""
    tenant = _tenant_context(request, db, organization_id)

    uuid_ids = [UUID(r) for r in resource_ids]
    return connection_service.deselect_accounts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_ids=uuid_ids,
    )


# =============================================================================
# ENTITY MAPPING
# =========================================================================


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/{resource_id}/map",
    response_model=dict[str, Any],
)
def map_resource(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    entity_type: str = Query(...),
    entity_id: UUID = Query(...),
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Map external resource to InvoiceTruth entity."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.map_resource(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
        entity_type=entity_type,
        entity_id=entity_id,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/resources/{resource_id}/unmap",
    response_model=dict[str, Any],
)
def unmap_resource(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Remove mapping between external resource and InvoiceTruth entity."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.unmap_resource(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/mappings",
    response_model=list[dict[str, Any]],
)
def get_mappings(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    entity_type: str | None = Query(None),
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[dict[str, Any]]:
    """Get all resource-to-entity mappings for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.get_mappings(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        entity_type=entity_type,
    )


# =========================================================================
# CAPABILITIES
# =========================================================================


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/capabilities",
    response_model=list[CapabilityResponse],
)
def list_capabilities(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[CapabilityResponse]:
    """List capabilities for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    capabilities = connection_service.list_capabilities(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )

    return [
        CapabilityResponse(
            id=c.id,
            capability_code=c.capability_code,
            display_name=c.display_name,
            description=c.description,
            is_granted=c.is_granted,
            granted_at=c.granted_at.isoformat() if c.granted_at else None,
            granted_by_user_id=c.granted_by_user_id,
            required_scopes=c.required_scopes,
            rate_limit_per_minute=c.rate_limit_per_minute,
            rate_limit_per_day=c.rate_limit_per_day,
        )
        for c in capabilities
    ]


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/capabilities/grant",
    response_model=CapabilityResponse,
)
def grant_capability(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    capability_data: CapabilityGrantRequest,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> CapabilityResponse:
    """Grant a capability to a connection."""
    tenant = _tenant_context(request, db, organization_id)
    capability = connection_service.grant_capability(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        capability_code=capability_data.capability_code,
    )

    return CapabilityResponse(
        id=capability.id,
        capability_code=capability.capability_code,
        display_name=capability.display_name,
        description=capability.description,
        is_granted=capability.is_granted,
        granted_at=capability.granted_at.isoformat() if capability.granted_at else None,
        granted_by_user_id=capability.granted_by_user_id,
        required_scopes=capability.required_scopes,
        rate_limit_per_minute=capability.rate_limit_per_minute,
        rate_limit_per_day=capability.rate_limit_per_day,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/capabilities/revoke",
    response_model=CapabilityResponse,
)
def revoke_capability(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    capability_data: CapabilityGrantRequest,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> CapabilityResponse:
    """Revoke a capability from a connection."""
    tenant = _tenant_context(request, db, organization_id)
    capability = connection_service.revoke_capability(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        capability_code=capability_data.capability_code,
    )

    return CapabilityResponse(
        id=capability.id,
        capability_code=capability.capability_code,
        display_name=capability.display_name,
        description=capability.description,
        is_granted=capability.is_granted,
        granted_at=capability.granted_at.isoformat() if capability.granted_at else None,
        granted_by_user_id=capability.granted_by_user_id,
        required_scopes=capability.required_scopes,
        rate_limit_per_minute=capability.rate_limit_per_minute,
        rate_limit_per_day=capability.rate_limit_per_day,
    )


# =========================================================================
# SUPPLIER/CUSTOMER DISCOVERY
# =========================================================================


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/discover/suppliers",
    response_model=dict[str, Any],
)
def discover_suppliers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Discover suppliers from accounting/ERP provider."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.discover_suppliers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/suppliers",
    response_model=list[dict[str, Any]],
)
def get_suppliers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[dict[str, Any]]:
    """Get discovered suppliers."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.get_suppliers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/discover/customers",
    response_model=dict[str, Any],
)
def discover_customers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> dict[str, Any]:
    """Discover customers from accounting/ERP provider."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.discover_customers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/customers",
    response_model=list[dict[str, Any]],
)
def get_customers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    connection_service: ConnectionService = Depends(
        lambda db=Depends(get_session): ConnectionService(db)
    ),
) -> list[dict[str, Any]]:
    """Get discovered customers."""
    tenant = _tenant_context(request, db, organization_id)
    return connection_service.get_customers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
