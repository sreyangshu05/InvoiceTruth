"""IntegrationHub Connection Management Service.

P16-008 — Integration Connection Lifecycle Management.

Manages the complete lifecycle of integration connections:
- Not connected
- Authorization pending
- Connected
- Synchronizing
- Temporarily unavailable
- Authentication expired
- Permission revoked
- Error
- Disconnected
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    ExternalResource,
    IntegrationCapability,
    IntegrationConnection,
    IntegrationDefinition,
    IntegrationProvider,
)
from invoicetruth.integrationhub.sdk.registry import ProviderAdapter, get_provider


class ConnectionService:
    """Service for managing integration connections."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # PROVIDER DISCOVERY
    # =========================================================================

    def list_available_providers(
        self,
        organization_id: UUID,
        user_id: UUID,
        category: str | None = None,
    ) -> list[IntegrationProvider]:
        """List available integration providers for connection."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integrations",
            )

        query = select(IntegrationProvider).where(
            IntegrationProvider.status == "active",
        )

        if category:
            query = query.where(IntegrationProvider.category == category)

        query = query.order_by(IntegrationProvider.category, IntegrationProvider.display_name)
        return list(self._session.scalars(query).all())

    def get_provider_details(
        self,
        organization_id: UUID,
        user_id: UUID,
        provider_id: UUID,
    ) -> IntegrationProvider:
        """Get detailed provider information."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integrations",
            )

        provider = self._session.get(IntegrationProvider, provider_id)
        if not provider:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail="Integration provider not found",
            )

        return provider

    def list_definitions(
        self,
        organization_id: UUID,
        user_id: UUID,
        provider_id: UUID | None = None,
    ) -> list[IntegrationDefinition]:
        """List integration definitions (configuration templates)."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integrations",
            )

        query = select(IntegrationDefinition).where(
            IntegrationDefinition.is_active.is_(True),
        )

        if provider_id:
            query = query.where(IntegrationDefinition.provider_id == provider_id)

        query = query.order_by(IntegrationDefinition.name)
        return list(self._session.scalars(query).all())

    # =========================================================================
    # CONNECTION LIFECYCLE
    # =========================================================================

    def create_connection(
        self,
        organization_id: UUID,
        user_id: UUID,
        definition_id: UUID,
        name: str,
        description: str | None = None,
        sync_strategy: str = "incremental",
        sync_interval_minutes: int = 60,
    ) -> IntegrationConnection:
        """Create a new integration connection."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create integration connections",
            )

        # Validate definition
        definition = self._session.get(IntegrationDefinition, definition_id)
        if not definition or not definition.is_active:
            raise AppError(
                status=404,
                code="definition_not_found",
                title="Definition not found",
                detail="Integration definition not found or inactive",
            )

        # Check name uniqueness
        existing = self._session.scalar(
            select(IntegrationConnection).where(
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.definition_id == definition_id,
                IntegrationConnection.name == name,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
        if existing:
            raise AppError(
                status=409,
                code="connection_name_exists",
                title="Connection name exists",
                detail="A connection with this name already exists",
            )

        connection = IntegrationConnection(
            organization_id=organization_id,
            definition_id=definition_id,
            name=name,
            description=description,
            sync_strategy=sync_strategy,
            sync_interval_minutes=sync_interval_minutes,
            created_by_user_id=user_id,
        )

        provider_record = self._session.get(IntegrationProvider, definition.provider_id)
        if provider_record and provider_record.name == "invoicetruth_demo":
            connection.status = "connected"
            connection.status_reason = "Offline demo connector; synthetic records only"

        self._session.add(connection)
        self._session.flush()

        # Initialize capabilities from definition
        self._initialize_capabilities(connection, definition)

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection.id,
            event_type="connection.created",
            outcome="success",
            actor_user_id=user_id,
            details={"definition_id": str(definition_id), "name": name},
        )

        return connection

    def get_connection(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> IntegrationConnection:
        """Get connection by ID with authorization."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read integration connections",
            )

        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection or connection.organization_id != organization_id:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        return connection

    def list_connections(
        self,
        organization_id: UUID,
        user_id: UUID,
        status: str | None = None,
        definition_id: UUID | None = None,
    ) -> list[IntegrationConnection]:
        """List connections for an organization."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot list integration connections",
            )

        query = select(IntegrationConnection).where(
            IntegrationConnection.organization_id == organization_id,
            IntegrationConnection.is_deleted.is_(False),
        )

        if status:
            query = query.where(IntegrationConnection.status == status)
        if definition_id:
            query = query.where(IntegrationConnection.definition_id == definition_id)

        query = query.order_by(IntegrationConnection.updated_at.desc())
        return list(self._session.scalars(query).all())

    def update_connection(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        name: str | None = None,
        description: str | None = None,
        sync_strategy: str | None = None,
        sync_interval_minutes: int | None = None,
        sync_enabled: bool | None = None,
        selected_accounts: list[str] | None = None,
    ) -> IntegrationConnection:
        """Update connection configuration."""
        connection = self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update integration connections",
            )

        old_values = {}
        if name is not None and name != connection.name:
            old_values["name"] = connection.name
            connection.name = name
        if description is not None:
            old_values["description"] = connection.description
            connection.description = description
        if sync_strategy is not None:
            old_values["sync_strategy"] = connection.sync_strategy
            connection.sync_strategy = sync_strategy
        if sync_interval_minutes is not None:
            old_values["sync_interval_minutes"] = connection.sync_interval_minutes
            connection.sync_interval_minutes = sync_interval_minutes
        if sync_enabled is not None:
            old_values["sync_enabled"] = connection.sync_enabled
            connection.sync_enabled = sync_enabled
        if selected_accounts is not None:
            old_values["selected_accounts"] = connection.selected_accounts
            connection.selected_accounts = selected_accounts

        connection.updated_by_user_id = user_id
        connection.updated_at = datetime.now(UTC)
        self._session.flush()

        if old_values:
            self._audit_log(
                organization_id=organization_id,
                connection_id=connection.id,
                event_type="connection.updated",
                outcome="success",
                actor_user_id=user_id,
                details={
                    "changes": old_values,
                    "new_values": {
                        "name": connection.name,
                        "description": connection.description,
                        "sync_strategy": connection.sync_strategy,
                        "sync_interval_minutes": connection.sync_interval_minutes,
                        "sync_enabled": connection.sync_enabled,
                        "selected_accounts": connection.selected_accounts,
                    },
                },
            )

        return connection

    def delete_connection(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        preserve_history: bool = True,
    ) -> None:
        """Disconnect and soft-delete a connection."""
        connection = self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete integration connections",
            )

        if connection.status == "disconnected":
            raise AppError(
                status=400,
                code="already_disconnected",
                title="Already disconnected",
                detail="Connection is already disconnected",
            )

        # Update status
        connection.status = "disconnected"
        connection.disconnected_at = datetime.now(UTC)
        connection.updated_by_user_id = user_id
        connection.updated_at = datetime.now(UTC)

        # Optionally preserve sync history
        if not preserve_history:
            # Mark related records as deleted
            self._session.query(ExternalResource).filter(
                ExternalResource.connection_id == connection_id
            ).update({"is_deleted": True})

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection.id,
            event_type="connection.disconnected",
            outcome="success",
            actor_user_id=user_id,
            details={"preserve_history": preserve_history},
        )

    def get_connection_status(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Get detailed connection status including health."""
        connection = self.get_connection(organization_id, user_id, connection_id)

        # Get provider adapter for health check
        provider = self._get_provider_adapter(connection)
        health = None
        if provider:
            try:
                import asyncio

                health = asyncio.run(provider.health_check())
            except Exception:
                health = None

        # Get recent sync executions
        from invoicetruth.integrationhub.domain.models import SyncExecution

        recent_executions = self._session.scalars(
            select(SyncExecution)
            .where(
                SyncExecution.connection_id == connection_id,
            )
            .order_by(SyncExecution.created_at.desc())
            .limit(5)
        ).all()

        # Get active capabilities
        capabilities = self._session.scalars(
            select(IntegrationCapability).where(
                IntegrationCapability.connection_id == connection_id,
                IntegrationCapability.is_granted.is_(True),
            )
        ).all()

        return {
            "connection": {
                "id": str(connection.id),
                "name": connection.name,
                "status": connection.status,
                "status_reason": connection.status_reason,
                "status_updated_at": connection.status_updated_at.isoformat()
                if connection.status_updated_at
                else None,
                "sync_strategy": connection.sync_strategy,
                "sync_interval_minutes": connection.sync_interval_minutes,
                "sync_enabled": connection.sync_enabled,
                "last_sync_at": connection.last_sync_at.isoformat()
                if connection.last_sync_at
                else None,
                "last_sync_status": connection.last_sync_status,
                "last_sync_record_count": connection.last_sync_record_count,
                "next_sync_at": connection.next_sync_at.isoformat()
                if connection.next_sync_at
                else None,
                "consecutive_failures": connection.consecutive_failures,
                "last_error_at": connection.last_error_at.isoformat()
                if connection.last_error_at
                else None,
                "last_error_class": connection.last_error_class,
                "last_error_message": connection.last_error_message,
            },
            "health": {
                "healthy": health.healthy if health else None,
                "latency_ms": health.latency_ms if health else None,
                "error_rate": health.error_rate if health else None,
                "last_check": health.last_check if health else None,
                "degraded_reason": health.degraded_reason if health else None,
            }
            if health
            else None,
            "recent_executions": [
                {
                    "id": str(e.id),
                    "status": e.status,
                    "progress_percent": e.progress_percent,
                    "records_created": e.records_created,
                    "records_updated": e.records_updated,
                    "records_failed": e.records_failed,
                    "started_at": e.started_at.isoformat() if e.started_at else None,
                    "completed_at": e.completed_at.isoformat() if e.completed_at else None,
                    "duration_seconds": e.duration_seconds,
                }
                for e in recent_executions
            ],
            "capabilities": [
                {
                    "code": c.capability_code,
                    "display_name": c.display_name,
                    "granted": c.is_granted,
                    "granted_at": c.granted_at.isoformat() if c.granted_at else None,
                }
                for c in capabilities
            ],
        }

    # =========================================================================
    # EXTERNAL RESOURCES (ACCOUNT DISCOVERY)
    # =========================================================================

    def list_external_resources(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_type: str | None = None,
        status: str | None = None,
    ) -> list[ExternalResource]:
        """List discovered external resources."""
        self.get_connection(organization_id, user_id, connection_id)

        query = select(ExternalResource).where(
            ExternalResource.connection_id == connection_id,
        )

        if resource_type:
            query = query.where(ExternalResource.resource_type == resource_type)
        if status:
            query = query.where(ExternalResource.status == status)

        query = query.order_by(ExternalResource.resource_type, ExternalResource.display_name)
        return list(self._session.scalars(query).all())

    def refresh_resources(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Trigger account/resource discovery from provider."""
        connection = self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot refresh resources",
            )

        provider = self._get_provider_adapter(connection)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="This provider does not support account discovery",
            )

        if "account_discovery" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support account discovery",
            )

        # This would be called asynchronously in production
        # For now, return the interface
        return {
            "message": "Resource discovery initiated",
            "connection_id": str(connection_id),
            "provider": provider.provider_name,
        }

    def map_resource(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_id: UUID,
        entity_type: str,
        entity_id: UUID,
    ) -> ExternalResource:
        """Map external resource to InvoiceTruth entity."""
        self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot map resources",
            )

        resource = self._session.get(ExternalResource, resource_id)
        if not resource or resource.connection_id != connection_id:
            raise AppError(
                status=404,
                code="resource_not_found",
                title="Resource not found",
                detail="External resource not found",
            )

        # Validate entity type exists (would check against EntityLink in production)
        # For now, just update the mapping
        resource.mapped_entity_type = entity_type
        resource.mapped_entity_id = entity_id
        resource.mapping_confirmed_at = datetime.now(UTC)
        resource.mapping_confirmed_by_user_id = user_id

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="account.mapped",
            outcome="success",
            actor_user_id=user_id,
            resource_type="external_resource",
            resource_id=resource_id,
            details={
                "external_resource_id": str(resource_id),
                "entity_type": entity_type,
                "entity_id": str(entity_id),
            },
        )

        return resource

    def unmap_resource(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_id: UUID,
    ) -> ExternalResource:
        """Remove mapping between external resource and InvoiceTruth entity."""
        self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot unmap resources",
            )

        resource = self._session.get(ExternalResource, resource_id)
        if not resource or resource.connection_id != connection_id:
            raise AppError(
                status=404,
                code="resource_not_found",
                title="Resource not found",
                detail="External resource not found",
            )

        old_mapping = {
            "entity_type": resource.mapped_entity_type,
            "entity_id": str(resource.mapped_entity_id) if resource.mapped_entity_id else None,
        }

        resource.mapped_entity_type = None
        resource.mapped_entity_id = None
        resource.mapping_confirmed_at = None
        resource.mapping_confirmed_by_user_id = None

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="account.unmapped",
            outcome="success",
            actor_user_id=user_id,
            resource_type="external_resource",
            resource_id=resource_id,
            details={"previous_mapping": old_mapping},
        )

        return resource

    # =========================================================================
    # CAPABILITIES
    # =========================================================================

    def list_capabilities(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> list[IntegrationCapability]:
        """List capabilities for a connection."""
        self.get_connection(organization_id, user_id, connection_id)

        return list(
            self._session.scalars(
                select(IntegrationCapability)
                .where(
                    IntegrationCapability.connection_id == connection_id,
                )
                .order_by(IntegrationCapability.capability_code)
            ).all()
        )

    def grant_capability(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        capability_code: str,
    ) -> IntegrationCapability:
        """Grant a capability to a connection."""
        self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot grant capabilities",
            )

        capability = self._session.scalar(
            select(IntegrationCapability).where(
                IntegrationCapability.connection_id == connection_id,
                IntegrationCapability.capability_code == capability_code,
            )
        )

        if not capability:
            raise AppError(
                status=404,
                code="capability_not_found",
                title="Capability not found",
                detail=f"Capability '{capability_code}' not defined for this connection",
            )

        if capability.is_granted:
            raise AppError(
                status=400,
                code="already_granted",
                title="Already granted",
                detail=f"Capability '{capability_code}' is already granted",
            )

        capability.is_granted = True
        capability.granted_at = datetime.now(UTC)
        capability.granted_by_user_id = user_id

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="permission.changed",
            outcome="success",
            actor_user_id=user_id,
            details={"capability": capability_code, "action": "granted"},
        )

        return capability

    def revoke_capability(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        capability_code: str,
    ) -> IntegrationCapability:
        """Revoke a capability from a connection."""
        self.get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke capabilities",
            )

        capability = self._session.scalar(
            select(IntegrationCapability).where(
                IntegrationCapability.connection_id == connection_id,
                IntegrationCapability.capability_code == capability_code,
            )
        )

        if not capability:
            raise AppError(
                status=404,
                code="capability_not_found",
                title="Capability not found",
                detail=f"Capability '{capability_code}' not defined for this connection",
            )

        if not capability.is_granted:
            raise AppError(
                status=400,
                code="not_granted",
                title="Not granted",
                detail=f"Capability '{capability_code}' is not currently granted",
            )

        capability.is_granted = False
        capability.granted_at = None
        capability.granted_by_user_id = None

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="permission.changed",
            outcome="success",
            actor_user_id=user_id,
            details={"capability": capability_code, "action": "revoked"},
        )

        return capability

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _initialize_capabilities(
        self, connection: IntegrationConnection, definition: IntegrationDefinition
    ) -> None:
        """Initialize capabilities from definition."""
        # Create capability records based on definition's supported resources
        capability_codes = []

        # Map resource types to capability codes
        resource_capability_map = {
            "bank_account": "accounts.read",
            "transaction": "transactions.read",
            "account_balance": "balances.read",
            "supplier": "suppliers.read",
            "customer": "customers.read",
            "invoice": "invoices.read",
            "bill": "bills.read",
            "payment": "payments.read",
            "settlement": "settlements.read",
            "refund": "refunds.read",
            "chart_of_accounts": "chart_of_accounts.read",
        }

        for resource in definition.supported_resources:
            if resource in resource_capability_map:
                capability_codes.append(resource_capability_map[resource])

        # Add write capabilities based on sync_direction
        if definition.sync_direction in ("push", "bidirectional"):
            write_codes = [
                c.replace(".read", ".write") for c in capability_codes if c.endswith(".read")
            ]
            capability_codes.extend(write_codes)

        for code in capability_codes:
            capability = IntegrationCapability(
                connection_id=connection.id,
                capability_code=code,
                display_name=code.replace(".", " ").title(),
                description=f"Access to {code}",
                required_scopes=definition.required_scopes,
            )
            self._session.add(capability)

    def _get_provider_adapter(self, connection: IntegrationConnection) -> ProviderAdapter | None:
        """Get provider adapter for connection."""
        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        if not definition:
            return None

        provider = self._session.get(IntegrationProvider, definition.provider_id)
        if not provider:
            return None

        return get_provider(provider.name)

    def _audit_log(
        self,
        organization_id: UUID,
        connection_id: UUID | None,
        event_type: str,
        outcome: str,
        actor_user_id: UUID | None,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Log audit event."""
        from invoicetruth.integrationhub.domain.models import IntegrationAuditEvent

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
            correlation_id=f"conn-{connection_id or 'new'}",
        )
        self._session.add(event)
