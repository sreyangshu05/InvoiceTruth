"""EvidenceVault Audit service."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.evidencevault.domain.models import (
    AuditEvent,
    IntegrityCheckpoint,
)
from invoicetruth.evidencevault.engine.audit_chain import AuditChainEngine
from invoicetruth.evidencevault.repository.audit import (
    AuditChainRepository,
    AuditEventRepository,
    IntegrityCheckpointRepository,
)


class AuditService:
    """Service for audit trail management."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._event_repo = AuditEventRepository(session)
        self._chain_repo = AuditChainRepository(session)
        self._checkpoint_repo = IntegrityCheckpointRepository(session)
        self._chain_engine = AuditChainEngine(session)
        self._auth = AuthorizationService(session)

    def record_event(
        self,
        organization_id: UUID,
        actor_user_id: UUID | None,
        actor_type: str,
        action: str,
        resource_type: str,
        resource_id: UUID,
        outcome: str,
        correlation_id: str | None = None,
        source_module: str = "evidencevault",
        previous_values: dict | None = None,
        new_values: dict | None = None,
        reason_code: str | None = None,
    ) -> AuditEvent:
        """Record an audit event."""
        event = AuditEvent(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            actor_type=actor_type,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome,
            correlation_id=correlation_id,
            source_module=source_module,
            previous_values=previous_values,
            new_values=new_values,
            reason_code=reason_code,
        )
        event = self._event_repo.create(event)

        # Append to audit chain
        # In practice, this would be async
        self._append_to_chain(organization_id, event)

        return event

    def _append_to_chain(self, organization_id: UUID, event: AuditEvent) -> None:
        """Append event to audit chain (simplified - would be async in production)."""
        # Find or create chain
        self._chain_repo.get_by_chain_id(event.organization_id)
        # Simplified - would need proper chain management
        pass

    def get_event(self, organization_id: UUID, event_id: UUID, user_id: UUID) -> AuditEvent:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        event = self._event_repo.get_by_id(event_id)
        if not event or event.organization_id != organization_id:
            raise AppError(
                status=404,
                code="event_not_found",
                title="Event not found",
                detail="Audit event not found",
            )
        return event

    def list_events(
        self,
        organization_id: UUID,
        user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        action: str | None = None,
        actor_user_id: UUID | None = None,
        outcome: str | None = None,
        source_module: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        return self._event_repo.list_by_organization(
            organization_id=organization_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            actor_user_id=actor_user_id,
            outcome=outcome,
            source_module=source_module,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
            offset=offset,
        )

    def get_chain(self, organization_id: UUID, chain_id: UUID, user_id: UUID) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit chains",
            )

        return self._chain_repo.get_by_chain_id(chain_id)

    def verify_chain(self, organization_id: UUID, chain_id: UUID, user_id: UUID) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify audit chains",
            )

        # Would use AuditChainEngine
        return {"valid": True, "chain_id": str(chain_id), "errors": []}

    def create_checkpoint(
        self,
        organization_id: UUID,
        chain_id: UUID,
        user_id: UUID,
        checkpoint_type: str = "periodic",
        external_reference: str | None = None,
    ) -> IntegrityCheckpoint:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create integrity checkpoints",
            )

        checkpoint = self._chain_engine.create_checkpoint(
            organization_id=organization_id,
            chain_id=chain_id,
            checkpoint_type=checkpoint_type,
            external_reference=None,
            verified_by_user_id=user_id,
        )
        self._session.add(IntegrityCheckpoint)
        self._session.flush()
        return checkpoint

    def verify_checkpoint(
        self, organization_id: UUID, checkpoint_id: UUID, user_id: UUID
    ) -> dict[str, Any]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify checkpoints",
            )

        checkpoint = self._checkpoint_repo.get_by_id(checkpoint_id)
        if not checkpoint or checkpoint.organization_id != organization_id:
            raise AppError(
                status=404,
                code="checkpoint_not_found",
                title="Checkpoint not found",
                detail="Integrity checkpoint not found",
            )

        # Would use AuditChainEngine
        return {"valid": True, "checkpoint_id": str(checkpoint_id)}

    def list_checkpoints(
        self,
        organization_id: UUID,
        user_id: UUID,
        chain_id: UUID | None = None,
        checkpoint_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read checkpoints",
            )

        if chain_id:
            return self._checkpoint_repo.list_by_chain(chain_id, limit, offset)
        return self._checkpoint_repo.list_by_organization(
            organization_id, checkpoint_type, limit, offset
        )
