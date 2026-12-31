"""WorkflowFlow Events & Audit services."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.workflowflow.domain.models import (
    WorkflowAuditEvent,
    WorkflowEvent,
)
from invoicetruth.workflowflow.repository.events import (
    WorkflowAuditEventRepository,
    WorkflowEventRepository,
)


class EventService:
    """Service for workflow event processing."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowEventRepository(session)
        self._auth = AuthorizationService(session)

    def publish_event(
        self,
        organization_id: UUID,
        event_type: str,
        payload: dict[str, Any],
        correlation_id: str,
        execution_id: UUID | None = None,
        idempotency_key: str | None = None,
        source: str = "workflowflow",
    ) -> WorkflowEvent:
        """Publish a workflow event."""
        event = WorkflowEvent(
            organization_id=organization_id,
            execution_id=execution_id,
            event_type=event_type,
            payload=payload,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            source=source,
        )
        return self._repo.create(event)

    def publish_event_with_idempotency(
        self,
        organization_id: UUID,
        event_type: str,
        payload: dict[str, Any],
        correlation_id: str,
        idempotency_key: str,
        execution_id: UUID | None = None,
        source: str = "workflowflow",
    ) -> WorkflowEvent | None:
        """Publish event with idempotency check."""
        # Check if already processed
        existing = self._repo.get_by_idempotency_key(idempotency_key)
        if existing:
            return existing

        return self.publish_event(
            organization_id=organization_id,
            event_type=event_type,
            payload=payload,
            correlation_id=correlation_id,
            execution_id=execution_id,
            idempotency_key=idempotency_key,
            source=source,
        )

    def process_pending_events(self, organization_id: UUID, limit: int = 100) -> int:
        """Process pending events (for event-driven execution)."""
        events = self._repo.list_unprocessed(organization_id, limit)
        processed = 0

        for event in events:
            try:
                # In production, would route to appropriate handler
                # For now, just mark as processed
                self._repo.mark_processed(event)
                processed += 1
            except Exception as e:
                self._repo.mark_processed(event, error=str(e))

        return processed

    def get_event(self, event_id: UUID) -> WorkflowEvent | None:
        return self._repo.get_by_id(event_id)

    def get_events_by_correlation(self, correlation_id: str) -> list[WorkflowEvent]:
        return self._repo.get_by_correlation_id(correlation_id)

    def get_events_by_execution(self, execution_id: UUID) -> list[WorkflowEvent]:
        return self._repo.list_by_execution(execution_id)


class AuditService:
    """Service for workflow audit trail."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = WorkflowAuditEventRepository(session)
        self._auth = AuthorizationService(session)

    def record_audit(
        self,
        organization_id: UUID,
        action: str,
        outcome: str,
        correlation_id: str,
        actor_user_id: UUID | None = None,
        execution_id: UUID | None = None,
        task_id: UUID | None = None,
        approval_request_id: UUID | None = None,
        definition_id: UUID | None = None,
        version_id: UUID | None = None,
        details: dict[str, Any] | None = None,
        reason_code: str | None = None,
    ) -> WorkflowAuditEvent:
        """Record an audit event."""
        audit = WorkflowAuditEvent(
            organization_id=organization_id,
            execution_id=execution_id,
            task_id=task_id,
            approval_request_id=approval_request_id,
            definition_id=definition_id,
            version_id=version_id,
            actor_user_id=actor_user_id,
            action=action,
            outcome=outcome,
            details=details,
            correlation_id=correlation_id,
            reason_code=reason_code,
        )
        return self._repo.create(audit)

    def get_audit_trail(
        self,
        organization_id: UUID,
        user_id: UUID,
        action: str | None = None,
        actor_user_id: UUID | None = None,
        execution_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[WorkflowAuditEvent]:
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="audit.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit trail",
            )

        return self._repo.list_by_organization(
            organization_id=organization_id,
            action=action,
            actor_user_id=actor_user_id,
            execution_id=execution_id,
            limit=limit,
            offset=offset,
        )

    def get_execution_audit(self, execution_id: UUID) -> list[WorkflowAuditEvent]:
        return self._repo.list_by_execution(execution_id)
