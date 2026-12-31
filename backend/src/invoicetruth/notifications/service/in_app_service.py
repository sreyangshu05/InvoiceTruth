"""In-App Notification Service.

P18-021 — In-App Notification API & Service Layer.
P18-022 — Global Notification Centre Interface.
P18-023 — Notification List, Filtering & Search.
P18-025 — Notification Read State & Synchronization.
P18-026 — Contextual Notification Deep Links & Action Handling.
P18-027 — Notification Grouping & Intelligent Aggregation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.notifications.domain.models import (
    Notification,
    NotificationRecipient,
)
from invoicetruth.notifications.service.lifecycle_service import NotificationLifecycleService
from invoicetruth.notifications.service.template_service import TemplateService


class InAppNotificationService:
    """In-app notification service for the notification center."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._lifecycle = NotificationLifecycleService(session)
        self._template_service = TemplateService(session)

    # =========================================================================
    # NOTIFICATION CENTER API
    # =========================================================================

    def list_notifications(
        self,
        user_id: UUID,
        organization_id: UUID | None = None,
        status: str | None = None,  # unread, read, all
        category: str | None = None,
        priority: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List notifications for a user."""
        query = (
            select(NotificationRecipient, Notification)
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
            )
        )

        if organization_id:
            query = query.where(Notification.organization_id == organization_id)

        if status == "unread":
            query = query.where(NotificationRecipient.status.in_(["pending", "sent", "delivered"]))
        elif status == "read":
            query = query.where(NotificationRecipient.status == "read")
        elif status:
            query = query.where(NotificationRecipient.status == status)

        if category:
            query = query.where(Notification.category == category)

        if priority:
            query = query.where(Notification.priority == priority)

        query = query.order_by(Notification.created_at.desc()).limit(limit).offset(offset)

        results = []
        for recipient, notification in self._session.execute(query).all():
            results.append(self._notification_to_dict(notification, recipient))

        return results

    def get_notification(
        self,
        user_id: UUID,
        notification_id: UUID,
    ) -> dict[str, Any] | None:
        """Get a single notification for a user."""
        result = self._session.execute(
            select(NotificationRecipient, Notification)
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                Notification.notification_id == notification_id,
            )
        ).first()

        if not result:
            return None

        recipient, notification = result
        return self._notification_to_dict(notification, recipient)

    def get_unread_count(
        self,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> int:
        """Get unread notification count for a user."""
        query = select(func.count(NotificationRecipient.recipient_id)).where(
            NotificationRecipient.user_id == user_id,
            NotificationRecipient.channel == "in_app",
            NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
        )

        if organization_id:
            query = query.join(Notification).where(Notification.organization_id == organization_id)

        return self._session.scalar(query) or 0

    def mark_as_read(
        self,
        user_id: UUID,
        notification_id: UUID,
    ) -> NotificationRecipient:
        """Mark a notification as read."""
        recipient = self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                NotificationRecipient.notification_id == notification_id,
            )
        )

        if not recipient:
            raise AppError(
                status=404,
                code="notification_not_found",
                title="Notification not found",
                detail="Notification not found for this user",
            )

        return self._lifecycle.transition_recipient(recipient.recipient_id, "read")

    def mark_as_unread(
        self,
        user_id: UUID,
        notification_id: UUID,
    ) -> NotificationRecipient:
        """Mark a notification as unread."""
        recipient = self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                NotificationRecipient.notification_id == notification_id,
            )
        )

        if not recipient:
            raise AppError(
                status=404,
                code="notification_not_found",
                title="Notification not found",
                detail="Notification not found for this user",
            )

        # Can only mark as unread if currently read
        if recipient.status != "read":
            raise AppError(
                status=400,
                code="invalid_state_transition",
                title="Invalid state transition",
                detail="Can only mark read notifications as unread",
            )

        return self._lifecycle.transition_recipient(recipient.recipient_id, "delivered")

    def mark_all_as_read(
        self,
        user_id: UUID,
        organization_id: UUID | None = None,
    ) -> int:
        """Mark all notifications as read for a user."""
        query = (
            update(NotificationRecipient)
            .where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
            )
            .values(
                status="read",
                read_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )

        if organization_id:
            query = query.where(
                NotificationRecipient.notification_id.in_(
                    select(Notification.notification_id).where(
                        Notification.organization_id == organization_id
                    )
                )
            )

        result = self._session.execute(query)
        return result.rowcount

    def dismiss_notification(
        self,
        user_id: UUID,
        notification_id: UUID,
    ) -> NotificationRecipient:
        """Dismiss (suppress) a notification for a user."""
        recipient = self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                NotificationRecipient.notification_id == notification_id,
            )
        )

        if not recipient:
            raise AppError(
                status=404,
                code="notification_not_found",
                title="Notification not found",
                detail="Notification not found for this user",
            )

        return self._lifecycle.transition_recipient(
            recipient.recipient_id, "suppressed", "Dismissed by user"
        )

    # =========================================================================
    # GROUPING & AGGREGATION
    # =========================================================================

    def get_grouped_notifications(
        self,
        user_id: UUID,
        organization_id: UUID | None = None,
        group_window_minutes: int = 5,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get notifications grouped by type and time window."""
        # Get ungrouped notifications
        notifications = self.list_notifications(
            user_id=user_id,
            organization_id=organization_id,
            status="unread",
            limit=limit * 3,  # Get more to allow for grouping
            offset=0,
        )

        # Group by category and time window
        groups = {}
        for notif in notifications:
            category = notif["category"]
            created = datetime.fromisoformat(notif["created_at"].replace("Z", "+00:00"))
            window_key = created.replace(
                minute=(created.minute // group_window_minutes) * group_window_minutes,
                second=0,
                microsecond=0,
            )

            group_key = f"{category}:{window_key.isoformat()}"

            if group_key not in groups:
                groups[group_key] = {
                    "group_key": group_key,
                    "category": category,
                    "window_start": window_key.isoformat(),
                    "window_end": (
                        window_key + timedelta(minutes=group_window_minutes)
                    ).isoformat(),
                    "notifications": [],
                    "count": 0,
                    "highest_priority": "info",
                }

            groups[group_key]["notifications"].append(notif)
            groups[group_key]["count"] += 1

            # Track highest priority
            priority_order = {"info": 0, "normal": 1, "important": 2, "urgent": 3, "critical": 4}
            if priority_order.get(notif["priority"], 0) > priority_order.get(
                groups[group_key]["highest_priority"], 0
            ):
                groups[group_key]["highest_priority"] = notif["priority"]

        # Convert to list and sort
        grouped = list(groups.values())
        grouped.sort(key=lambda g: g["window_start"], reverse=True)

        return grouped[offset : offset + limit]

    # =========================================================================
    # DEEP LINK HANDLING
    # =========================================================================

    def handle_deep_link(
        self,
        user_id: UUID,
        notification_id: UUID,
        token: str,
    ) -> dict[str, Any]:
        """Validate and handle a deep link click.

        Returns dict with target information for frontend routing.
        """
        # In production, would validate JWT token
        # For now, just verify notification exists and belongs to user
        notification = self.get_notification(user_id, notification_id)
        if not notification:
            raise AppError(
                status=404,
                code="notification_not_found",
                title="Notification not found",
                detail="Invalid or expired notification link",
            )

        # Mark as read if not already
        recipient = self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "in_app",
                NotificationRecipient.notification_id == notification_id,
            )
        )

        if recipient and recipient.status in ["pending", "sent", "delivered"]:
            self._lifecycle.transition_recipient(recipient.recipient_id, "read")

        return {
            "target_type": notification.get("deep_link_target"),
            "target_id": notification.get("deep_link_target_id"),
            "url": notification.get("deep_link"),
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _notification_to_dict(
        self,
        notification: Notification,
        recipient: NotificationRecipient,
    ) -> dict[str, Any]:
        """Convert notification and recipient to dict."""
        return {
            "notification_id": str(notification.notification_id),
            "recipient_id": str(recipient.recipient_id),
            "event_type": notification.event_type,
            "category": notification.category,
            "priority": notification.priority,
            "title": notification.title,
            "body": notification.body,
            "deep_link": notification.deep_link,
            "deep_link_target": notification.deep_link_target,
            "deep_link_target_id": str(notification.deep_link_target_id)
            if notification.deep_link_target_id
            else None,
            "status": recipient.status,
            "channel": recipient.channel,
            "read_at": recipient.read_at.isoformat() if recipient.read_at else None,
            "delivered_at": recipient.delivered_at.isoformat() if recipient.delivered_at else None,
            "created_at": notification.created_at.isoformat(),
            "expires_at": notification.expires_at.isoformat() if notification.expires_at else None,
        }


def get_in_app_service(session: Session) -> InAppNotificationService:
    """Dependency injection for InAppNotificationService."""
    return InAppNotificationService(session)
