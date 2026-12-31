"""Notification Creation Service.

P18-007 — Notification Creation Service.

Centralized service for creating notification records from routed events.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import (
    BusinessEvent,
    Notification,
    NotificationRecipient,
    NotificationTemplate,
)
from invoicetruth.notifications.service.preferences_service import PreferencesService
from invoicetruth.notifications.service.routing_engine import NotificationRoutingEngine


class NotificationCreationService:
    """Centralized notification creation service.

    Creates notification records, associates recipients, applies templates,
    and enqueues delivery jobs.
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._routing = NotificationRoutingEngine(session)
        self._preferences = PreferencesService(session)

    def create_from_event(
        self,
        event: BusinessEvent,
        template_key: str | None = None,
        priority: str | None = None,
        category: str | None = None,
        custom_title: str | None = None,
        custom_body: str | None = None,
        deep_link_target: str | None = None,
        deep_link_target_id: UUID | None = None,
        expires_in_hours: int | None = 72,
    ) -> Notification:
        """Create a notification from a processed business event.

        Args:
            event: The business event that triggered this notification
            template_key: Template key to use (auto-resolved from event_type if not provided)
            priority: Override priority (info/normal/important/urgent/critical)
            category: Override category
            custom_title: Custom title (overrides template)
            custom_body: Custom body (overrides template)
            deep_link_target: Target type for deep link
            deep_link_target_id: Target resource ID
            expires_in_hours: Hours until notification expires

        Returns:
            Created Notification
        """
        # Resolve template
        if template_key is None:
            template_key = self._resolve_template_key(event.event_type)

        template = self._get_template(template_key, "in_app")
        if not template:
            # Fallback to default template
            template = self._get_default_template()

        # Determine priority
        if priority is None:
            priority = self._resolve_priority(event.event_type, event.source_module)

        # Determine category
        if category is None:
            category = self._resolve_category(event.event_type, event.source_module)

        # Render title and body
        variables = self._build_template_variables(event)
        title = custom_title or self._render_template(
            template.subject_template or template.name, variables
        )
        body = custom_body or self._render_template(template.text_body_template, variables)

        # Build deep link
        deep_link = None
        if deep_link_target and deep_link_target_id:
            deep_link = self._build_deep_link(
                event.organization_id, deep_link_target, deep_link_target_id
            )

        # Calculate expiry
        expires_at = None
        if expires_in_hours:
            expires_at = datetime.now(UTC) + timedelta(hours=expires_in_hours)

        # Create notification
        idempotency_key = f"notif:{event.event_id}:{template_key}"

        notification = Notification(
            notification_id=new_id(),
            event_id=event.event_id,
            event_type=event.event_type,
            organization_id=event.organization_id,
            priority=priority,
            category=category,
            title=title,
            body=body,
            deep_link=deep_link,
            deep_link_target=deep_link_target,
            deep_link_target_id=deep_link_target_id,
            idempotency_key=idempotency_key,
            status="created",
            expires_at=expires_at,
        )

        self._session.add(notification)
        self._session.flush()

        # Route to recipients
        recipients = self._routing.resolve_recipients(
            event=event,
            notification=notification,
            template=template,
        )

        for recipient_data in recipients:
            recipient = NotificationRecipient(
                recipient_id=new_id(),
                notification_id=notification.notification_id,
                user_id=recipient_data["user_id"],
                channel=recipient_data["channel"],
                status="pending",
            )
            self._session.add(recipient)

        return notification

    def create_direct(
        self,
        organization_id: UUID,
        event_type: str,
        title: str,
        body: str,
        recipients: list[dict[str, Any]],  # [{"user_id": UUID, "channel": "email|in_app|digest"}]
        priority: str = "normal",
        category: str = "custom",
        deep_link: str | None = None,
        deep_link_target: str | None = None,
        deep_link_target_id: UUID | None = None,
        correlation_id: str | None = None,
        expires_in_hours: int | None = 72,
    ) -> Notification:
        """Create a notification directly (for admin/system use).

        Args:
            organization_id: Target organization
            event_type: Event type identifier
            title: Notification title
            body: Notification body
            recipients: List of recipient dicts with user_id and channel
            priority: Priority level
            category: Notification category
            deep_link: Optional deep link URL
            deep_link_target: Target resource type
            deep_link_target_id: Target resource ID
            correlation_id: Optional correlation ID
            expires_in_hours: Hours until expiry

        Returns:
            Created Notification
        """
        # Create a synthetic business event for tracking
        event = BusinessEvent(
            event_id=new_id(),
            event_type=event_type,
            event_version="1",
            source_module="admin",
            organization_id=organization_id,
            correlation_id=correlation_id or f"direct-{new_id()}",
            payload={"direct": True, "title": title, "body": body},
            idempotency_key=f"direct:{event_type}:{correlation_id or new_id()}",
            timestamp=datetime.now(UTC),
            processed=True,
        )
        self._session.add(event)
        self._session.flush()

        expires_at = None
        if expires_in_hours:
            expires_at = datetime.now(UTC) + timedelta(hours=expires_in_hours)

        idempotency_key = f"notif:{event.event_id}:direct"

        notification = Notification(
            notification_id=new_id(),
            event_id=event.event_id,
            event_type=event_type,
            organization_id=organization_id,
            priority=priority,
            category=category,
            title=title,
            body=body,
            deep_link=deep_link,
            deep_link_target=deep_link_target,
            deep_link_target_id=deep_link_target_id,
            idempotency_key=idempotency_key,
            status="created",
            expires_at=expires_at,
        )

        self._session.add(notification)
        self._session.flush()

        # Add recipients directly
        for recipient_data in recipients:
            recipient = NotificationRecipient(
                recipient_id=new_id(),
                notification_id=notification.notification_id,
                user_id=recipient_data["user_id"],
                channel=recipient_data["channel"],
                status="pending",
            )
            self._session.add(recipient)

        return notification

    def _resolve_template_key(self, event_type: str) -> str:
        """Resolve template key from event type."""
        # Map event types to template keys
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

    def _resolve_priority(self, event_type: str, source_module: str) -> str:
        """Resolve priority from event type."""
        # Critical priority events
        critical_events = [
            "security.incident.created",
            "security.breach.detected",
            "account.compromised",
        ]

        # Urgent priority events
        urgent_events = [
            "payment.mismatch",
            "payment.chargeback",
            "delivery.exception",
            "integration.disconnected",
            "approval.overdue",
            "investigation.escalated",
        ]

        # Important priority events
        important_events = [
            "discrepancy.detected",
            "ocr.job.review_required",
            "supplier.unresolved",
            "approval.requested",
            "investigation.assigned",
            "evidence.access_requested",
        ]

        if event_type in critical_events:
            return "critical"
        if event_type in urgent_events:
            return "urgent"
        if event_type in important_events:
            return "important"

        return "normal"

    def _resolve_category(self, event_type: str, source_module: str) -> str:
        """Resolve category from event type."""
        module_categories = {
            "documenthub": "document",
            "truthocr": "document",
            "entitylink": "discrepancy",
            "purchaseverify": "approval",
            "deliveryproof": "delivery",
            "paymatch": "payment",
            "discrepancyiq": "discrepancy",
            "workflowflow": "approval",
            "evidencevault": "security",
            "businesspulse": "analytics",
            "integrationhub": "integration",
            "admincontrol": "security",
        }
        return module_categories.get(source_module, "general")

    def _get_template(self, key: str, channel: str) -> NotificationTemplate | None:
        """Get active template by key and channel."""
        return self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == key,
                NotificationTemplate.channel == channel,
                NotificationTemplate.status == "active",
            )
        )

    def _get_default_template(self) -> NotificationTemplate:
        """Get or create default template."""
        template = self._session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == "generic.notification",
                NotificationTemplate.channel == "in_app",
                NotificationTemplate.status == "active",
            )
        )
        if not template:
            # Create minimal default
            template = NotificationTemplate(
                template_id=new_id(),
                key="generic.notification",
                name="Generic Notification",
                channel="in_app",
                subject_template="New notification",
                html_body_template="{{ body }}",
                text_body_template="{{ body }}",
                required_variables=[],
                optional_variables=["body"],
                status="active",
                created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            )
            self._session.add(template)
            self._session.flush()
        return template

    def _build_template_variables(self, event: BusinessEvent) -> dict[str, Any]:
        """Build template variables from event payload."""
        base_vars = {
            "event_type": event.event_type,
            "source_module": event.source_module,
            "organization_id": str(event.organization_id),
            "correlation_id": event.correlation_id,
            "timestamp": event.timestamp.isoformat(),
        }
        base_vars.update(event.payload)
        return base_vars

    def _render_template(self, template: str | None, variables: dict[str, Any]) -> str:
        """Safely render a Jinja2 template."""
        if not template:
            return ""

        try:
            from jinja2 import SandboxedEnvironment, StrictUndefined, select_autoescape

            env = SandboxedEnvironment(
                autoescape=select_autoescape(["html", "xml"]),
                undefined=StrictUndefined,
            )

            # Limit template complexity
            template_obj = env.from_string(template)
            return template_obj.render(**variables)
        except Exception:
            # Fallback: simple string replacement
            result = template
            for key, value in variables.items():
                result = result.replace(f"{{{{ {key} }}}}", str(value))
            return result

    def _build_deep_link(
        self,
        organization_id: UUID,
        target_type: str,
        target_id: UUID,
    ) -> str:
        """Build a deep link URL for a notification."""

        # This would be configured via settings
        base_url = "https://app.invoicetruth.com"

        target_paths = {
            "document": f"/documents/{target_id}",
            "investigation": f"/investigations/{target_id}",
            "approval": f"/approvals/{target_id}",
            "discrepancy": f"/discrepancies/{target_id}",
            "delivery": f"/deliveries/{target_id}",
            "payment": f"/payments/{target_id}",
            "evidence": f"/evidence/{target_id}",
            "integration": f"/integrations/{target_id}",
            "workflow_task": f"/workflows?tab=tasks&task={target_id}",
        }

        path = target_paths.get(target_type, f"/{target_type}/{target_id}")
        return f"{base_url}{path}?org={organization_id}"


def get_creation_service(session: Session) -> NotificationCreationService:
    """Dependency injection for NotificationCreationService."""
    return NotificationCreationService(session)
