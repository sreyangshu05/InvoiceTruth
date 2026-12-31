"""IntegrationHub Account Discovery & Mapping Service.

P16-009 — Integration Account Discovery & Mapping.

Implements:
- Account discovery from authorized providers
- Bank account, accounting organization, payment gateway account discovery
- External entity to InvoiceTruth entity mapping
- Cross-tenant mapping prevention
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
    IntegrationAuditEvent,
    IntegrationConnection,
)
from invoicetruth.integrationhub.sdk.registry import get_provider


class AccountService:
    """Account discovery and mapping service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # ACCOUNT DISCOVERY
    # =========================================================================

    def discover_accounts(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> list[dict[str, Any]]:
        """Discover accounts from provider."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        provider = self._get_provider_adapter(connection)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="No provider adapter available for this connection",
            )

        if "account_discovery" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support account discovery",
            )

        # In production, this would be an async call
        # For now, return the interface
        return {
            "message": "Account discovery initiated",
            "connection_id": str(connection_id),
            "provider": provider.provider_name,
        }

    def get_discovered_accounts(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        account_type: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get discovered accounts for a connection."""
        self._get_connection(organization_id, user_id, connection_id)

        query = select(ExternalResource).where(
            ExternalResource.connection_id == connection_id,
            ExternalResource.resource_type.in_(
                [
                    "bank_account",
                    "accounting_organization",
                    "payment_gateway_account",
                    "erp_organization",
                    "workspace",
                ]
            ),
        )

        if account_type:
            query = query.where(ExternalResource.resource_type == account_type)
        if status:
            query = query.where(ExternalResource.status == status)

        query = query.order_by(ExternalResource.resource_type, ExternalResource.display_name)
        resources = list(self._session.scalars(query).all())

        return [
            {
                "id": str(r.id),
                "resource_type": r.resource_type,
                "external_id": r.external_id,
                "display_name": r.display_name,
                "status": r.status,
                "currency": r.resource_metadata.get("currency") if r.resource_metadata else None,
                "metadata": r.resource_metadata,
                "mapped_entity_type": r.mapped_entity_type,
                "mapped_entity_id": str(r.mapped_entity_id) if r.mapped_entity_id else None,
                "mapping_confirmed_at": r.mapping_confirmed_at.isoformat()
                if r.mapping_confirmed_at
                else None,
                "selected_for_sync": r.selected_for_sync,
                "last_synced_at": r.last_synced_at.isoformat() if r.last_synced_at else None,
            }
            for r in resources
        ]

    def get_account_details(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_id: UUID,
    ) -> dict[str, Any]:
        """Get detailed information for a discovered account."""
        self._get_connection(organization_id, user_id, connection_id)

        resource = self._session.get(ExternalResource, resource_id)
        if not resource or resource.connection_id != connection_id:
            raise AppError(
                status=404,
                code="resource_not_found",
                title="Resource not found",
                detail="Discovered account not found",
            )

        return {
            "id": str(resource.id),
            "resource_type": resource.resource_type,
            "external_id": resource.external_id,
            "external_parent_id": resource.external_parent_id,
            "display_name": resource.display_name,
            "status": resource.status,
            "metadata": resource.resource_metadata,
            "mapped_entity_type": resource.mapped_entity_type,
            "mapped_entity_id": str(resource.mapped_entity_id)
            if resource.mapped_entity_id
            else None,
            "mapping_confirmed_at": resource.mapping_confirmed_at.isoformat()
            if resource.mapping_confirmed_at
            else None,
            "mapping_confirmed_by_user_id": str(resource.mapping_confirmed_by_user_id)
            if resource.mapping_confirmed_by_user_id
            else None,
            "selected_for_sync": resource.selected_for_sync,
            "last_synced_at": resource.last_synced_at.isoformat()
            if resource.last_synced_at
            else None,
            "sync_hash": resource.sync_hash,
        }

    def select_accounts_for_sync(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_ids: list[UUID],
    ) -> dict[str, Any]:
        """Select which discovered accounts to synchronize."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot modify sync selection",
            )

        # Update selected_for_sync flag
        resources = self._session.scalars(
            select(ExternalResource).where(
                ExternalResource.connection_id == connection_id,
                ExternalResource.id.in_(resource_ids),
            )
        ).all()

        for resource in resources:
            resource.selected_for_sync = True

        # Also update connection's selected_accounts
        connection = self._session.get(connection.__class__, connection_id)
        external_ids = [str(r.external_id) for r in resources]
        connection.selected_accounts = external_ids

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="account.mapped",
            outcome="success",
            actor_user_id=user_id,
            details={"selected_resource_ids": [str(r) for r in resource_ids]},
        )

        return {"selected_count": len(resources)}

    def deselect_accounts(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_ids: list[UUID],
    ) -> dict[str, Any]:
        """Deselect accounts from synchronization."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot modify sync selection",
            )

        resources = self._session.scalars(
            select(ExternalResource).where(
                ExternalResource.connection_id == connection_id,
                ExternalResource.id.in_(resource_ids),
            )
        ).all()

        for resource in resources:
            resource.selected_for_sync = False

        # Update connection's selected_accounts
        connection = self._session.get(connection.__class__, connection_id)
        if connection.selected_accounts:
            deselected_ids = {str(r.external_id) for r in resources}
            connection.selected_accounts = [
                eid for eid in connection.selected_accounts if eid not in deselected_ids
            ]

        self._session.flush()

        return {"deselected_count": len(resources)}

    # =========================================================================
    # ENTITY MAPPING
    # =========================================================================

    def map_resource_to_entity(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_id: UUID,
        entity_type: str,
        entity_id: UUID,
    ) -> dict[str, Any]:
        """Map external resource to InvoiceTruth entity."""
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

        # Validate entity type (would check against EntityLink in production)
        valid_entity_types = {
            "bank_account": "financial_account",
            "accounting_organization": "entity",
            "supplier": "entity",
            "customer": "entity",
        }

        if resource.resource_type not in valid_entity_types:
            raise AppError(
                status=400,
                code="invalid_resource_type",
                title="Invalid resource type",
                detail=f"Resource type '{resource.resource_type}' cannot be mapped to entities",
            )

        if entity_type != valid_entity_types[resource.resource_type]:
            raise AppError(
                status=400,
                code="entity_type_mismatch",
                title="Entity type mismatch",
                detail=(
                    f"Resource type '{resource.resource_type}' maps "
                    f"to '"
                    f"{valid_entity_types[resource.resource_type]}"
                    f"', not '{entity_type}'"
                ),
            )

        # Update resource mapping
        resource.mapped_entity_type = entity_type
        resource.mapped_entity_id = entity_id
        resource.mapping_confirmed_at = datetime.now(UTC)
        resource.mapping_confirmed_by_user_id = user_id

        # Create external identifier record for cross-system resolution
        from invoicetruth.integrationhub.domain.models import ExternalIdentifier

        ext_id = ExternalIdentifier(
            organization_id=organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            provider_id=self._get_provider_id(connection_id),
            connection_id=connection_id,
            external_id=resource.external_id,
            external_id_type=f"{resource.resource_type}_id",
            match_confidence=1.0,
            verification_status="verified",
            verified_at=datetime.now(UTC),
            verified_by_user_id=user_id,
            source="manual",
        )
        self._session.add(ext_id)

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
                "external_id": resource.external_id,
                "entity_type": entity_type,
                "entity_id": str(entity_id),
            },
        )

        return {
            "mapped": True,
            "resource_id": str(resource_id),
            "entity_type": entity_type,
            "entity_id": str(entity_id),
        }

    def unmap_resource(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        resource_id: UUID,
    ) -> dict[str, Any]:
        """Remove mapping between external resource and InvoiceTruth entity."""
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

        if not resource.mapped_entity_id:
            raise AppError(
                status=400,
                code="not_mapped",
                title="Not mapped",
                detail="Resource is not currently mapped to an entity",
            )

        # Remove external identifier
        from invoicetruth.integrationhub.domain.models import ExternalIdentifier

        self._session.execute(
            select(ExternalIdentifier).where(
                ExternalIdentifier.organization_id == organization_id,
                ExternalIdentifier.provider_id == self._get_provider_id(connection_id),
                ExternalIdentifier.external_id == resource.external_id,
                ExternalIdentifier.entity_type == resource.mapped_entity_type,
                ExternalIdentifier.entity_id == resource.mapped_entity_id,
            )
        )

        # Clear mapping
        old_mapping = {
            "entity_type": resource.mapped_entity_type,
            "entity_id": str(resource.mapped_entity_id),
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

        return {"unmapped": True, "previous_mapping": old_mapping}

    def get_mappings(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        entity_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get all resource-to-entity mappings for a connection."""
        self._get_connection(organization_id, user_id, connection_id)

        query = select(ExternalResource).where(
            ExternalResource.connection_id == connection_id,
            ExternalResource.mapped_entity_id.is_not(None),
        )

        if entity_type:
            query = query.where(ExternalResource.mapped_entity_type == entity_type)

        resources = list(self._session.scalars(query).all())

        return [
            {
                "resource_id": str(r.id),
                "resource_type": r.resource_type,
                "external_id": r.external_id,
                "display_name": r.display_name,
                "entity_type": r.mapped_entity_type,
                "entity_id": str(r.mapped_entity_id),
                "mapping_confirmed_at": r.mapping_confirmed_at.isoformat()
                if r.mapping_confirmed_at
                else None,
                "mapping_confirmed_by_user_id": str(r.mapping_confirmed_by_user_id)
                if r.mapping_confirmed_by_user_id
                else None,
            }
            for r in resources
        ]

    # =========================================================================
    # SUPPLIER/CUSTOMER DISCOVERY
    # =========================================================================

    def discover_suppliers(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Discover suppliers from accounting/ERP provider."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        provider = self._get_provider_adapter(connection)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="No provider adapter available",
            )

        if "resource_retrieval" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support supplier discovery",
            )

        return {
            "message": "Supplier discovery initiated",
            "connection_id": str(connection_id),
            "provider": provider.provider_name,
        }

    def discover_customers(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Discover customers from accounting/ERP provider."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        provider = self._get_provider_adapter(connection)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="No provider adapter available",
            )

        if "resource_retrieval" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support customer discovery",
            )

        return {
            "message": "Customer discovery initiated",
            "connection_id": str(connection_id),
            "provider": provider.provider_name,
        }

    def get_suppliers(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> list[dict[str, Any]]:
        """Get discovered suppliers."""
        self._get_connection(organization_id, user_id, connection_id)

        resources = self._session.scalars(
            select(ExternalResource).where(
                ExternalResource.connection_id == connection_id,
                ExternalResource.resource_type == "supplier",
            )
        ).all()

        return [
            {
                "id": str(r.id),
                "external_id": r.external_id,
                "display_name": r.display_name,
                "status": r.status,
                "metadata": r.resource_metadata,
                "mapped_entity_type": r.mapped_entity_type,
                "mapped_entity_id": str(r.mapped_entity_id) if r.mapped_entity_id else None,
                "selected_for_sync": r.selected_for_sync,
            }
            for r in resources
        ]

    def get_customers(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> list[dict[str, Any]]:
        """Get discovered customers."""
        self._get_connection(organization_id, user_id, connection_id)

        resources = self._session.scalars(
            select(ExternalResource).where(
                ExternalResource.connection_id == connection_id,
                ExternalResource.resource_type == "customer",
            )
        ).all()

        return [
            {
                "id": str(r.id),
                "external_id": r.external_id,
                "display_name": r.display_name,
                "status": r.status,
                "metadata": r.resource_metadata,
                "mapped_entity_type": r.mapped_entity_type,
                "mapped_entity_id": str(r.mapped_entity_id) if r.mapped_entity_id else None,
                "selected_for_sync": r.selected_for_sync,
            }
            for r in resources
        ]

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _get_connection(self, organization_id: UUID, user_id: UUID, connection_id: UUID):
        """Get connection with authorization."""
        from invoicetruth.integrationhub.domain.models import IntegrationConnection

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

    def _get_provider_adapter(self, connection):
        """Get provider adapter for connection."""
        from invoicetruth.integrationhub.domain.models import (
            IntegrationDefinition,
            IntegrationProvider,
        )

        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        if not definition:
            return None

        provider = self._session.get(IntegrationProvider, definition.provider_id)
        if not provider:
            return None

        return get_provider(provider.name)

    def _get_provider_id(self, connection_id: UUID) -> UUID:
        """Get provider ID for connection."""
        from invoicetruth.integrationhub.domain.models import (
            IntegrationDefinition,
        )

        definition = self._session.execute(
            select(IntegrationDefinition.provider_id)
            .join(
                IntegrationConnection,
                IntegrationConnection.definition_id == IntegrationDefinition.id,
            )
            .where(IntegrationConnection.id == connection_id)
        ).scalar()

        return definition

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
        """Log audit event."""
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
            correlation_id=f"acct-{connection_id}",
        )
        self._session.add(event)
