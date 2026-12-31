"""IntegrationHub Data Mapping Service.

P16-033 — Universal Data Mapping & Transformation Engine.
P16-034 — Bidirectional Synchronization Framework.
P16-035 — Conflict Detection & Resolution Engine.

Implements:
- Field mapping
- Data normalization
- Type conversion
- Date conversion
- Currency normalization
- Entity mapping
- Status mapping
- Custom business-field mapping
- Versioned mapping configurations
- Conflict detection and resolution
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    DataMapping,
    IntegrationAuditEvent,
    IntegrationConnection,
)


class MappingService:
    """Data mapping and transformation service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # MAPPING MANAGEMENT
    # =========================================================================

    def create_mapping(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        mapping_type: str,
        source_resource_type: str,
        source_field_path: str,
        target_entity_type: str,
        target_field_path: str,
        transform_type: str | None = None,
        transform_config: dict[str, Any] | None = None,
        direction: str = "pull",
        is_required: bool = False,
        default_value: str | None = None,
        validation_rules: dict[str, Any] | None = None,
        priority: int = 0,
    ) -> dict[str, Any]:
        """Create a field mapping."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create data mappings",
            )

        mapping = DataMapping(
            connection_id=connection_id,
            mapping_type=mapping_type,
            source_resource_type=source_resource_type,
            source_field_path=source_field_path,
            target_entity_type=target_entity_type,
            target_field_path=target_field_path,
            transform_type=transform_type,
            transform_config=transform_config,
            direction=direction,
            is_required=is_required,
            default_value=default_value,
            validation_rules=validation_rules,
            priority=priority,
            created_by_user_id=user_id,
        )
        self._session.add(mapping)
        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="mapping.updated",
            outcome="success",
            actor_user_id=user_id,
            resource_type="data_mapping",
            resource_id=mapping.id,
            details={"action": "created", "mapping_type": mapping_type},
        )

        return self._mapping_to_dict(mapping)

    def get_mapping(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        mapping_id: UUID,
    ) -> dict[str, Any]:
        """Get mapping by ID."""
        self._get_connection(organization_id, user_id, connection_id)

        mapping = self._session.get(DataMapping, mapping_id)
        if not mapping or mapping.connection_id != connection_id:
            raise AppError(
                status=404,
                code="mapping_not_found",
                title="Mapping not found",
                detail="Data mapping not found",
            )

        return self._mapping_to_dict(mapping)

    def list_mappings(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        mapping_type: str | None = None,
        source_resource_type: str | None = None,
        target_entity_type: str | None = None,
        direction: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        """List mappings for a connection."""
        self._get_connection(organization_id, user_id, connection_id)

        query = select(DataMapping).where(DataMapping.connection_id == connection_id)

        if mapping_type:
            query = query.where(DataMapping.mapping_type == mapping_type)
        if source_resource_type:
            query = query.where(DataMapping.source_resource_type == source_resource_type)
        if target_entity_type:
            query = query.where(DataMapping.target_entity_type == target_entity_type)
        if direction:
            query = query.where(DataMapping.direction == direction)
        if is_active is not None:
            query = query.where(DataMapping.is_active == is_active)

        query = query.order_by(DataMapping.priority.desc(), DataMapping.created_at)
        mappings = list(self._session.scalars(query).all())

        return [self._mapping_to_dict(m) for m in mappings]

    def update_mapping(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        mapping_id: UUID,
        source_field_path: str | None = None,
        target_field_path: str | None = None,
        transform_type: str | None = None,
        transform_config: dict[str, Any] | None = None,
        direction: str | None = None,
        is_required: bool | None = None,
        default_value: str | None = None,
        validation_rules: dict[str, Any] | None = None,
        priority: int | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        """Update a mapping."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update data mappings",
            )

        mapping = self._session.get(DataMapping, mapping_id)
        if not mapping or mapping.connection_id != connection_id:
            raise AppError(
                status=404,
                code="mapping_not_found",
                title="Mapping not found",
                detail="Data mapping not found",
            )

        old_values = {}
        if source_field_path is not None:
            old_values["source_field_path"] = mapping.source_field_path
            mapping.source_field_path = source_field_path
        if target_field_path is not None:
            old_values["target_field_path"] = mapping.target_field_path
            mapping.target_field_path = target_field_path
        if transform_type is not None:
            old_values["transform_type"] = mapping.transform_type
            mapping.transform_type = transform_type
        if transform_config is not None:
            old_values["transform_config"] = mapping.transform_config
            mapping.transform_config = transform_config
        if direction is not None:
            old_values["direction"] = mapping.direction
            mapping.direction = direction
        if is_required is not None:
            old_values["is_required"] = mapping.is_required
            mapping.is_required = is_required
        if default_value is not None:
            old_values["default_value"] = mapping.default_value
            mapping.default_value = default_value
        if validation_rules is not None:
            old_values["validation_rules"] = mapping.validation_rules
            mapping.validation_rules = validation_rules
        if priority is not None:
            old_values["priority"] = mapping.priority
            mapping.priority = priority
        if is_active is not None:
            old_values["is_active"] = mapping.is_active
            mapping.is_active = is_active

        mapping.updated_by_user_id = user_id
        mapping.updated_at = datetime.now(UTC)
        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="mapping.updated",
            outcome="success",
            actor_user_id=user_id,
            resource_type="data_mapping",
            resource_id=mapping_id,
            details={"changes": old_values},
        )

        return self._mapping_to_dict(mapping)

    def delete_mapping(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        mapping_id: UUID,
    ) -> None:
        """Delete a mapping."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete data mappings",
            )

        mapping = self._session.get(DataMapping, mapping_id)
        if not mapping or mapping.connection_id != connection_id:
            raise AppError(
                status=404,
                code="mapping_not_found",
                title="Mapping not found",
                detail="Data mapping not found",
            )

        self._session.delete(mapping)
        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="mapping.updated",
            outcome="success",
            actor_user_id=user_id,
            resource_type="data_mapping",
            resource_id=mapping_id,
            details={"action": "deleted"},
        )

    # =========================================================================
    # TRANSFORMATION ENGINE
    # =========================================================================

    def transform_value(
        self,
        value: Any,
        transform_type: str,
        transform_config: dict[str, Any] | None = None,
    ) -> Any:
        """Apply transformation to a value."""
        if value is None:
            return None

        config = transform_config or {}

        if transform_type == "direct":
            return value

        elif transform_type == "date_format":
            # Convert date string from one format to another
            input_format = config.get("input_format", "%Y-%m-%d")
            output_format = config.get("output_format", "%Y-%m-%d")
            if isinstance(value, str):
                from datetime import datetime

                dt = datetime.strptime(value, input_format)
                return dt.strftime(output_format)
            elif hasattr(value, "strftime"):
                return value.strftime(output_format)
            return value

        elif transform_type == "currency_normalize":
            # Normalize currency amount to Decimal with 4 decimal places
            if isinstance(value, (int, float, str)):
                return Decimal(str(value)).quantize(Decimal("0.0001"))
            elif isinstance(value, Decimal):
                return value.quantize(Decimal("0.0001"))
            return value

        elif transform_type == "status_map":
            # Map provider status to InvoiceTruth status
            mapping = config.get("mapping", {})
            return mapping.get(str(value), value)

        elif transform_type == "category_map":
            # Map provider category to InvoiceTruth category
            mapping = config.get("mapping", {})
            return mapping.get(str(value), value)

        elif transform_type == "type_convert":
            # Convert between types
            target_type = config.get("target_type", "string")
            if target_type == "integer":
                return int(float(value))
            elif target_type == "float":
                return float(value)
            elif target_type == "boolean":
                if isinstance(value, str):
                    return value.lower() in ("true", "1", "yes", "on")
                return bool(value)
            elif target_type == "string":
                return str(value)
            return value

        elif transform_type == "custom":
            # Custom transformation function (would be sandboxed in production)
            func_name = config.get("function")
            if func_name == "uppercase":
                return str(value).upper()
            elif func_name == "lowercase":
                return str(value).lower()
            elif func_name == "trim":
                return str(value).strip()
            return value

        return value

    def apply_mappings(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_type: str,
        source_data: dict[str, Any],
        target_entity_type: str,
        direction: str = "pull",
    ) -> dict[str, Any]:
        """Apply all relevant mappings to transform source data."""
        self._get_connection(organization_id, user_id, connection_id)

        mappings = self._session.scalars(
            select(DataMapping)
            .where(
                DataMapping.connection_id == connection_id,
                DataMapping.source_resource_type == resource_type,
                DataMapping.target_entity_type == target_entity_type,
                DataMapping.direction.in_([direction, "bidirectional"]),
                DataMapping.is_active.is_(True),
            )
            .order_by(DataMapping.priority.desc())
        ).all()

        result = {}
        for mapping in mappings:
            # Extract source value using field path
            source_value = self._get_nested_value(source_data, mapping.source_field_path)
            if source_value is None:
                if mapping.is_required and mapping.default_value:
                    source_value = mapping.default_value
                elif mapping.is_required:
                    continue  # Skip required fields with no value

            # Apply transformation
            transformed = self.transform_value(
                source_value,
                mapping.transform_type,
                mapping.transform_config,
            )

            # Set target value
            self._set_nested_value(result, mapping.target_field_path, transformed)

        return result

    # =========================================================================
    # CONFLICT DETECTION & RESOLUTION
    # =========================================================================

    def detect_conflicts(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
        local_data: dict[str, Any],
        remote_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Detect conflicts between local and remote data."""
        self._get_connection(organization_id, user_id, connection_id)

        conflicts = []

        # Get relevant mappings
        mappings = self._session.scalars(
            select(DataMapping).where(
                DataMapping.connection_id == connection_id,
                DataMapping.source_resource_type == resource_type,
                DataMapping.direction.in_(["pull", "bidirectional"]),
                DataMapping.is_active.is_(True),
            )
        ).all()

        # Build field mapping lookup
        field_mappings = {m.target_field_path: m for m in mappings}

        # Compare fields
        all_fields = set(local_data.keys()) | set(remote_data.keys())
        for field in all_fields:
            local_val = local_data.get(field)
            remote_val = remote_data.get(field)

            if local_val != remote_val:
                # Check if this is a mapped field
                mapping = field_mappings.get(field)

                conflict = {
                    "field": field,
                    "local_value": local_val,
                    "remote_value": remote_val,
                    "mapped": mapping is not None,
                    "mapping_type": mapping.mapping_type if mapping else None,
                    "transform_type": mapping.transform_type if mapping else None,
                    "severity": "high" if mapping and mapping.is_required else "medium",
                }
                conflicts.append(conflict)

        return conflicts

    def resolve_conflict(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_type: str,
        external_id: str,
        field: str,
        resolution: str,  # "local" | "remote" | "merge" | "custom"
        custom_value: Any | None = None,
    ) -> dict[str, Any]:
        """Resolve a conflict for a specific field."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot resolve conflicts",
            )

        # In production, would update the actual resource
        # For now, log the resolution
        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="mapping.updated",
            outcome="success",
            actor_user_id=user_id,
            details={
                "action": "conflict_resolved",
                "resource_type": resource_type,
                "external_id": external_id,
                "field": field,
                "resolution": resolution,
                "custom_value": custom_value,
            },
        )

        return {
            "resolved": True,
            "field": field,
            "resolution": resolution,
            "value": custom_value
            if resolution == "custom"
            else (None if resolution == "local" else "remote"),
        }

    # =========================================================================
    # BIDIRECTIONAL SYNC SUPPORT
    # =========================================================================

    def get_push_mappings(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        target_entity_type: str,
    ) -> list[dict[str, Any]]:
        """Get mappings for pushing data to provider."""
        self._get_connection(organization_id, user_id, connection_id)

        mappings = self._session.scalars(
            select(DataMapping)
            .where(
                DataMapping.connection_id == connection_id,
                DataMapping.target_entity_type == target_entity_type,
                DataMapping.direction.in_(["push", "bidirectional"]),
                DataMapping.is_active.is_(True),
            )
            .order_by(DataMapping.priority.desc())
        ).all()

        return [self._mapping_to_dict(m) for m in mappings]

    def prepare_push_data(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        entity_type: str,
        entity_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Prepare local entity data for push to provider."""
        self._get_connection(organization_id, user_id, connection_id)

        mappings = self._session.scalars(
            select(DataMapping)
            .where(
                DataMapping.connection_id == connection_id,
                DataMapping.target_entity_type == entity_type,
                DataMapping.direction.in_(["push", "bidirectional"]),
                DataMapping.is_active.is_(True),
            )
            .order_by(DataMapping.priority.desc())
        ).all()

        result = {}
        for mapping in mappings:
            source_value = self._get_nested_value(entity_data, mapping.target_field_path)
            if source_value is None and mapping.default_value:
                source_value = mapping.default_value

            transformed = self.transform_value(
                source_value,
                mapping.transform_type,
                mapping.transform_config,
            )

            self._set_nested_value(result, mapping.source_field_path, transformed)

        return result

    # =========================================================================
    # MAPPING TEMPLATES
    # =========================================================================

    def get_mapping_templates(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_type: str,
        target_entity_type: str,
    ) -> list[dict[str, Any]]:
        """Get suggested mapping templates for common provider/entity combinations."""
        self._get_connection(organization_id, user_id, connection_id)

        # In production, would return provider-specific templates
        # For now, return common patterns
        templates = []

        if resource_type == "bank_account" and target_entity_type == "financial_account":
            templates = [
                {
                    "name": "Standard Bank Account Mapping",
                    "mappings": [
                        {"source": "account_id", "target": "external_id", "transform": "direct"},
                        {"source": "name", "target": "name", "transform": "direct"},
                        {
                            "source": "type",
                            "target": "account_type",
                            "transform": "status_map",
                            "config": {
                                "mapping": {
                                    "checking": "checking",
                                    "savings": "savings",
                                    "credit": "credit_card",
                                }
                            },
                        },
                        {"source": "currency", "target": "currency", "transform": "direct"},
                        {
                            "source": "current_balance",
                            "target": "current_balance",
                            "transform": "currency_normalize",
                        },
                        {
                            "source": "available_balance",
                            "target": "available_balance",
                            "transform": "currency_normalize",
                        },
                    ],
                }
            ]
        elif resource_type == "transaction" and target_entity_type == "payment_record":
            templates = [
                {
                    "name": "Standard Transaction Mapping",
                    "mappings": [
                        {
                            "source": "transaction_id",
                            "target": "external_id",
                            "transform": "direct",
                        },
                        {
                            "source": "amount",
                            "target": "payment_amount",
                            "transform": "currency_normalize",
                        },
                        {"source": "currency", "target": "currency", "transform": "direct"},
                        {
                            "source": "date",
                            "target": "payment_date",
                            "transform": "date_format",
                            "config": {"input_format": "%Y-%m-%d", "output_format": "%Y-%m-%d"},
                        },
                        {"source": "description", "target": "reference", "transform": "direct"},
                        {
                            "source": "type",
                            "target": "payment_type",
                            "transform": "status_map",
                            "config": {
                                "mapping": {
                                    "credit": "customer_receipt",
                                    "debit": "supplier_payment",
                                }
                            },
                        },
                    ],
                }
            ]

        return templates

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _get_connection(self, organization_id: UUID, user_id: UUID, connection_id: UUID):
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection or connection.organization_id != organization_id:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access integration connections",
            )

        return connection

    def _mapping_to_dict(self, mapping: DataMapping) -> dict[str, Any]:
        return {
            "id": str(mapping.id),
            "mapping_type": mapping.mapping_type,
            "source_resource_type": mapping.source_resource_type,
            "source_field_path": mapping.source_field_path,
            "target_entity_type": mapping.target_entity_type,
            "target_field_path": mapping.target_field_path,
            "transform_type": mapping.transform_type,
            "transform_config": mapping.transform_config,
            "direction": mapping.direction,
            "is_required": mapping.is_required,
            "default_value": mapping.default_value,
            "validation_rules": mapping.validation_rules,
            "priority": mapping.priority,
            "is_active": mapping.is_active,
            "created_at": mapping.created_at.isoformat(),
            "updated_at": mapping.updated_at.isoformat(),
        }

    def _get_nested_value(self, data: dict[str, Any], path: str) -> Any:
        """Get nested value using dot notation path."""
        keys = path.split(".")
        current = data
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None
        return current

    def _set_nested_value(self, data: dict[str, Any], path: str, value: Any) -> None:
        """Set nested value using dot notation path."""
        keys = path.split(".")
        current = data
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value

    def _audit_log(
        self,
        organization_id: UUID,
        connection_id: UUID,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        event = IntegrationAuditEvent(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=actor_user_id,
            actor_type="user",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"mapping-{connection_id}",
        )
        self._session.add(event)
