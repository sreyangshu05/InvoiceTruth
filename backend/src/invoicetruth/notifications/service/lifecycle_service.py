"""Notification Lifecycle Service.

P18-006 — Notification Lifecycle & State Transition Engine.

Manages notification state transitions and enforces valid transitions.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.notifications.domain.models import (
    Notification,
    NotificationDeliveryAttempt,
    NotificationRecipient,
)


class NotificationLifecycleService:
    """Manages notification lifecycle and state transitions."""

    # Valid state transitions
    VALID_TRANSITIONS = {
        "created": ["pending", "suppressed", "cancelled"],
        "pending": ["queued", "suppressed", "cancelled"],
        "queued": ["processing", "cancelled"],
        "processing": ["sent_to_provider", "failed"],
        "sent_to_provider": ["delivered", "bounced", "rejected", "complained", "failed"],
        "delivered": ["read"],
        "bounced": ["suppressed", "retry"],
        "rejected": ["failed"],
        "complained": ["suppressed"],
        "failed": ["retry", "suppressed"],
        "retry": ["processing", "suppressed"],
        "suppressed": [],
        "cancelled": [],
        "read": [],
    }

    # Recipient valid transitions
    RECIPIENT_VALID_TRANSITIONS = {
        "pending": ["sent", "delivered", "read", "failed", "suppressed"],
        "sent": ["delivered", "read", "failed", "suppressed"],
        "delivered": ["read", "suppressed"],
        "read": ["suppressed"],
        "failed": ["sent", "suppressed"],
        "suppressed": [],
    }

    def __init__(self, session: Session) -> None:
        self._session = session

    # =========================================================================
    # NOTIFICATION STATE MANAGEMENT
    # =========================================================================

    def transition_notification(
        self,
        notification_id: UUID,
        new_status: str,
        error_message: str | None = None,
    ) -> Notification:
        """Transition a notification to a new status.

        Args:
            notification_id: Notification to transition
            new_status: Target status
            error_message: Optional error message for failed transitions

        Returns:
            Updated Notification

        Raises:
            AppError: If transition is invalid
        """
        notification = self._session.get(Notification, notification_id)
        if not notification:
            raise AppError(
                status=404,
                code="notification_not_found",
                title="Notification not found",
                detail="Notification not found",
            )

        current_status = notification.status

        if new_status not in self.VALID_TRANSITIONS.get(current_status, []):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot transition from '{current_status}' to '{new_status}'",
            )

        notification.status = new_status
        notification.updated_at = datetime.now(UTC)

        if error_message:
            notification.error_message = error_message

        if new_status in ["delivered", "read", "failed", "suppressed", "cancelled"]:
            notification.completed_at = datetime.now(UTC)

        self._session.flush()
        return notification

    def transition_recipient(
        self,
        recipient_id: UUID,
        new_status: str,
        error_message: str | None = None,
    ) -> NotificationRecipient:
        """Transition a notification recipient to a new status."""
        recipient = self._session.get(NotificationRecipient, recipient_id)
        if not recipient:
            raise AppError(
                status=404,
                code="recipient_not_found",
                title="Recipient not found",
                detail="Notification recipient not found",
            )

        current_status = recipient.status

        if new_status not in self.RECIPIENT_VALID_TRANSITIONS.get(current_status, []):
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail=f"Cannot transition recipient from '{current_status}' to '{new_status}'",
            )

        recipient.status = new_status
        recipient.updated_at = datetime.now(UTC)

        if new_status == "read":
            recipient.read_at = datetime.now(UTC)
        elif new_status == "delivered":
            recipient.delivered_at = datetime.now(UTC)
        elif new_status == "failed":
            recipient.failed_at = datetime.now(UTC)
            recipient.error_message = error_message
        elif new_status == "suppressed":
            recipient.suppressed_at = datetime.now(UTC)
            recipient.suppression_reason = error_message

        self._session.flush()
        return recipient

    def record_delivery_attempt(
        self,
        notification_id: UUID,
        recipient_id: UUID,
        channel: str,
        provider_config_id: UUID | None,
        provider_name: str | None,
        attempt_number: int,
        status: str,
        provider_response: dict[str, Any] | None = None,
        error_class: str | None = None,
        error_message: str | None = None,
    ) -> NotificationDeliveryAttempt:
        """Record a delivery attempt."""
        attempt = NotificationDeliveryAttempt(
            notification_id=notification_id,
            recipient_id=recipient_id,
            channel=channel,
            provider_config_id=provider_config_id,
            provider_name=provider_name,
            attempt_number=attempt_number,
            status=status,
            provider_response=provider_response,
            error_class=error_class,
            error_message=error_message,
            sent_at=datetime.now(UTC)
            if status in ["accepted", "delivered", "bounced", "rejected", "complained", "deferred"]
            else None,
            delivered_at=datetime.now(UTC) if status == "delivered" else None,
        )

        self._session.add(attempt)
        self._session.flush()
        return attempt

    def mark_notification_queued(self, notification_id: UUID) -> Notification:
        """Mark notification as queued for processing."""
        return self.transition_notification(notification_id, "queued")

    def mark_notification_processing(self, notification_id: UUID) -> Notification:
        """Mark notification as being processed."""
        return self.transition_notification(notification_id, "processing")

    def mark_notification_sent_to_provider(
        self,
        notification_id: UUID,
        provider_name: str,
    ) -> Notification:
        """Mark notification as sent to provider."""
        notification = self.transition_notification(notification_id, "sent_to_provider")
        # Update all pending recipients to sent
        self._session.execute(
            update(NotificationRecipient)
            .where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.status == "pending",
            )
            .values(status="sent", updated_at=datetime.now(UTC))
        )
        return notification

    def mark_notification_delivered(
        self,
        notification_id: UUID,
        recipient_id: UUID | None = None,
    ) -> Notification:
        """Mark notification as delivered."""
        notification = self.transition_notification(notification_id, "delivered")

        if recipient_id:
            self.transition_recipient(recipient_id, "delivered")
        else:
            # Mark all sent recipients as delivered
            self._session.execute(
                update(NotificationRecipient)
                .where(
                    NotificationRecipient.notification_id == notification_id,
                    NotificationRecipient.status == "sent",
                )
                .values(
                    status="delivered",
                    delivered_at=datetime.now(UTC),
                    updated_at=datetime.now(UTC),
                )
            )

        return notification

    def mark_notification_read(
        self,
        notification_id: UUID,
        recipient_id: UUID,
    ) -> NotificationRecipient:
        """Mark notification as read by a specific recipient."""
        return self.transition_recipient(recipient_id, "read")

    def mark_notification_failed(
        self,
        notification_id: UUID,
        error_message: str,
        recipient_id: UUID | None = None,
    ) -> Notification:
        """Mark notification as failed."""
        notification = self.transition_notification(notification_id, "failed", error_message)

        if recipient_id:
            self.transition_recipient(recipient_id, "failed", error_message)
        else:
            # Mark all non-final recipients as failed
            self._session.execute(
                update(NotificationRecipient)
                .where(
                    NotificationRecipient.notification_id == notification_id,
                    NotificationRecipient.status.in_(["pending", "sent"]),
                )
                .values(
                    status="failed",
                    failed_at=datetime.now(UTC),
                    error_message=error_message,
                    updated_at=datetime.now(UTC),
                )
            )

        return notification

    def mark_notification_suppressed(
        self,
        notification_id: UUID,
        reason: str,
        recipient_id: UUID | None = None,
    ) -> Notification:
        """Mark notification as suppressed."""
        notification = self.transition_notification(notification_id, "suppressed", reason)

        if recipient_id:
            self.transition_recipient(recipient_id, "suppressed", reason)
        else:
            self._session.execute(
                update(NotificationRecipient)
                .where(
                    NotificationRecipient.notification_id == notification_id,
                    NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
                )
                .values(
                    status="suppressed",
                    suppressed_at=datetime.now(UTC),
                    suppression_reason=reason,
                    updated_at=datetime.now(UTC),
                )
            )

        return notification

    def mark_notification_cancelled(
        self,
        notification_id: UUID,
        reason: str,
    ) -> Notification:
        """Cancel a notification."""
        return self.transition_notification(notification_id, "cancelled", reason)

    def expire_notifications(self, batch_size: int = 1000) -> int:
        """Expire notifications past their expiry time.

        Returns:
            Number of notifications expired
        """
        now = datetime.now(UTC)

        # Expire notifications
        result = self._session.execute(
            update(Notification)
            .where(
                Notification.expires_at <= now,
                Notification.status.in_(
                    ["created", "pending", "queued", "processing", "sent_to_provider"]
                ),
            )
            .values(status="expired", updated_at=now)
        )

        expired_count = result.rowcount

        # Expire recipients
        self._session.execute(
            update(NotificationRecipient)
            .where(
                NotificationRecipient.notification_id.in_(
                    select(Notification.notification_id).where(
                        Notification.expires_at <= now,
                        Notification.status == "expired",
                    )
                ),
                NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
            )
            .values(status="expired", updated_at=now)
        )

        return expired_count

    def get_notification(self, notification_id: UUID) -> Notification | None:
        """Get notification by ID."""
        return self._session.get(Notification, notification_id)

    def get_recipient(self, recipient_id: UUID) -> NotificationRecipient | None:
        """Get recipient by ID."""
        return self._session.get(NotificationRecipient, recipient_id)

    def get_recipients_for_notification(
        self,
        notification_id: UUID,
    ) -> list[NotificationRecipient]:
        """Get all recipients for a notification."""
        return list(
            self._session.scalars(
                select(NotificationRecipient).where(
                    NotificationRecipient.notification_id == notification_id
                )
            ).all()
        )

    def get_delivery_attempts(
        self,
        notification_id: UUID,
        recipient_id: UUID | None = None,
    ) -> list[NotificationDeliveryAttempt]:
        """Get delivery attempts for a notification."""
        query = select(NotificationDeliveryAttempt).where(
            NotificationDeliveryAttempt.notification_id == notification_id
        )
        if recipient_id:
            query = query.where(NotificationDeliveryAttempt.recipient_id == recipient_id)
        return list(
            self._session.scalars(query.order_by(NotificationDeliveryAttempt.attempt_number)).all()
        )


def get_lifecycle_service(session: Session) -> NotificationLifecycleService:
    """Dependency injection for NotificationLifecycleService."""
    return NotificationLifecycleService(session)
