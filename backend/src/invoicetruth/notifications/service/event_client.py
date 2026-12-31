"""Notification Event Client.

P18-004 — Event-Driven Notification Architecture.
P18-007 — Notification Creation Service.

Provides a unified interface for modules to publish events that trigger notifications.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.ids import new_id
from invoicetruth.jobs.repository import enqueue_job
from invoicetruth.notifications.domain.models import (
    BusinessEvent,
    NotificationEventProcessed,
    NotificationRecipient,
)
from invoicetruth.notifications.service.creation_service import NotificationCreationService


class NotificationEventClient:
    """Client for publishing business events to the notification system.

    Modules use this client to publish events. The notification routing engine
    processes these events asynchronously to create notifications.
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._creation = NotificationCreationService(session)

    def publish(
        self,
        event_type: str,
        organization_id: UUID,
        payload: dict[str, Any],
        correlation_id: str,
        source_module: str,
        idempotency_key: str | None = None,
        event_version: str = "1",
    ) -> BusinessEvent:
        """Publish a business event and create notifications.

        Args:
            event_type: Event type (e.g., "document.uploaded", "payment.reconciled")
            organization_id: Organization the event belongs to
            payload: Event data
            correlation_id: Correlation ID for request tracing
            source_module: Module name (documenthub, truthocr, paymatch, etc.)
            idempotency_key: Optional custom idempotency key (auto-generated if not provided)
            event_version: Event schema version

        Returns:
            The created BusinessEvent
        """
        # Generate idempotency key if not provided
        if idempotency_key is None:
            idempotency_key = f"{source_module}:{event_type}:{correlation_id}"

        # Check if already processed (idempotency)
        existing_processed = self._session.scalar(
            select(NotificationEventProcessed).where(
                NotificationEventProcessed.idempotency_key == idempotency_key
            )
        )
        if existing_processed:
            # Return existing event if found
            existing_event = self._session.get(BusinessEvent, existing_processed.event_id)
            if existing_event:
                return existing_event

        # Create the business event
        event = BusinessEvent(
            event_id=new_id(),
            event_type=event_type,
            event_version=event_version,
            source_module=source_module,
            organization_id=organization_id,
            correlation_id=correlation_id,
            payload=payload,
            idempotency_key=idempotency_key,
            timestamp=datetime.now(UTC),
            processed=False,
        )

        self._session.add(event)
        self._session.flush()

        # Record idempotency tracking
        processed = NotificationEventProcessed(
            processed_id=new_id(),
            event_id=event.event_id,
            idempotency_key=idempotency_key,
            processed_at=datetime.now(UTC),
            result="created",
        )
        self._session.add(processed)

        # Process event to create notifications (synchronously for now)
        # In production, this would be async via job queue
        self._process_event_to_notifications(event)

        # Mark event as processed
        event.processed = True
        event.processed_at = datetime.now(UTC)
        processed.notification_id = None  # Would link to created notification
        processed.result = "created"

        return event

    def _process_event_to_notifications(self, event: BusinessEvent) -> None:
        """Process a business event to create notifications for all channels."""
        template_key = self._resolve_template_key(event.event_type)
        # The creation service resolves active templates and its own safe
        # generic fallback. Keep template lookup in one place.
        notification = self._creation.create_from_event(
            event=event,
            template_key=template_key,
            custom_title=(
                "Workflow task assigned"
                if event.event_type == "workflow.task.assigned"
                else None
            ),
            custom_body=(
                f"{event.payload.get('task_title', 'A workflow task')} was assigned to you."
                if event.event_type == "workflow.task.assigned"
                else None
            ),
            deep_link_target=(
                "workflow_task" if event.event_type == "workflow.task.assigned" else None
            ),
            deep_link_target_id=(
                UUID(str(event.payload["task_id"]))
                if event.event_type == "workflow.task.assigned" and event.payload.get("task_id")
                else None
            ),
        )

        # Update processed record with notification ID
        processed = self._session.scalar(
            select(NotificationEventProcessed).where(
                NotificationEventProcessed.event_id == event.event_id
            )
        )
        if processed:
            processed.notification_id = notification.notification_id
        email_recipients = self._session.scalars(
            select(NotificationRecipient).where(
                NotificationRecipient.notification_id == notification.notification_id,
                NotificationRecipient.channel == "email",
                NotificationRecipient.status == "pending",
            )
        ).all()
        for recipient in email_recipients:
            enqueue_job(
                self._session,
                job_type="notification.email.deliver",
                payload={
                    "notification_id": str(notification.notification_id),
                    "recipient_id": str(recipient.recipient_id),
                    "organization_id": str(event.organization_id),
                },
                correlation_id=event.correlation_id,
                idempotency_key=f"notification.email:{recipient.recipient_id}",
            )

    def publish_batch(
        self,
        events: list[dict[str, Any]],
    ) -> list[BusinessEvent]:
        """Publish multiple events in a batch."""
        created = []
        for event_data in events:
            event = self.publish(
                event_type=event_data["event_type"],
                organization_id=event_data["organization_id"],
                payload=event_data["payload"],
                correlation_id=event_data["correlation_id"],
                source_module=event_data["source_module"],
                idempotency_key=event_data.get("idempotency_key"),
                event_version=event_data.get("event_version", "1"),
            )
            created.append(event)

        return created

    def get_event(self, event_id: UUID) -> BusinessEvent | None:
        """Get a business event by ID."""
        return self._session.get(BusinessEvent, event_id)

    def get_events_by_correlation(
        self,
        correlation_id: str,
        organization_id: UUID | None = None,
    ) -> list[BusinessEvent]:
        """Get events by correlation ID."""
        query = select(BusinessEvent).where(BusinessEvent.correlation_id == correlation_id)
        if organization_id:
            query = query.where(BusinessEvent.organization_id == organization_id)
        return list(self._session.scalars(query).all())

    def is_event_processed(self, idempotency_key: str) -> bool:
        """Check if an event has already been processed."""
        return (
            self._session.scalar(
                select(NotificationEventProcessed.id).where(
                    NotificationEventProcessed.idempotency_key == idempotency_key
                )
            )
            is not None
        )

    def _resolve_template_key(self, event_type: str) -> str:
        """Resolve template key from event type."""
        mapping = {
            "document.uploaded": "document.uploaded",
            "document.scan.completed": "document.scan_completed",
            "ocr.job.completed": "ocr.completed",
            "ocr.job.review_required": "ocr.review_required",
            "supplier.unresolved": "supplier.unresolved",
            "purchase_order.approved": "approval.approved",
            "discrepancy.detected": "discrepancy.detected",
            "delivery.delivered": "delivery.delivered",
            "delivery.exception": "delivery.exception",
            "payment.reconciled": "payment.reconciled",
            "payment.mismatch": "payment.mismatch",
            "investigation.assigned": "investigation.assigned",
            "approval.requested": "approval.requested",
            "evidence.access_requested": "evidence.access_requested",
            "integration.disconnected": "integration.disconnected",
            "subscription.limit_approaching": "subscription.limit_approaching",
            "security.incident.created": "security.incident",
            "workflow.task.assigned": "workflow.task.assigned",
        }
        return mapping.get(event_type, "generic.notification")


def get_event_client(session: Session) -> NotificationEventClient:
    """Dependency injection for NotificationEventClient."""
    return NotificationEventClient(session)
