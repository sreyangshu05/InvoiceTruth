"""IntegrationHub Account Discovery & Mapping API Routes.

P16-009 — Integration Account Discovery & Mapping API.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session
from invoicetruth.integrationhub.service.account_service import AccountService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-accounts"])


# =============================================================================
# SCHEMAS
# =============================================================================


class DiscoveredAccountResponse(BaseModel):
    id: UUID
    resource_type: str
    external_id: str
    display_name: str | None
    status: str
    currency: str | None
    metadata: dict[str, Any] | None
    mapped_entity_type: str | None
    mapped_entity_id: UUID | None
    mapping_confirmed_at: str | None
    selected_for_sync: bool
    last_synced_at: str | None


class AccountDetailResponse(BaseModel):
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


class SelectAccountsRequest(BaseModel):
    resource_ids: list[str]


class MapResourceRequest(BaseModel):
    entity_type: str
    entity_id: UUID


class MappingResponse(BaseModel):
    resource_id: UUID
    resource_type: str
    external_id: str
    display_name: str | None
    entity_type: str
    entity_id: UUID
    mapping_confirmed_at: str | None
    mapping_confirmed_by_user_id: UUID | None


class SupplierResponse(BaseModel):
    id: UUID
    external_id: str
    display_name: str | None
    status: str
    metadata: dict[str, Any] | None
    mapped_entity_type: str | None
    mapped_entity_id: UUID | None
    selected_for_sync: bool


class CustomerResponse(BaseModel):
    id: UUID
    external_id: str
    display_name: str | None
    status: str
    metadata: dict[str, Any] | None
    mapped_entity_type: str | None
    mapped_entity_id: UUID | None
    selected_for_sync: bool


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_account_service(
    db: Session = Depends(get_session),
) -> AccountService:
    return AccountService(db)


# =============================================================================
# ACCOUNT DISCOVERY
# =============================================================================

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-accounts"])


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/discover",
    response_model=dict[str, Any],
)
def discover_accounts(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Discover accounts from provider."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.discover_accounts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts",
    response_model=list[DiscoveredAccountResponse],
)
def get_discovered_accounts(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    account_type: str | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> list[DiscoveredAccountResponse]:
    """Get discovered accounts for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    accounts = account_service.get_discovered_accounts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        account_type=account_type,
        status=status,
    )
    return [DiscoveredAccountResponse(**a) for a in accounts]


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/{resource_id}",
    response_model=AccountDetailResponse,
)
def get_account_details(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> AccountDetailResponse:
    """Get detailed information for a discovered account."""
    tenant = _tenant_context(request, db, organization_id)
    account = account_service.get_account_details(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
    )
    return AccountDetailResponse(**account)


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/select",
    response_model=dict[str, Any],
)
def select_accounts_for_sync(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    select_data: SelectAccountsRequest,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Select which discovered accounts to synchronize."""
    tenant = _tenant_context(request, db, organization_id)

    uuid_ids = [UUID(r) for r in select_data.resource_ids]
    return account_service.select_accounts_for_sync(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_ids=uuid_ids,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/deselect",
    response_model=dict[str, Any],
)
def deselect_accounts(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    select_data: SelectAccountsRequest,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Deselect accounts from synchronization."""
    tenant = _tenant_context(request, db, organization_id)

    uuid_ids = [UUID(r) for r in select_data.resource_ids]
    return account_service.deselect_accounts(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_ids=uuid_ids,
    )


# =============================================================================
# ENTITY MAPPING
# =============================================================================


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/{resource_id}/map",
    response_model=dict[str, Any],
)
def map_resource(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    map_data: MapResourceRequest,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Map external resource to InvoiceTruth entity."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.map_resource_to_entity(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
        entity_type=map_data.entity_type,
        entity_id=map_data.entity_id,
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/accounts/{resource_id}/unmap",
    response_model=dict[str, Any],
)
def unmap_resource(
    organization_id: UUID,
    connection_id: UUID,
    resource_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Remove mapping between external resource and InvoiceTruth entity."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.unmap_resource(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        resource_id=resource_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/mappings",
    response_model=list[MappingResponse],
)
def get_mappings(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    entity_type: str | None = Query(None),
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> list[MappingResponse]:
    """Get all resource-to-entity mappings for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.get_mappings(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
        entity_type=entity_type,
    )


# =============================================================================
# SUPPLIER/CUSTOMER DISCOVERY
# =============================================================================


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/discover/suppliers",
    response_model=dict[str, Any],
)
def discover_suppliers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Discover suppliers from accounting/ERP provider."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.discover_suppliers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/suppliers",
    response_model=list[SupplierResponse],
)
def get_suppliers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> list[SupplierResponse]:
    """Get discovered suppliers."""
    tenant = _tenant_context(request, db, organization_id)
    suppliers = account_service.get_suppliers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
    return [SupplierResponse(**s) for s in suppliers]


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/discover/customers",
    response_model=dict[str, Any],
)
def discover_customers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> dict[str, Any]:
    """Discover customers from accounting/ERP provider."""
    tenant = _tenant_context(request, db, organization_id)
    return account_service.discover_customers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/customers",
    response_model=list[CustomerResponse],
)
def get_customers(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    account_service: AccountService = Depends(lambda db=Depends(get_session): AccountService(db)),
) -> list[CustomerResponse]:
    """Get discovered customers."""
    tenant = _tenant_context(request, db, organization_id)
    customers = account_service.get_customers(
        organization_id=tenant.organization_id,
        user_id=tenant.user_id,
        connection_id=connection_id,
    )
    return [CustomerResponse(**c) for c in customers]
