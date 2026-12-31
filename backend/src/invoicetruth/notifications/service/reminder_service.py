"""Notification Reminder Service.

P18-033 — Scheduled Communication & Reminder Engine.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import (
    Notification,
    NotificationRecipient,
    NotificationTemplate,
)
from invoicetruth.notifications.service.creation_service import NotificationCreationService
from invoicetruth.notifications.service.template_service import TemplateService


class ReminderService:
    """Scheduled reminder engine for pending actions."""

    # Reminder configurations per entity type
    REMINDER_CONFIGS = {
        "approval_pending": {
            "intervals_hours": [24, 72, 168],  # 1 day, 3 days, 1 week
            "max_reminders": 3,
            "template_key": "reminder.approval_pending",
            "category": "approval",
            "priority": "important",
        },
        "ocr_review_pending": {
            "intervals_hours": [4, 24, 72],
            "max_reminders": 3,
            "template_key": "reminder.ocr_review",
            "category": "document",
            "priority": "important",
        },
        "discrepancy_unresolved": {
            "intervals_hours": [24, 72, 168],
            "max_reminders": 3,
            "template_key": "reminder.discrepancy",
            "category": "discrepancy",
            "priority": "urgent",
        },
        "investigation_overdue": {
            "intervals_hours": [24, 72, 168],
            "max_reminders": 3,
            "template_key": "reminder.investigation",
            "category": "investigation",
            "priority": "important",
        },
        "invitation_expiring": {
            "intervals_hours": [24, 2],  # 24 hours before, 2 hours before
            "max_reminders": 2,
            "template_key": "reminder.invitation_expiring",
            "category": "invitation",
            "priority": "normal",
        },
        "integration_disconnected": {
            "intervals_hours": [1, 24, 72],
            "max_reminders": 3,
            "template_key": "reminder.integration_disconnected",
            "category": "integration",
            "priority": "urgent",
        },
    }

    def __init__(self, session: Session) -> None:
        self._session = session
        self._creation = NotificationCreationService(session)
        self._template = TemplateService(session)

    # =========================================================================
    # REMINDER SCHEDULING
    # =========================================================================

    def schedule_reminder(
        self,
        reminder_type: str,
        entity_id: UUID,
        organization_id: UUID,
        recipient_user_ids: list[UUID],
        initial_delay_hours: int = 0,
        custom_data: dict[str, Any] | None = None,
    ) -> list[Notification]:
        """Schedule reminders for a pending action.

        Creates reminder notifications at configured intervals.
        """
        if reminder_type not in self.REMINDER_CONFIGS:
            raise AppError(
                status=400,
                code="invalid_reminder_type",
                title="Invalid reminder type",
                detail=f"Unknown reminder type: {reminder_type}",
            )

        config = self.REMINDER_CONFIGS[reminder_type]
        notifications = []

        for i, interval_hours in enumerate(config["intervals_hours"]):
            if i >= config["max_reminders"]:
                break

            # Calculate send time
            send_at = datetime.now(UTC) + timedelta(hours=initial_delay_hours + interval_hours)

            # Create reminder notification (scheduled for future)
            # In production, would use a scheduled job queue
            # For now, create with future expiry
            notification = self._create_reminder_notification(
                reminder_type=reminder_type,
                entity_id=entity_id,
                organization_id=organization_id,
                recipient_user_ids=recipient_user_ids,
                reminder_number=i + 1,
                total_reminders=min(len(config["intervals_hours"]), config["max_reminders"]),
                custom_data=custom_data or {},
                send_at=send_at,
            )
            notifications.append(notification)

        return notifications

    def cancel_reminders(
        self,
        reminder_type: str,
        entity_id: UUID,
    ) -> int:
        """Cancel all pending reminders for an entity.

        Returns number of cancelled reminders.
        """
        # Find and cancel reminder notifications
        result = self._session.execute(
            select(Notification).where(
                Notification.event_type == f"reminder.{reminder_type}",
                Notification.payload["entity_id"].astext == str(entity_id),
                Notification.status.in_(["created", "pending", "queued"]),
            )
        )

        count = 0
        for notification in result.scalars().all():
            notification.status = "cancelled"
            notification.updated_at = datetime.now(UTC)
            count += 1

        return count

    def process_due_reminders(self) -> int:
        """Process reminders that are due to be sent.

        Called by scheduled job. Sends notifications that have reached their send time.
        """
        now = datetime.now(UTC)

        # Find pending reminders due to send
        due_reminders = list(
            self._session.scalars(
                select(Notification).where(
                    Notification.event_type.like("reminder.%"),
                    Notification.status == "pending",
                    Notification.payload["send_at"].astext <= now.isoformat(),
                )
            ).all()
        )

        sent_count = 0
        for reminder in due_reminders:
            try:
                # Transition to queued for processing
                reminder.status = "queued"
                reminder.updated_at = now
                sent_count += 1
            except Exception:
                pass

        self._session.flush()
        return sent_count

    def get_pending_reminders(
        self,
        entity_id: UUID | None = None,
        reminder_type: str | None = None,
    ) -> list[Notification]:
        """Get pending reminders."""
        query = select(Notification).where(
            Notification.event_type.like("reminder.%"),
            Notification.status.in_(["created", "pending", "queued"]),
        )

        if entity_id:
            query = query.where(Notification.payload["entity_id"].astext == str(entity_id))

        if reminder_type:
            query = query.where(Notification.event_type == f"reminder.{reminder_type}")

        return list(self._session.scalars(query).all())

    # =========================================================================
    # SPECIFIC REMINDER METHODS
    # =========================================================================

    def schedule_approval_reminders(
        self,
        approval_request_id: UUID,
        organization_id: UUID,
        approver_user_ids: list[UUID],
        approval_title: str,
        amount: str | None = None,
        due_date: datetime | None = None,
    ) -> list[Notification]:
        """Schedule approval reminders."""
        return self.schedule_reminder(
            reminder_type="approval_pending",
            entity_id=approval_request_id,
            organization_id=organization_id,
            recipient_user_ids=approver_user_ids,
            custom_data={
                "approval_title": approval_title,
                "amount": amount,
                "due_date": due_date.isoformat() if due_date else None,
            },
        )

    def schedule_ocr_review_reminders(
        self,
        document_id: UUID,
        organization_id: UUID,
        reviewer_user_ids: list[UUID],
        document_name: str,
    ) -> list[Notification]:
        """Schedule OCR review reminders."""
        return self.schedule_reminder(
            reminder_type="ocr_review_pending",
            entity_id=document_id,
            organization_id=organization_id,
            recipient_user_ids=reviewer_user_ids,
            custom_data={
                "document_name": document_name,
            },
        )

    def schedule_discrepancy_reminders(
        self,
        discrepancy_id: UUID,
        organization_id: UUID,
        recipient_user_ids: list[UUID],
        discrepancy_type: str,
        supplier_name: str,
    ) -> list[Notification]:
        """Schedule discrepancy reminders."""
        return self.schedule_reminder(
            reminder_type="discrepancy_unresolved",
            entity_id=discrepancy_id,
            organization_id=organization_id,
            recipient_user_ids=recipient_user_ids,
            custom_data={
                "discrepancy_type": discrepancy_type,
                "supplier_name": supplier_name,
            },
        )

    def schedule_invitation_reminders(
        self,
        invitation_id: UUID,
        organization_id: UUID,
        invited_email: str,
        inviter_name: str,
        expires_at: datetime,
    ) -> list[Notification]:
        """Schedule invitation expiration reminders."""
        # Calculate initial delay to reach first reminder time
        now = datetime.now(UTC)
        hours_until_expiry = (expires_at - now).total_seconds() / 3600

        # First reminder at 24h before expiry
        initial_delay = max(0, hours_until_expiry - 24)

        return self.schedule_reminder(
            reminder_type="invitation_expiring",
            entity_id=invitation_id,
            organization_id=organization_id,
            recipient_user_ids=[],  # Would send to inviter
            initial_delay_hours=int(initial_delay),
            custom_data={
                "invited_email": invited_email,
                "inviter_name": inviter_name,
                "expires_at": expires_at.isoformat(),
            },
        )

    def schedule_integration_reminders(
        self,
        integration_id: UUID,
        organization_id: UUID,
        recipient_user_ids: list[UUID],
        integration_name: str,
        provider: str,
    ) -> list[Notification]:
        """Schedule integration disconnected reminders."""
        return self.schedule_reminder(
            reminder_type="integration_disconnected",
            entity_id=integration_id,
            organization_id=organization_id,
            recipient_user_ids=recipient_user_ids,
            custom_data={
                "integration_name": integration_name,
                "provider": provider,
            },
        )

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _create_reminder_notification(
        self,
        reminder_type: str,
        entity_id: UUID,
        organization_id: UUID,
        recipient_user_ids: list[UUID],
        reminder_number: int,
        total_reminders: int,
        custom_data: dict[str, Any],
        send_at: datetime,
    ) -> Notification:
        """Create a single reminder notification."""
        config = self.REMINDER_CONFIGS[reminder_type]

        template = self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == config["template_key"],
                NotificationTemplate.channel == "in_app",
                NotificationTemplate.status == "active",
            )
        )

        if not template:
            template = self._get_default_reminder_template(reminder_type, custom_data)

        # Build variables
        variables = {
            "reminder_number": reminder_number,
            "total_reminders": total_reminders,
            **custom_data,
        }

        title = self._template._render_template(
            template.subject_template or template.name, variables
        )
        body = self._template._render_template(template.text_body_template, variables)

        # Create notification
        notification = Notification(
            event_id=new_id(),  # Would link to actual event in production
            event_type=f"reminder.{reminder_type}",
            organization_id=organization_id,
            priority=config["priority"],
            category=config["category"],
            title=title,
            body=body,
            idempotency_key=f"reminder:{reminder_type}:{entity_id}:{reminder_number}",
            status="pending",  # Will be queued when send_at arrives
            expires_at=send_at + timedelta(days=7),
        )

        # Store scheduling info in payload

        notification.payload = {
            "entity_id": str(entity_id),
            "reminder_type": reminder_type,
            "reminder_number": reminder_number,
            "send_at": send_at.isoformat(),
            **custom_data,
        }

        self._session.add(notification)
        self._session.flush()

        # Add recipients
        for user_id in recipient_user_ids:
            recipient = NotificationRecipient(
                notification_id=notification.notification_id,
                user_id=user_id,
                channel="in_app",
                status="pending",
            )
            self._session.add(recipient)

        return notification

    def _get_default_reminder_template(
        self, reminder_type: str, custom_data: dict[str, Any] | None = None
    ) -> NotificationTemplate:
        """Get or create default reminder template."""
        key = f"reminder.{reminder_type}"
        template = self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == key,
                NotificationTemplate.channel == "in_app",
            )
        )

        if not template:
            templates = {
                "approval_pending": {
                    "name": "Approval Pending Reminder",
                    "subject": (
                        "Reminder {{ reminder_number }}/{{ "
                        "total_reminders }}: Approval pending - {{ "
                        "approval_title }}"
                    ),
                    "html": (
                        "<p>Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: Approval for <strong>{{ "
                        "approval_title }}</strong> is still "
                        "pending.</p>"
                    ),
                    "text": (
                        "Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: Approval for {{ "
                        "approval_title }} is still pending."
                    ),
                },
                "ocr_review_pending": {
                    "name": "OCR Review Reminder",
                    "subject": (
                        "Reminder {{ reminder_number }}/{{ "
                        "total_reminders }}: OCR review needed for {{ "
                        "document_name }}"
                    ),
                    "html": (
                        "<p>Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: OCR extraction for "
                        "<strong>{{ document_name }}</strong> still "
                        "needs review.</p>"
                    ),
                    "text": (
                        "Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: OCR review needed for {{ "
                        "document_name }}."
                    ),
                },
                "discrepancy_unresolved": {
                    "name": "Discrepancy Unresolved Reminder",
                    "subject": (
                        "Reminder {{ reminder_number }}/{{ "
                        "total_reminders }}: Discrepancy unresolved - "
                        "{{ discrepancy_type }}"
                    ),
                    "html": (
                        "<p>Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: <strong>{{ "
                        "discrepancy_type }}</strong> discrepancy for "
                        "{{ supplier_name }} is still unresolved.</p>"
                    ),
                    "text": (
                        "Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: {{ discrepancy_type }} "
                        "discrepancy for {{ supplier_name }} is still "
                        "unresolved."
                    ),
                },
                "invitation_expiring": {
                    "name": "Invitation Expiring Reminder",
                    "subject": "Reminder: Invitation for {{ invited_email }} expires soon",
                    "html": (
                        "<p>Invitation sent by {{ inviter_name }} to "
                        "{{ invited_email }} expires soon.</p>"
                    ),
                    "text": "Invitation to {{ invited_email }} expires soon.",
                },
                "integration_disconnected": {
                    "name": "Integration Disconnected Reminder",
                    "subject": (
                        "Reminder {{ reminder_number }}/{{ "
                        "total_reminders }}: {{ integration_name }} "
                        "disconnected"
                    ),
                    "html": (
                        "<p>Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: Integration <strong>{{ "
                        "integration_name }}</strong> ({{ provider "
                        "}}) is still disconnected.</p>"
                    ),
                    "text": (
                        "Reminder {{ reminder_number }} of {{ "
                        "total_reminders }}: {{ integration_name }} "
                        "({{ provider }}) is still disconnected."
                    ),
                },
            }

            tmpl_data = templates.get(
                reminder_type,
                {
                    "name": "Generic Reminder",
                    "subject": "Reminder: {{ reminder_number }}/{{ total_reminders }}",
                    "html": "<p>Reminder {{ reminder_number }} of {{ total_reminders }}.</p>",
                    "text": "Reminder {{ reminder_number }} of {{ total_reminders }}.",
                },
            )

            template = NotificationTemplate(
                template_id=new_id(),
                key=key,
                name=tmpl_data["name"],
                channel="in_app",
                subject_template=tmpl_data["subject"],
                html_body_template=tmpl_data["html"],
                text_body_template=tmpl_data["text"],
                required_variables=["reminder_number", "total_reminders"],
                optional_variables=list((custom_data or {}).keys()),
                status="active",
                current_version=1,
                created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            )
            self._session.add(template)
            self._session.flush()

        return template


def get_reminder_service(session: Session) -> ReminderService:
    """Dependency injection for ReminderService."""
    return ReminderService(session)
