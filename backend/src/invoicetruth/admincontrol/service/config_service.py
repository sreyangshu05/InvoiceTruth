"""AdminControl Configuration Service.

P17-019 — Central Platform Configuration Management.
P17-020 — Feature Flag & Controlled Rollout Engine.
P17-021 — Platform Maintenance & Availability Controls.
P17-022 — Platform Policy & Governance Management.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from invoicetruth.admincontrol.domain.models import (
    FeatureFlag,
    FeatureFlagAssignment,
    MaintenanceWindow,
    PlatformConfiguration,
)
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError


class ConfigService:
    """Platform configuration and feature flag management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # PLATFORM CONFIGURATION
    # =========================================================================

    def create_configuration(
        self,
        actor_user_id: UUID,
        key: str,
        value: dict[str, Any] | None,
        value_type: str,
        description: str | None,
        category: str,
        is_sensitive: bool = False,
        is_readonly: bool = False,
        validation_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a platform configuration."""
        if not self._has_platform_capability(actor_user_id, "platform_config.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create platform configurations",
            )

        # Validate key format
        if not key or not key.replace(".", "").replace("_", "").replace("-", "").isalnum():
            raise AppError(
                status=400,
                code="invalid_key",
                title="Invalid key",
                detail="Configuration key must be alphanumeric with dots, underscores, or hyphens",
            )

        # Check if key already exists
        existing = self._session.scalar(
            select(PlatformConfiguration).where(PlatformConfiguration.key == key)
        )
        if existing:
            raise AppError(
                status=409,
                code="key_exists",
                title="Configuration key exists",
                detail="A configuration with this key already exists",
            )

        # Validate value against schema if provided
        if validation_schema and value is not None:
            self._validate_value(value, value_type, validation_schema)

        config = PlatformConfiguration(
            key=key,
            value=value,
            value_type=value_type,
            description=description,
            category=category,
            is_sensitive=is_sensitive,
            is_readonly=is_readonly,
            validation_schema=validation_schema,
            changed_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            change_reason="Initial creation",
        )
        self._session.add(config)
        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="configuration.created",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="platform_configuration",
            resource_id=config.id,
            details={"key": key, "category": category},
        )

        return self._config_to_dict(config)

    def get_configuration(
        self,
        actor_user_id: UUID,
        key: str,
    ) -> dict[str, Any]:
        """Get a platform configuration by key."""
        if not self._has_platform_capability(actor_user_id, "platform_config.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read platform configurations",
            )

        config = self._session.scalar(
            select(PlatformConfiguration).where(PlatformConfiguration.key == key)
        )
        if not config:
            raise AppError(
                status=404,
                code="config_not_found",
                title="Configuration not found",
                detail="Configuration not found",
            )

        # Redact sensitive values unless user has permission
        if config.is_sensitive and not self._has_platform_capability(
            actor_user_id, "platform_config.read_sensitive"
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read sensitive configuration",
            )

        return self._config_to_dict(config)

    def list_configurations(
        self,
        actor_user_id: UUID,
        category: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List platform configurations."""
        if not self._has_platform_capability(actor_user_id, "platform_config.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list platform configurations",
            )

        query = select(PlatformConfiguration)
        if category:
            query = query.where(PlatformConfiguration.category == category)
        if is_active is not None:
            query = query.where(PlatformConfiguration.is_active.is_(is_active))

        query = (
            query.order_by(PlatformConfiguration.category, PlatformConfiguration.key)
            .limit(limit)
            .offset(offset)
        )

        configs = list(self._session.scalars(query).all())
        return [self._config_to_dict(c) for c in configs]

    def update_configuration(
        self,
        actor_user_id: UUID,
        key: str,
        value: dict[str, Any] | None = None,
        value_type: str | None = None,
        description: str | None = None,
        category: str | None = None,
        is_sensitive: bool | None = None,
        is_readonly: bool | None = None,
        validation_schema: dict[str, Any] | None = None,
        is_active: bool | None = None,
        effective_at: datetime | None = None,
        expires_at: datetime | None = None,
        change_reason: str | None = None,
    ) -> dict[str, Any]:
        """Update a platform configuration."""
        if not self._has_platform_capability(actor_user_id, "platform_config.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update platform configurations",
            )

        config = self._session.scalar(
            select(PlatformConfiguration).where(PlatformConfiguration.key == key)
        )
        if not config:
            raise AppError(
                status=404,
                code="config_not_found",
                title="Configuration not found",
                detail="Configuration not found",
            )

        if config.is_readonly and not self._has_platform_capability(
            actor_user_id, "platform_config.override_readonly"
        ):
            raise AppError(
                status=403,
                code="readonly_config",
                title="Read-only configuration",
                detail="This configuration is read-only",
            )

        old_version = config.version

        if value is not None:
            if config.validation_schema:
                self._validate_value(value, config.value_type, config.validation_schema)
            config.value = value
        if value_type is not None:
            config.value_type = value_type
        if description is not None:
            config.description = description
        if category is not None:
            config.category = category
        if is_sensitive is not None:
            config.is_sensitive = is_sensitive
        if is_readonly is not None:
            config.is_readonly = is_readonly
        if validation_schema is not None:
            config.validation_schema = validation_schema
        if is_active is not None:
            config.is_active = is_active
        if effective_at is not None:
            config.effective_at = effective_at
        if expires_at is not None:
            config.expires_at = expires_at

        config.version += 1
        config.previous_version = config.version - 1
        config.changed_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        config.change_reason = change_reason or "Manual update"
        config.change_summary = f"Updated from v{old_version} to v{config.version}"
        config.updated_at = datetime.now(UTC)

        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="configuration.changed",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="platform_configuration",
            resource_id=config.id,
            details={
                "key": key,
                "old_version": old_version,
                "new_version": config.version,
                "changed_fields": ["value"] if value is not None else [],
            },
        )

        return self._config_to_dict(config)

    def delete_configuration(
        self,
        actor_user_id: UUID,
        key: str,
    ) -> None:
        """Delete (archive) a platform configuration."""
        if not self._has_platform_capability(actor_user_id, "platform_config.delete"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete platform configurations",
            )

        config = self._session.scalar(
            select(PlatformConfiguration).where(PlatformConfiguration.key == key)
        )
        if not config:
            raise AppError(
                status=404,
                code="config_not_found",
                title="Configuration not found",
                detail="Configuration not found",
            )

        if config.is_readonly and not self._has_platform_capability(
            actor_user_id, "platform_config.override_readonly"
        ):
            raise AppError(
                status=403,
                code="readonly_config",
                title="Read-only configuration",
                detail="Cannot delete read-only configuration",
            )

        config.is_active = False
        config.updated_at = datetime.now(UTC)
        self._session.flush()

    def _validate_value(
        self,
        value: Any,
        value_type: str,
        validation_schema: dict[str, Any] | None,
    ) -> None:
        """Validate a configuration value against its schema."""
        if value_type == "integer":
            if not isinstance(value, int):
                raise AppError(
                    status=400,
                    code="invalid_type",
                    title="Invalid type",
                    detail=f"Expected integer, got {type(value).__name__}",
                )
        elif value_type == "float":
            if not isinstance(value, (int, float)):
                raise AppError(
                    status=400,
                    code="invalid_type",
                    title="Invalid type",
                    detail=f"Expected number, got {type(value).__name__}",
                )
        elif value_type == "boolean":
            if not isinstance(value, bool):
                raise AppError(
                    status=400,
                    code="invalid_type",
                    title="Invalid type",
                    detail=f"Expected boolean, got {type(value).__name__}",
                )
        elif value_type == "string":
            if not isinstance(value, str):
                raise AppError(
                    status=400,
                    code="invalid_type",
                    title="Invalid type",
                    detail=f"Expected string, got {type(value).__name__}",
                )
        elif value_type == "json":
            # JSON values can be any valid JSON
            pass
        elif value_type == "duration":
            if not isinstance(value, str):
                raise AppError(
                    status=400,
                    code="invalid_type",
                    title="Invalid type",
                    detail="Duration must be a string (e.g., '30m', '1h')",
                )

        if validation_schema:
            # Additional schema validation would go here
            pass

    # =========================================================================
    # FEATURE FLAGS
    # =========================================================================

    def create_feature_flag(
        self,
        actor_user_id: UUID,
        key: str,
        name: str,
        description: str | None,
        rollout_strategy: str = "global",
        target_tenant_ids: list[str] | None = None,
        target_role_ids: list[str] | None = None,
        rollout_percentage: int | None = None,
        scheduled_activation_at: datetime | None = None,
        scheduled_deactivation_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Create a feature flag."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create feature flags",
            )

        # Validate key format
        if not key or not key.replace("_", "").replace("-", "").isalnum():
            raise AppError(
                status=400,
                code="invalid_key",
                title="Invalid key",
                detail="Flag key must be alphanumeric with underscores or hyphens",
            )

        existing = self._session.scalar(select(FeatureFlag).where(FeatureFlag.key == key))
        if existing:
            raise AppError(
                status=409,
                code="flag_exists",
                title="Feature flag exists",
                detail="A feature flag with this key already exists",
            )

        # Validate rollout strategy
        if rollout_strategy == "percentage" and not rollout_percentage:
            raise AppError(
                status=400,
                code="invalid_rollout",
                title="Invalid rollout",
                detail="Percentage rollout requires rollout_percentage",
            )
        if rollout_strategy == "tenant" and not target_tenant_ids:
            raise AppError(
                status=400,
                code="invalid_rollout",
                title="Invalid rollout",
                detail="Tenant rollout requires target_tenant_ids",
            )
        if rollout_strategy == "role" and not target_role_ids:
            raise AppError(
                status=400,
                code="invalid_rollout",
                title="Invalid rollout",
                detail="Role rollout requires target_role_ids",
            )

        flag = FeatureFlag(
            key=key,
            name=name,
            description=description,
            rollout_strategy=rollout_strategy,
            target_tenant_ids=target_tenant_ids,
            target_role_ids=target_role_ids,
            rollout_percentage=rollout_percentage,
            scheduled_activation_at=scheduled_activation_at,
            scheduled_deactivation_at=scheduled_deactivation_at,
            created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
        )
        self._session.add(flag)
        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="feature_flag.created",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="feature_flag",
            resource_id=flag.id,
            details={"key": key, "strategy": rollout_strategy},
        )

        return self._flag_to_dict(flag)

    def get_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
    ) -> dict[str, Any]:
        """Get a feature flag by ID."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read feature flags",
            )

        flag = self._session.get(FeatureFlag, flag_id)
        if not flag:
            raise AppError(
                status=404,
                code="flag_not_found",
                title="Feature flag not found",
                detail="Feature flag not found",
            )

        return self._flag_to_dict(flag)

    def list_feature_flags(
        self,
        actor_user_id: UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List feature flags."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list feature flags",
            )

        query = select(FeatureFlag)
        if status:
            query = query.where(FeatureFlag.status == status)
        query = query.order_by(FeatureFlag.created_at.desc()).limit(limit).offset(offset)

        flags = list(self._session.scalars(query).all())
        return [self._flag_to_dict(f) for f in flags]

    def update_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
        name: str | None = None,
        description: str | None = None,
        rollout_strategy: str | None = None,
        target_tenant_ids: list[str] | None = None,
        target_role_ids: list[str] | None = None,
        rollout_percentage: int | None = None,
        scheduled_activation_at: datetime | None = None,
        scheduled_deactivation_at: datetime | None = None,
        status: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        """Update a feature flag."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update feature flags",
            )

        flag = self._session.get(FeatureFlag, flag_id)
        if not flag:
            raise AppError(
                status=404,
                code="flag_not_found",
                title="Feature flag not found",
                detail="Feature flag not found",
            )

        if name is not None:
            flag.name = name
        if description is not None:
            flag.description = description
        if rollout_strategy is not None:
            if rollout_strategy not in ("global", "tenant", "role", "percentage", "scheduled"):
                raise AppError(
                    status=400,
                    code="invalid_strategy",
                    title="Invalid rollout strategy",
                    detail="Invalid rollout strategy",
                )
            flag.rollout_strategy = rollout_strategy
        if target_tenant_ids is not None:
            flag.target_tenant_ids = target_tenant_ids
        if target_role_ids is not None:
            flag.target_role_ids = target_role_ids
        if rollout_percentage is not None:
            if not 0 <= rollout_percentage <= 100:
                raise AppError(
                    status=400,
                    code="invalid_percentage",
                    title="Invalid percentage",
                    detail="Rollout percentage must be 0-100",
                )
            flag.rollout_percentage = rollout_percentage
        if scheduled_activation_at is not None:
            flag.scheduled_activation_at = scheduled_activation_at
        if scheduled_deactivation_at is not None:
            flag.scheduled_deactivation_at = scheduled_deactivation_at
        if status is not None:
            if status not in ("inactive", "active", "archived"):
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail="Invalid status",
                )
            flag.status = status
        if is_active is not None:
            flag.is_active = is_active

        flag.updated_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        flag.updated_at = datetime.now(UTC)

        # If activating, check scheduled activation
        if is_active and not flag.is_active:
            flag.status = "active"
        elif not is_active and flag.is_active:
            flag.status = "inactive"

        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="feature_flag.updated",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="feature_flag",
            resource_id=flag_id,
            details={"changes": "updated"},
        )

        return self._flag_to_dict(flag)

    def activate_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
    ) -> dict[str, Any]:
        """Activate a feature flag."""
        return self.update_feature_flag(
            actor_user_id=actor_user_id,
            flag_id=flag_id,
            status="active",
            is_active=True,
        )

    def deactivate_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
    ) -> dict[str, Any]:
        """Deactivate a feature flag."""
        return self.update_feature_flag(
            actor_user_id=actor_user_id,
            flag_id=flag_id,
            status="inactive",
            is_active=False,
        )

    def delete_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
    ) -> None:
        """Archive a feature flag."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.delete"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete feature flags",
            )

        flag = self._session.get(FeatureFlag, flag_id)
        if not flag:
            raise AppError(
                status=404,
                code="flag_not_found",
                title="Feature flag not found",
                detail="Feature flag not found",
            )

        flag.status = "archived"
        flag.archived_at = datetime.now(UTC)
        flag.is_active = False
        self._session.flush()

    # =========================================================================
    # FEATURE FLAG ASSIGNMENTS
    # =========================================================================

    def assign_feature_flag(
        self,
        actor_user_id: UUID,
        flag_id: UUID,
        organization_id: UUID | None = None,
        role_id: UUID | None = None,
        override_type: str = "force_on",
        override_reason: str | None = None,
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Assign a feature flag override to a tenant or role."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.assign"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot assign feature flags",
            )

        if override_type not in ("force_on", "force_off", "inherit"):
            raise AppError(
                status=400,
                code="invalid_override",
                title="Invalid override type",
                detail="Override type must be force_on, force_off, or inherit",
            )

        if organization_id is None and role_id is None:
            raise AppError(
                status=400,
                code="missing_target",
                title="Missing target",
                detail="Must specify organization_id or role_id",
            )

        if organization_id and role_id:
            raise AppError(
                status=400,
                code="conflicting_targets",
                title="Conflicting targets",
                detail="Specify either organization_id or role_id, not both",
            )

        flag = self._session.get(FeatureFlag, flag_id)
        if not flag:
            raise AppError(
                status=404,
                code="flag_not_found",
                title="Feature flag not found",
                detail="Feature flag not found",
            )

        # Check for existing assignment
        existing = self._session.scalar(
            select(FeatureFlagAssignment).where(
                FeatureFlagAssignment.flag_id == flag_id,
                FeatureFlagAssignment.organization_id == organization_id,
                FeatureFlagAssignment.role_id == role_id,
            )
        )

        if existing:
            existing.override_type = override_type
            existing.override_reason = override_reason
            existing.expires_at = expires_at
            existing.is_active = True
            existing.assigned_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
            existing.updated_at = datetime.now(UTC)
            self._session.flush()
            return self._assignment_to_dict(existing)

        assignment = FeatureFlagAssignment(
            flag_id=flag_id,
            organization_id=organization_id,
            role_id=role_id,
            override_type=override_type,
            override_reason=override_reason,
            expires_at=expires_at,
            assigned_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
        )
        self._session.add(assignment)
        self._session.flush()

        return self._assignment_to_dict(assignment)

    def remove_assignment(
        self,
        actor_user_id: UUID,
        assignment_id: UUID,
    ) -> None:
        """Remove a feature flag assignment."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.unassign"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot remove feature flag assignments",
            )

        assignment = self._session.get(FeatureFlagAssignment, assignment_id)
        if not assignment:
            raise AppError(
                status=404,
                code="assignment_not_found",
                title="Assignment not found",
                detail="Feature flag assignment not found",
            )

        assignment.is_active = False
        self._session.flush()

    def list_assignments(
        self,
        actor_user_id: UUID,
        flag_id: UUID | None = None,
        organization_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List feature flag assignments."""
        if not self._has_platform_capability(actor_user_id, "feature_flag.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list feature flag assignments",
            )

        query = select(FeatureFlagAssignment).where(FeatureFlagAssignment.is_active.is_(True))
        if flag_id:
            query = query.where(FeatureFlagAssignment.flag_id == flag_id)
        if organization_id:
            query = query.where(FeatureFlagAssignment.organization_id == organization_id)

        query = query.order_by(FeatureFlagAssignment.assigned_at.desc()).limit(limit).offset(offset)

        assignments = list(self._session.scalars(query).all())
        return [self._assignment_to_dict(a) for a in assignments]

    # =========================================================================
    # MAINTENANCE WINDOWS
    # =========================================================================

    def create_maintenance_window(
        self,
        actor_user_id: UUID,
        name: str,
        description: str | None,
        maintenance_type: str,
        scheduled_start: datetime,
        scheduled_end: datetime,
        affected_services: list[str],
        affected_tenants: list[str] | None = None,
        notification_channels: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a maintenance window."""
        if not self._has_platform_capability(actor_user_id, "maintenance.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create maintenance windows",
            )

        if scheduled_start >= scheduled_end:
            raise AppError(
                status=400,
                code="invalid_time_range",
                title="Invalid time range",
                detail="Scheduled start must be before scheduled end",
            )

        valid_types = ("scheduled", "emergency", "planned", "rolling")
        if maintenance_type not in valid_types:
            raise AppError(
                status=400,
                code="invalid_maintenance_type",
                title="Invalid maintenance type",
                detail=f"Must be one of: {', '.join(valid_types)}",
            )

        window = MaintenanceWindow(
            name=name,
            description=description,
            maintenance_type=maintenance_type,
            scheduled_start=scheduled_start,
            scheduled_end=scheduled_end,
            affected_services=affected_services,
            affected_tenants=affected_tenants,
            notification_channels=notification_channels,
            created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
        )
        self._session.add(window)
        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="maintenance.scheduled",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="maintenance_window",
            resource_id=window.id,
            details={
                "name": name,
                "type": maintenance_type,
                "start": scheduled_start.isoformat(),
                "end": scheduled_end.isoformat(),
            },
        )

        return self._window_to_dict(window)

    def get_maintenance_window(
        self,
        actor_user_id: UUID,
        window_id: UUID,
    ) -> dict[str, Any]:
        """Get maintenance window details."""
        if not self._has_platform_capability(actor_user_id, "maintenance.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read maintenance windows",
            )

        window = self._session.get(MaintenanceWindow, window_id)
        if not window:
            raise AppError(
                status=404,
                code="window_not_found",
                title="Maintenance window not found",
                detail="Maintenance window not found",
            )

        return self._window_to_dict(window)

    def list_maintenance_windows(
        self,
        actor_user_id: UUID,
        status: str | None = None,
        maintenance_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List maintenance windows."""
        if not self._has_platform_capability(actor_user_id, "maintenance.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list maintenance windows",
            )

        query = select(MaintenanceWindow)
        if status:
            query = query.where(MaintenanceWindow.status == status)
        if maintenance_type:
            query = query.where(MaintenanceWindow.maintenance_type == maintenance_type)

        query = query.order_by(MaintenanceWindow.scheduled_start.desc()).limit(limit).offset(offset)

        windows = list(self._session.scalars(query).all())
        return [self._window_to_dict(w) for w in windows]

    def update_maintenance_window(
        self,
        actor_user_id: UUID,
        window_id: UUID,
        status: str | None = None,
        scheduled_start: datetime | None = None,
        scheduled_end: datetime | None = None,
        affected_services: list[str] | None = None,
        status_notes: str | None = None,
    ) -> dict[str, Any]:
        """Update a maintenance window."""
        if not self._has_platform_capability(actor_user_id, "maintenance.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update maintenance windows",
            )

        window = self._session.get(MaintenanceWindow, window_id)
        if not window:
            raise AppError(
                status=404,
                code="window_not_found",
                title="Maintenance window not found",
                detail="Maintenance window not found",
            )

        if status:
            valid_statuses = ("scheduled", "in_progress", "completed", "cancelled", "failed")
            if status not in valid_statuses:
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail=f"Status must be one of: {', '.join(valid_statuses)}",
                )
            window.status = status
            if status == "in_progress" and not window.actual_start:
                window.actual_start = datetime.now(UTC)
            elif status == "completed" and not window.actual_end:
                window.actual_end = datetime.now(UTC)
            elif status == "cancelled":
                window.cancelled_at = datetime.now(UTC)
                window.cancelled_by_user_id = UUID("00000000-0000-0000-0000-000000000000")

        if scheduled_start:
            window.scheduled_start = scheduled_start
        if scheduled_end:
            window.scheduled_end = scheduled_end
        if affected_services is not None:
            window.affected_services = affected_services

        window.updated_at = datetime.now(UTC)
        self._session.flush()

        return self._window_to_dict(window)

    def cancel_maintenance_window(
        self,
        actor_user_id: UUID,
        window_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Cancel a maintenance window."""
        if not self._has_platform_capability(actor_user_id, "maintenance.cancel"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot cancel maintenance windows",
            )

        window = self._session.get(MaintenanceWindow, window_id)
        if not window:
            raise AppError(
                status=404,
                code="window_not_found",
                title="Maintenance window not found",
                detail="Maintenance window not found",
            )

        if window.status in ("completed", "cancelled", "failed"):
            raise AppError(
                status=400,
                code="invalid_state",
                title="Invalid state",
                detail=f"Cannot cancel window with status: {window.status}",
            )

        window.status = "cancelled"
        window.cancelled_at = datetime.now(UTC)
        window.cancelled_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        window.cancellation_reason = reason
        self._session.flush()

        return self._window_to_dict(window)

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _config_to_dict(self, config) -> dict[str, Any]:
        return {
            "id": str(config.id),
            "key": config.key,
            "value": config.value,
            "value_type": config.value_type,
            "description": config.description,
            "category": config.category,
            "is_sensitive": config.is_sensitive,
            "is_readonly": config.is_readonly,
            "validation_schema": config.validation_schema,
            "version": config.version,
            "is_active": config.is_active,
            "effective_at": config.effective_at.isoformat() if config.effective_at else None,
            "expires_at": config.expires_at.isoformat() if config.expires_at else None,
            "created_at": config.created_at.isoformat(),
            "updated_at": config.updated_at.isoformat(),
        }

    def _flag_to_dict(self, flag) -> dict[str, Any]:
        return {
            "id": str(flag.id),
            "key": flag.key,
            "name": flag.name,
            "description": flag.description,
            "rollout_strategy": flag.rollout_strategy,
            "target_tenant_ids": flag.target_tenant_ids,
            "target_role_ids": flag.target_role_ids,
            "rollout_percentage": flag.rollout_percentage,
            "scheduled_activation_at": flag.scheduled_activation_at.isoformat()
            if flag.scheduled_activation_at
            else None,
            "scheduled_deactivation_at": flag.scheduled_deactivation_at.isoformat()
            if flag.scheduled_deactivation_at
            else None,
            "status": flag.status,
            "is_active": flag.is_active,
            "created_at": flag.created_at.isoformat(),
            "updated_at": flag.updated_at.isoformat(),
            "archived_at": flag.archived_at.isoformat() if flag.archived_at else None,
        }

    def _assignment_to_dict(self, assignment) -> dict[str, Any]:
        return {
            "id": str(assignment.id),
            "flag_id": str(assignment.flag_id),
            "organization_id": str(assignment.organization_id)
            if assignment.organization_id
            else None,
            "role_id": str(assignment.role_id) if assignment.role_id else None,
            "override_type": assignment.override_type,
            "override_reason": assignment.override_reason,
            "expires_at": assignment.expires_at.isoformat() if assignment.expires_at else None,
            "is_active": assignment.is_active,
            "assigned_at": assignment.assigned_at.isoformat(),
        }

    def _window_to_dict(self, window) -> dict[str, Any]:
        return {
            "id": str(window.id),
            "name": window.name,
            "description": window.description,
            "maintenance_type": window.maintenance_type,
            "status": window.status,
            "scheduled_start": window.scheduled_start.isoformat(),
            "scheduled_end": window.scheduled_end.isoformat(),
            "actual_start": window.actual_start.isoformat() if window.actual_start else None,
            "actual_end": window.actual_end.isoformat() if window.actual_end else None,
            "affected_services": window.affected_services,
            "affected_tenants": window.affected_tenants,
            "notification_channels": window.notification_channels,
            "executed_by_user_id": str(window.executed_by_user_id)
            if window.executed_by_user_id
            else None,
            "execution_notes": window.execution_notes,
            "created_at": window.created_at.isoformat(),
            "updated_at": window.updated_at.isoformat(),
            "cancelled_at": window.cancelled_at.isoformat() if window.cancelled_at else None,
            "cancellation_reason": window.cancellation_reason,
        }

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _log_admin_audit(
        self,
        organization_id: UUID | None,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        from invoicetruth.admincontrol.domain.models import AdministrativeAuditEvent

        event = AdministrativeAuditEvent(
            organization_id=organization_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            actor_type="platform_admin",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"config-{UUID('00000000-0000-0000-0000-000000000000')}",
        )
        self._session.add(event)
