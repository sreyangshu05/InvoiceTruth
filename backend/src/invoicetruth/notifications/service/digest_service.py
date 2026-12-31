"""Notification Digest Service.

P18-032 — Notification Digest Engine.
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
    NotificationDigest,
    NotificationDigestItem,
    NotificationRecipient,
    NotificationTemplate,
)
from invoicetruth.notifications.service.email_delivery_service import EmailDeliveryService
from invoicetruth.notifications.service.template_service import TemplateService


class DigestService:
    """Generates and delivers notification digests."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._template_service = TemplateService(session)
        self._email_service = EmailDeliveryService(session)

    # =========================================================================
    # DIGEST GENERATION
    # =========================================================================

    def generate_digest(
        self,
        user_id: UUID,
        frequency: str = "daily",
    ) -> NotificationDigest | None:
        """Generate a digest for a user.

        Returns None if no notifications to include.
        """
        # Get user's digest config
        digest_config = self._session.scalar(
            select(NotificationDigest).where(
                NotificationDigest.user_id == user_id,
                NotificationDigest.frequency == frequency,
                NotificationDigest.is_active.is_(True),
            )
        )

        if not digest_config:
            return None

        # Get notifications to include
        since = digest_config.last_sent_at or (datetime.now(UTC) - timedelta(days=7))

        # Get recipients for this user with digest channel
        recipients = self._session.execute(
            select(NotificationRecipient, Notification)
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "digest",
                NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
                Notification.created_at >= since,
            )
            .order_by(Notification.category, Notification.created_at.desc())
        ).all()

        if not recipients:
            return None

        # Group by category
        grouped = {}
        for recipient, notification in recipients:
            cat = notification.category
            if cat not in grouped:
                grouped[cat] = []
            grouped[cat].append(
                {
                    "notification": notification,
                    "recipient": recipient,
                }
            )

        # Get digest template
        template = self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == f"digest.{frequency}",
                NotificationTemplate.channel == "digest",
                NotificationTemplate.status == "active",
            )
        )

        if not template:
            # Use default digest template
            template = self._get_default_digest_template()

        # Render digest
        digest_data = self._build_digest_data(grouped)
        variables = {
            "user_id": str(user_id),
            "frequency": frequency,
            "generated_at": datetime.now(UTC).isoformat(),
            "categories": digest_data,
            "total_count": sum(len(v) for v in grouped.values()),
        }

        subject = self._template_service._render_template(template.subject_template, variables)
        html_body = self._template_service._render_template(template.html_body_template, variables)
        text_body = self._template_service._render_template(template.text_body_template, variables)

        # Create digest record
        digest = NotificationDigest(
            digest_id=new_id(),
            user_id=user_id,
            frequency=frequency,
            last_sent_at=datetime.now(UTC),
            next_send_at=self._calculate_next_send(frequency),
            is_active=True,
            notification_count=sum(len(v) for v in grouped.values()),
        )
        self._session.add(digest)
        self._session.flush()

        # Create digest items and mark recipients as sent
        for cat_items in grouped.values():
            for item in cat_items:
                recipient = item["recipient"]
                notification = item["notification"]

                digest_item = NotificationDigestItem(
                    item_id=new_id(),
                    digest_id=digest.digest_id,
                    notification_id=notification.notification_id,
                    recipient_id=recipient.recipient_id,
                )
                self._session.add(digest_item)

                # Mark recipient as delivered (included in digest)
                recipient.status = "delivered"
                recipient.delivered_at = datetime.now(UTC)
                recipient.updated_at = datetime.now(UTC)

        # Update digest config
        digest_config.last_sent_at = datetime.now(UTC)
        digest_config.next_send_at = self._calculate_next_send(frequency)
        digest_config.notification_count = digest.notification_count

        self._session.flush()

        # Send digest via email if user has email preference for digests
        self._send_digest_email(user_id, digest, subject, html_body, text_body)

        return digest

    def generate_all_due_digests(self, frequency: str | None = None) -> int:
        """Generate all digests that are due.

        Called by scheduled job.
        """
        now = datetime.now(UTC)

        query = select(NotificationDigest).where(
            NotificationDigest.is_active.is_(True),
            NotificationDigest.next_send_at <= now,
        )

        if frequency:
            query = query.where(NotificationDigest.frequency == frequency)

        due_digests = list(self._session.scalars(query).all())

        count = 0
        for digest_config in due_digests:
            try:
                self.generate_digest(digest_config.user_id, digest_config.frequency)
                count += 1
            except Exception:
                # Log error but continue with other digests
                pass

        return count

    def get_user_digest_config(
        self,
        user_id: UUID,
        frequency: str,
    ) -> NotificationDigest | None:
        """Get user's digest configuration."""
        return self._session.scalar(
            select(NotificationDigest).where(
                NotificationDigest.user_id == user_id,
                NotificationDigest.frequency == frequency,
            )
        )

    def set_user_digest_config(
        self,
        user_id: UUID,
        frequency: str,
        is_active: bool = True,
        next_send_at: datetime | None = None,
    ) -> NotificationDigest:
        """Set or update user's digest configuration."""
        if frequency not in ["daily", "weekly"]:
            raise AppError(
                status=400,
                code="invalid_frequency",
                title="Invalid frequency",
                detail="Frequency must be daily or weekly",
            )

        digest = self.get_user_digest_config(user_id, frequency)

        if not digest:
            if next_send_at is None:
                next_send_at = self._calculate_next_send(frequency)

            digest = NotificationDigest(
                digest_id=new_id(),
                user_id=user_id,
                frequency=frequency,
                next_send_at=next_send_at,
                is_active=is_active,
            )
            self._session.add(digest)
        else:
            digest.is_active = is_active
            if next_send_at:
                digest.next_send_at = next_send_at

        self._session.flush()
        return digest

    def get_digest_history(
        self,
        user_id: UUID,
        frequency: str | None = None,
        limit: int = 20,
    ) -> list[NotificationDigest]:
        """Get user's digest history."""
        query = select(NotificationDigest).where(
            NotificationDigest.user_id == user_id,
        )

        if frequency:
            query = query.where(NotificationDigest.frequency == frequency)

        query = query.order_by(NotificationDigest.last_sent_at.desc()).limit(limit)
        return list(self._session.scalars(query).all())

    def get_digest_preview(
        self,
        user_id: UUID,
        frequency: str = "daily",
    ) -> dict[str, Any]:
        """Preview what would be in the next digest."""
        since = datetime.now(UTC) - timedelta(days=7)

        recipients = self._session.execute(
            select(NotificationRecipient, Notification)
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(
                NotificationRecipient.user_id == user_id,
                NotificationRecipient.channel == "digest",
                NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
                Notification.created_at >= since,
            )
            .order_by(Notification.category, Notification.created_at.desc())
        ).all()

        grouped = {}
        for _recipient, notification in recipients:
            cat = notification.category
            if cat not in grouped:
                grouped[cat] = []
            grouped[cat].append(
                {
                    "title": notification.title,
                    "body": notification.body,
                    "created_at": notification.created_at.isoformat(),
                    "deep_link": notification.deep_link,
                }
            )

        return {
            "frequency": frequency,
            "categories": grouped,
            "total_count": sum(len(v) for v in grouped.values()),
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _calculate_next_send(self, frequency: str) -> datetime:
        """Calculate next send time for a digest frequency."""
        now = datetime.now(UTC)

        if frequency == "daily":
            # Next day at 8 AM UTC (would be user's timezone in production)
            next_send = now.replace(hour=8, minute=0, second=0, microsecond=0)
            if next_send <= now:
                next_send += timedelta(days=1)
        else:  # weekly
            # Next Monday at 8 AM UTC
            days_until_monday = (7 - now.weekday()) % 7
            if days_until_monday == 0:
                days_until_monday = 7
            next_send = now.replace(hour=8, minute=0, second=0, microsecond=0)
            next_send += timedelta(days=days_until_monday)

        return next_send

    def _build_digest_data(self, grouped: dict[str, list]) -> list[dict[str, Any]]:
        """Build digest data structure for template."""
        categories = []

        for category, items in grouped.items():
            categories.append(
                {
                    "category": category,
                    "count": len(items),
                    "notifications": [
                        {
                            "title": item["notification"].title,
                            "body": item["notification"].body,
                            "created_at": item["notification"].created_at.isoformat(),
                            "deep_link": item["notification"].deep_link,
                        }
                        for item in items[:10]  # Limit per category
                    ],
                }
            )

        return categories

    def _get_default_digest_template(self) -> NotificationTemplate:
        """Get or create default digest template."""
        template = self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == "digest.daily",
                NotificationTemplate.channel == "digest",
            )
        )

        if not template:
            template = NotificationTemplate(
                template_id=new_id(),
                key="digest.daily",
                name="Daily Digest",
                channel="digest",
                subject_template=(
                    "Your daily InvoiceTruth summary ({{ total_count }} notifications)"
                ),
                html_body_template="""
                    <h2>Your Daily Summary</h2>
                    <p>You have {{ total_count }} new notifications.</p>
                    {% for cat in categories %}
                    <h3>{{ cat.category|title }} ({{ cat.count }})</h3>
                    <ul>
                    {% for notif in cat.notifications %}
                        <li><a href="{{ notif.deep_link }}">{{ notif.title }}</a> -
                            {{ notif.body }}</li>
                    {% endfor %}
                    </ul>
                    {% endfor %}
                """,
                text_body_template="""
Your Daily Summary
You have {{ total_count }} new notifications.

{% for cat in categories %}
{{ cat.category|title }} ({{ cat.count }})
{% for notif in cat.notifications %}
- {{ notif.title }}: {{ notif.body }} ({{ notif.deep_link }})
{% endfor %}
{% endfor %}
                """,
                required_variables=["total_count", "categories"],
                optional_variables=["user_id", "frequency", "generated_at"],
                status="active",
                current_version=1,
                created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            )
            self._session.add(template)
            self._session.flush()

        return template

    def _send_digest_email(
        self,
        user_id: UUID,
        digest: NotificationDigest,
        subject: str,
        html_body: str,
        text_body: str,
    ) -> None:
        """Send digest via email."""
        from invoicetruth.db.models import User

        user = self._session.get(User, user_id)
        if not user or not user.email:
            return

        # Check if user wants email digests
        from invoicetruth.notifications.service.preferences_service import PreferencesService

        prefs = PreferencesService(self._session)
        effective = prefs.get_effective_preference(
            user_id,
            UUID("00000000-0000-0000-0000-000000000000"),  # Would need org_id
            "digest",
            "email",
        )

        if not effective.get("enabled", False):
            return

        # Send via default provider
        provider = self._email_service.get_default_provider()
        if not provider:
            return

        provider_config = self._email_service._decrypt_provider_config(provider)
        from invoicetruth.notifications.service.email_delivery_service import get_provider_adapter

        adapter = get_provider_adapter(provider.provider_type, provider_config)

        adapter.send(
            to_email=user.email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
            from_email=provider.sender_identity,
        )


def get_digest_service(session: Session) -> DigestService:
    """Dependency injection for DigestService."""
    return DigestService(session)
