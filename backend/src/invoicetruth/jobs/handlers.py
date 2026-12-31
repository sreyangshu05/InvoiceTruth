from __future__ import annotations

import html
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import select

from invoicetruth.core.config import Settings
from invoicetruth.db.models import Job
from invoicetruth.identity.tenant_context import set_database_tenant_context
from invoicetruth.jobs.contracts import FoundationPingPayload
from invoicetruth.jobs.repository import enqueue_job
from invoicetruth.notifications.domain.models import (
    BusinessEvent,
    Notification,
    NotificationRecipient,
    NotificationTemplate,
)
from invoicetruth.notifications.service.email_delivery_service import EmailDeliveryService
from invoicetruth.notifications.service.event_client import NotificationEventClient
from invoicetruth.notifications.service.lifecycle_service import NotificationLifecycleService


class JobHandler(Protocol):
    def __call__(self, job: Job, session: Any = None) -> dict[str, Any]: ...


def handle_foundation_ping(job: Job, session: Any = None) -> dict[str, Any]:
    payload = FoundationPingPayload.model_validate(job.payload)
    return {"echo": payload.message}


def handle_notification_email(job: Job, session: Any = None) -> dict[str, Any]:
    if session is None:
        raise ValueError("Notification delivery needs a database session")
    organization_id = UUID(str(job.payload["organization_id"]))
    notification_id = UUID(str(job.payload["notification_id"]))
    recipient_id = UUID(str(job.payload["recipient_id"]))
    set_database_tenant_context(session, organization_id)
    notification = session.get(Notification, notification_id)
    recipient = session.get(NotificationRecipient, recipient_id)
    if (
        notification is None
        or recipient is None
        or notification.organization_id != organization_id
        or recipient.notification_id != notification_id
        or recipient.channel != "email"
    ):
        raise ValueError("Email notification job references are invalid")
    if recipient.status in {"sent", "delivered", "read"}:
        return {"notification_id": str(notification_id), "status": recipient.status}

    lifecycle = NotificationLifecycleService(session)
    if notification.status == "created":
        lifecycle.transition_notification(notification_id, "pending")
        notification = session.get(Notification, notification_id)
    if notification and notification.status == "pending":
        lifecycle.mark_notification_queued(notification_id)
        notification = session.get(Notification, notification_id)
    if notification and notification.status in {"queued", "retry"}:
        lifecycle.mark_notification_processing(notification_id)
        notification = session.get(Notification, notification_id)
    elif notification and notification.status == "failed":
        lifecycle.transition_notification(notification_id, "retry")
        lifecycle.mark_notification_processing(notification_id)
        notification = session.get(Notification, notification_id)
    if notification is None:
        raise ValueError("Notification is unavailable")

    event = session.get(BusinessEvent, notification.event_id)
    if event is None:
        raise ValueError("Notification event is unavailable")
    template_key = NotificationEventClient(session)._resolve_template_key(event.event_type)
    template = session.scalar(
        select(NotificationTemplate).where(
            NotificationTemplate.key == template_key,
            NotificationTemplate.channel == "email",
            NotificationTemplate.status == "active",
        )
    )
    if template is None:
        safe_html = html.escape(notification.body).replace("\n", "<br>")
        template = SimpleNamespace(
            subject_template=notification.title,
            html_body_template=f"<p>{safe_html}</p>",
            text_body_template=notification.body,
        )
    variables = {
        "title": notification.title,
        "body": notification.body,
        "event_type": event.event_type,
        "source_module": event.source_module,
        "organization_id": str(notification.organization_id),
        **event.payload,
    }
    settings = Settings()
    delivery_attempt = max(
        int(job.payload.get("delivery_attempt", job.attempt_count or 1)),
        1,
    )
    try:
        attempt = EmailDeliveryService(session).send_email(
            notification_id=notification_id,
            recipient_id=recipient_id,
            template=template,
            variables=variables,
        )
    except Exception as exc:
        latest_notification = session.get(Notification, notification_id)
        latest_recipient = session.get(NotificationRecipient, recipient_id)
        if latest_notification and latest_notification.status == "processing":
            lifecycle.mark_notification_failed(
                notification_id,
                f"Email delivery failed ({type(exc).__name__}).",
                recipient_id,
            )
        elif latest_recipient and latest_recipient.status == "pending":
            lifecycle.transition_recipient(
                recipient_id,
                "failed",
                f"Email delivery failed ({type(exc).__name__}).",
            )
        attempt_status = "failed"
    else:
        attempt_status = attempt.status

    if attempt_status != "accepted":
        if delivery_attempt < settings.job_max_attempts:
            next_attempt = delivery_attempt + 1
            next_job = enqueue_job(
                session,
                job_type="notification.email.deliver",
                payload={
                    "notification_id": str(notification_id),
                    "recipient_id": str(recipient_id),
                    "organization_id": str(organization_id),
                    "delivery_attempt": next_attempt,
                },
                correlation_id=job.correlation_id,
                idempotency_key=f"notification.email:{recipient_id}:retry:{next_attempt}",
            )
            next_job.available_at = datetime.now(UTC) + timedelta(seconds=2**delivery_attempt)
        return {
            "notification_id": str(notification_id),
            "recipient_id": str(recipient_id),
            "status": "retry_scheduled"
            if delivery_attempt < settings.job_max_attempts
            else "failed",
        }
    return {
        "notification_id": str(notification_id),
        "recipient_id": str(recipient_id),
        "status": attempt_status,
    }


HANDLERS: dict[str, JobHandler] = {
    "foundation.ping": handle_foundation_ping,
    "notification.email.deliver": handle_notification_email,
}


def register_truthocr_handlers() -> None:
    """Register session-aware document processing and downstream event handlers."""
    from invoicetruth.truthocr.integration.events import (
        DOWNSTREAM_EVENT_CONTRACTS,
        handle_downstream_event_job,
    )
    from invoicetruth.truthocr.pipeline.stages import handle_truthocr_job

    for job_type in (
        "truthocr.prepare",
        "truthocr.ocr",
        "truthocr.classify",
        "truthocr.extract",
        "truthocr.validate",
    ):
        HANDLERS[job_type] = handle_truthocr_job

    for event_type in DOWNSTREAM_EVENT_CONTRACTS:
        HANDLERS[event_type] = handle_downstream_event_job


def dispatch(job: Job, session: Any = None) -> dict[str, Any]:
    from invoicetruth.truthocr.integration.events import DOWNSTREAM_EVENT_CONTRACTS

    handler = HANDLERS.get(job.job_type)
    if handler is None:
        raise ValueError(f"Unsupported job type: {job.job_type}")
    if session is not None and job.job_type in DOWNSTREAM_EVENT_CONTRACTS:
        return handler(job, session)
    if session is not None and job.job_type.startswith("truthocr."):
        notification_client = NotificationEventClient(session)
        return handler(job, session, notification_client=notification_client)
    if session is not None and job.job_type == "notification.email.deliver":
        return handler(job, session)
    return handler(job)
