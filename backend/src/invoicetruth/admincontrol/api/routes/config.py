"""AdminControl Configuration & Feature Flag API Routes.

P17-019 to P17-022 — Platform Configuration, Feature Flags, Maintenance, Policies.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.config_service import ConfigService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-config"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PlatformConfigurationResponse(BaseModel):
    id: UUID
    key: str
    value: dict[str, Any] | None
    value_type: str
    description: str | None
    category: str
    is_sensitive: bool
    is_readonly: bool
    validation_schema: dict[str, Any] | None
    version: int
    is_active: bool
    effective_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PlatformConfigurationCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=128, pattern="^[A-Za-z][A-Za-z0-9._-]*$")
    value: dict[str, Any] | None = None
    value_type: str = Field(pattern="^(string|integer|float|boolean|json|duration)$")
    description: str | None = None
    category: str = Field(min_length=1, max_length=64)
    is_sensitive: bool = False
    is_readonly: bool = False
    validation_schema: dict[str, Any] | None = None


class PlatformConfigurationUpdateRequest(BaseModel):
    value: dict[str, Any] | None = None
    value_type: str | None = Field(
        default=None, pattern="^(string|integer|float|boolean|json|duration)$"
    )
    description: str | None = None
    category: str | None = None
    is_sensitive: bool | None = None
    is_readonly: bool | None = None
    validation_schema: dict[str, Any] | None = None
    is_active: bool | None = None
    effective_at: datetime | None = None
    expires_at: datetime | None = None
    change_reason: str | None = None


class FeatureFlagResponse(BaseModel):
    id: UUID
    key: str
    name: str
    description: str | None
    rollout_strategy: str
    target_tenant_ids: list[str] | None
    target_role_ids: list[str] | None
    rollout_percentage: int | None
    scheduled_activation_at: datetime | None
    scheduled_deactivation_at: datetime | None
    status: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class FeatureFlagCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=128, pattern="^[A-Za-z][A-Za-z0-9_-]*$")
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    rollout_strategy: str = Field(
        default="global", pattern="^(global|tenant|role|percentage|scheduled)$"
    )
    target_tenant_ids: list[str] | None = None
    target_role_ids: list[str] | None = None
    rollout_percentage: int | None = Field(default=None, ge=0, le=100)
    scheduled_activation_at: datetime | None = None
    scheduled_deactivation_at: datetime | None = None


class FeatureFlagUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    rollout_strategy: str | None = Field(
        default=None, pattern="^(global|tenant|role|percentage|scheduled)$"
    )
    target_tenant_ids: list[str] | None = None
    target_role_ids: list[str] | None = None
    rollout_percentage: int | None = Field(default=None, ge=0, le=100)
    scheduled_activation_at: datetime | None = None
    scheduled_deactivation_at: datetime | None = None
    status: str | None = Field(default=None, pattern="^(inactive|active|archived)$")
    is_active: bool | None = None


class FeatureFlagAssignmentResponse(BaseModel):
    id: UUID
    flag_id: UUID
    organization_id: UUID | None
    role_id: UUID | None
    override_type: str
    override_reason: str | None
    expires_at: datetime | None
    is_active: bool
    assigned_at: datetime


class FeatureFlagAssignmentRequest(BaseModel):
    flag_id: UUID
    organization_id: UUID | None = None
    role_id: UUID | None = None
    override_type: str = Field(pattern="^(force_on|force_off|inherit)$")
    override_reason: str | None = None
    expires_at: datetime | None = None


class MaintenanceWindowResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    maintenance_type: str
    status: str
    scheduled_start: datetime
    scheduled_end: datetime
    actual_start: datetime | None
    actual_end: datetime | None
    affected_services: list[str]
    affected_tenants: list[str] | None
    notification_channels: list[str] | None
    executed_by_user_id: UUID | None
    execution_notes: str | None
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None


class MaintenanceWindowCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    maintenance_type: str = Field(pattern="^(scheduled|emergency|planned|rolling)$")
    scheduled_start: datetime
    scheduled_end: datetime
    affected_services: list[str] = Field(min_length=1)
    affected_tenants: list[str] | None = None
    notification_channels: list[str] | None = None


class MaintenanceWindowUpdateRequest(BaseModel):
    status: str | None = Field(
        default=None, pattern="^(scheduled|in_progress|completed|cancelled|failed)$"
    )
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    affected_services: list[str] | None = None


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_config_service(
    db: Session = Depends(get_session),
) -> ConfigService:
    return ConfigService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-config"])


# =============================================================================
# PLATFORM CONFIGURATION
# =========================================================================


@router.get(
    "/configurations",
    response_model=list[PlatformConfigurationResponse],
)
def list_configurations(
    request: Request,
    category: str | None = Query(None),
    is_active: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> list[PlatformConfigurationResponse]:
    """List platform configurations."""
    tenant = _tenant_context(request)
    configs = config_service.list_configurations(
        actor_user_id=tenant.user_id,
        category=category,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return [PlatformConfigurationResponse(**c) for c in configs]


@router.get(
    "/configurations/{key}",
    response_model=PlatformConfigurationResponse,
)
def get_configuration(
    key: str,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> PlatformConfigurationResponse:
    """Get a platform configuration by key."""
    tenant = _tenant_context(request)
    config = config_service.get_configuration(
        actor_user_id=tenant.user_id,
        key=key,
    )
    return PlatformConfigurationResponse(**config)


@router.post(
    "/configurations",
    response_model=PlatformConfigurationResponse,
    status_code=201,
)
def create_configuration(
    request: Request,
    config_data: PlatformConfigurationCreateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> PlatformConfigurationResponse:
    """Create a new platform configuration."""
    tenant = _tenant_context(request)
    config = config_service.create_configuration(
        actor_user_id=tenant.user_id,
        **config_data.model_dump(),
    )
    return PlatformConfigurationResponse(**config)


@router.patch(
    "/configurations/{key}",
    response_model=PlatformConfigurationResponse,
)
def update_configuration(
    key: str,
    request: Request,
    update_data: PlatformConfigurationUpdateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> PlatformConfigurationResponse:
    """Update a platform configuration."""
    tenant = _tenant_context(request)
    config = config_service.update_configuration(
        actor_user_id=tenant.user_id,
        key=key,
        **update_data.model_dump(exclude_unset=True),
    )
    return PlatformConfigurationResponse(**config)


@router.delete(
    "/configurations/{key}",
    status_code=204,
)
def delete_configuration(
    key: str,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> None:
    """Delete (archive) a platform configuration."""
    tenant = _tenant_context(request)
    config_service.delete_configuration(
        actor_user_id=tenant.user_id,
        key=key,
    )


# =============================================================================
# FEATURE FLAGS
# =========================================================================


@router.post(
    "/feature-flags",
    response_model=FeatureFlagResponse,
    status_code=201,
)
def create_feature_flag(
    request: Request,
    flag_data: FeatureFlagCreateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagResponse:
    """Create a feature flag."""
    tenant = _tenant_context(request)
    flag = config_service.create_feature_flag(
        actor_user_id=tenant.user_id,
        **flag_data.model_dump(),
    )
    return FeatureFlagResponse(**flag)


@router.get(
    "/feature-flags",
    response_model=list[FeatureFlagResponse],
)
def list_feature_flags(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> list[FeatureFlagResponse]:
    """List feature flags."""
    tenant = _tenant_context(request)
    flags = config_service.list_feature_flags(
        actor_user_id=tenant.user_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return [FeatureFlagResponse(**f) for f in flags]


@router.get(
    "/feature-flags/{flag_id}",
    response_model=FeatureFlagResponse,
)
def get_feature_flag(
    flag_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagResponse:
    """Get a feature flag by ID."""
    tenant = _tenant_context(request)
    flag = config_service.get_feature_flag(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
    )
    return FeatureFlagResponse(**flag)


@router.patch(
    "/feature-flags/{flag_id}",
    response_model=FeatureFlagResponse,
)
def update_feature_flag(
    flag_id: UUID,
    request: Request,
    flag_data: FeatureFlagUpdateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagResponse:
    """Update a feature flag."""
    tenant = _tenant_context(request)
    flag = config_service.update_feature_flag(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
        **flag_data.model_dump(exclude_unset=True),
    )
    return FeatureFlagResponse(**flag)


@router.post(
    "/feature-flags/{flag_id}/activate",
    response_model=FeatureFlagResponse,
)
def activate_feature_flag(
    flag_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagResponse:
    """Activate a feature flag."""
    tenant = _tenant_context(request)
    flag = config_service.activate_feature_flag(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
    )
    return FeatureFlagResponse(**flag)


@router.post(
    "/feature-flags/{flag_id}/deactivate",
    response_model=FeatureFlagResponse,
)
def deactivate_feature_flag(
    flag_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagResponse:
    """Deactivate a feature flag."""
    tenant = _tenant_context(request)
    flag = config_service.deactivate_feature_flag(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
    )
    return FeatureFlagResponse(**flag)


@router.delete(
    "/feature-flags/{flag_id}",
    status_code=204,
)
def delete_feature_flag(
    flag_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> None:
    """Archive a feature flag."""
    tenant = _tenant_context(request)
    config_service.delete_feature_flag(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
    )


# =============================================================================
# FEATURE FLAG ASSIGNMENTS
# =========================================================================


@router.post(
    "/feature-flags/{flag_id}/assignments",
    response_model=FeatureFlagAssignmentResponse,
    status_code=201,
)
def assign_feature_flag(
    flag_id: UUID,
    request: Request,
    assignment_data: FeatureFlagAssignmentRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> FeatureFlagAssignmentResponse:
    """Assign a feature flag override to a tenant or role."""
    tenant = _tenant_context(request)
    assignment = config_service.assign_feature_flag(
        actor_user_id=tenant.user_id,
        **assignment_data.model_dump(),
    )
    return FeatureFlagAssignmentResponse(**assignment)


@router.delete(
    "/feature-flag-assignments/{assignment_id}",
    status_code=204,
)
def remove_feature_flag_assignment(
    assignment_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> None:
    """Remove a feature flag assignment."""
    tenant = _tenant_context(request)
    config_service.remove_assignment(
        actor_user_id=tenant.user_id,
        assignment_id=assignment_id,
    )


@router.get(
    "/feature-flags/{flag_id}/assignments",
    response_model=list[FeatureFlagAssignmentResponse],
)
def list_feature_flag_assignments(
    flag_id: UUID,
    request: Request,
    organization_id: UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> list[FeatureFlagAssignmentResponse]:
    """List feature flag assignments."""
    tenant = _tenant_context(request)
    assignments = config_service.list_assignments(
        actor_user_id=tenant.user_id,
        flag_id=flag_id,
        organization_id=organization_id,
        limit=limit,
        offset=offset,
    )
    return [FeatureFlagAssignmentResponse(**a) for a in assignments]


# =============================================================================
# MAINTENANCE WINDOWS
# =========================================================================


@router.post(
    "/maintenance-windows",
    response_model=MaintenanceWindowResponse,
    status_code=201,
)
def create_maintenance_window(
    request: Request,
    window_data: MaintenanceWindowCreateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> MaintenanceWindowResponse:
    """Create a maintenance window."""
    tenant = _tenant_context(request)
    window = config_service.create_maintenance_window(
        actor_user_id=tenant.user_id,
        **window_data.model_dump(),
    )
    return MaintenanceWindowResponse(**window)


@router.get(
    "/maintenance-windows",
    response_model=list[MaintenanceWindowResponse],
)
def list_maintenance_windows(
    request: Request,
    status: str | None = Query(None),
    maintenance_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> list[MaintenanceWindowResponse]:
    """List maintenance windows."""
    tenant = _tenant_context(request)
    windows = config_service.list_maintenance_windows(
        actor_user_id=tenant.user_id,
        status=status,
        maintenance_type=maintenance_type,
        limit=limit,
        offset=offset,
    )
    return [MaintenanceWindowResponse(**w) for w in windows]


@router.get(
    "/maintenance-windows/{window_id}",
    response_model=MaintenanceWindowResponse,
)
def get_maintenance_window(
    window_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> MaintenanceWindowResponse:
    """Get a maintenance window by ID."""
    tenant = _tenant_context(request)
    window = config_service.get_maintenance_window(
        actor_user_id=tenant.user_id,
        window_id=window_id,
    )
    return MaintenanceWindowResponse(**window)


@router.patch(
    "/maintenance-windows/{window_id}",
    response_model=MaintenanceWindowResponse,
)
def update_maintenance_window(
    window_id: UUID,
    request: Request,
    window_data: MaintenanceWindowUpdateRequest,
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> MaintenanceWindowResponse:
    """Update a maintenance window."""
    tenant = _tenant_context(request)
    window = config_service.update_maintenance_window(
        actor_user_id=tenant.user_id,
        window_id=window_id,
        **window_data.model_dump(exclude_unset=True),
    )
    return MaintenanceWindowResponse(**window)


@router.post(
    "/maintenance-windows/{window_id}/cancel",
    response_model=MaintenanceWindowResponse,
)
def cancel_maintenance_window(
    window_id: UUID,
    request: Request,
    cancel_data: dict[str, Any],
    db: Session = Depends(get_session),
    config_service: ConfigService = Depends(get_config_service),
) -> MaintenanceWindowResponse:
    """Cancel a maintenance window."""
    tenant = _tenant_context(request)
    window = config_service.cancel_maintenance_window(
        actor_user_id=tenant.user_id,
        window_id=window_id,
        reason=cancel_data["reason"],
    )
    return MaintenanceWindowResponse(**window)


def get_config_service(
    db: Session = Depends(get_session),
) -> ConfigService:
    return ConfigService(db)
