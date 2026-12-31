"""Notification Administration API Routes.

P18-036 — Notification Administration Dashboard.
P18-038 — Notification Delivery Logs & Failure Investigation.
P18-039 — Notification Analytics & Operational Metrics.
P18-040 — Notification Security, Privacy & Abuse Prevention.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.domain.models import (
    Notification,
    NotificationDeliveryAttempt,
    NotificationRecipient,
)
from invoicetruth.notifications.service.suppression_service import SuppressionService

router = APIRouter(prefix="/api/v1/admin/notifications", tags=["admin-notifications"])


# =============================================================================
# SCHEMAS
# =============================================================================


class AdminDashboardResponse(BaseModel):
    total_notifications: int
    pending_notifications: int
    successful_submissions: int
    confirmed_deliveries: int
    failed_deliveries: int
    suppressed_notifications: int
    queue_backlog: int
    avg_processing_time_ms: float
    provider_health: dict[str, str]
    bounce_rate: float
    complaint_rate: float


class DeliveryLogResponse(BaseModel):
    notification_id: UUID
    event_id: UUID | None
    event_type: str
    recipient_id: UUID
    recipient_email: str | None
    channel: str
    provider: str | None
    attempt_count: int
    latest_status: str
    latest_error_class: str | None
    latest_error_message: str | None
    created_at: str
    last_attempt_at: str | None
    correlation_id: str


class AnalyticsResponse(BaseModel):
    period_start: str
    period_end: str
    total_notifications: int
    by_channel: dict[str, int]
    by_category: dict[str, int]
    by_priority: dict[str, int]
    by_status: dict[str, int]
    delivery_latency: dict[str, float]
    provider_acceptance_rates: dict[str, float]
    confirmed_delivery_rates: dict[str, float]
    failure_rates: dict[str, float]
    retry_rates: dict[str, float]
    suppression_rates: dict[str, float]
    bounce_rates: dict[str, float]
    complaint_rates: dict[str, float]
    unread_trends: list[dict[str, Any]]


class SuppressionAdminResponse(BaseModel):
    suppression_id: UUID
    email: str
    reason: str
    source: str
    provider: str | None
    provider_event_id: str | None
    suppressed_at: str
    expires_at: str | None
    created_by_user_id: UUID | None
    notes: str | None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


def get_suppression_service(
    db: Session = Depends(get_session),
) -> SuppressionService:
    return SuppressionService(db)


# =============================================================================
# ADMIN DASHBOARD
# =============================================================================


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> AdminDashboardResponse:
    """Get notification administration dashboard."""
    tenant = _tenant_context(request)

    # Platform admin check
    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.dashboard",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access notification admin dashboard",
        )

    since = datetime.now(UTC) - timedelta(hours=hours)

    # Total notifications
    total_notifications = (
        db.scalar(
            select(func.count(Notification.notification_id)).where(
                Notification.created_at >= since,
            )
        )
        or 0
    )

    # Pending notifications
    pending_notifications = (
        db.scalar(
            select(func.count(Notification.notification_id)).where(
                Notification.status.in_(["created", "pending", "queued", "processing"]),
                Notification.created_at >= since,
            )
        )
        or 0
    )

    # Successful provider submissions
    successful_submissions = (
        db.scalar(
            select(func.count(NotificationDeliveryAttempt.attempt_id)).where(
                NotificationDeliveryAttempt.status == "accepted",
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0
    )

    # Confirmed deliveries
    confirmed_deliveries = (
        db.scalar(
            select(func.count(NotificationDeliveryAttempt.attempt_id)).where(
                NotificationDeliveryAttempt.status == "delivered",
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0
    )

    # Failed deliveries
    failed_deliveries = (
        db.scalar(
            select(func.count(NotificationDeliveryAttempt.attempt_id)).where(
                NotificationDeliveryAttempt.status.in_(["failed", "rejected"]),
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0
    )

    # Suppressed notifications
    suppressed_notifications = (
        db.scalar(
            select(func.count(Notification.notification_id)).where(
                Notification.status == "suppressed",
                Notification.created_at >= since,
            )
        )
        or 0
    )

    # Queue backlog
    queue_backlog = (
        db.scalar(
            select(func.count(Notification.notification_id)).where(
                Notification.status.in_(["created", "pending", "queued"]),
            )
        )
        or 0
    )

    # Average processing time
    avg_processing = (
        db.scalar(
            select(
                func.avg(
                    func.extract(
                        "epoch",
                        NotificationDeliveryAttempt.delivered_at
                        - NotificationDeliveryAttempt.sent_at,
                    )
                    * 1000
                )
            ).where(
                NotificationDeliveryAttempt.status == "delivered",
                NotificationDeliveryAttempt.sent_at.isnot(None),
                NotificationDeliveryAttempt.delivered_at.isnot(None),
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0.0
    )

    # Provider health
    from invoicetruth.notifications.domain.models import DeliveryProviderConfig

    provider_health = {}
    providers = db.scalars(
        select(DeliveryProviderConfig).where(DeliveryProviderConfig.is_active.is_(True))
    ).all()
    for p in providers:
        provider_health[p.name] = p.health_status

    # Bounce rate
    total_sent = successful_submissions or 1
    bounced = (
        db.scalar(
            select(func.count(NotificationDeliveryAttempt.attempt_id)).where(
                NotificationDeliveryAttempt.status == "bounced",
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0
    )
    bounce_rate = bounced / total_sent * 100

    # Complaint rate
    complained = (
        db.scalar(
            select(func.count(NotificationDeliveryAttempt.attempt_id)).where(
                NotificationDeliveryAttempt.status == "complained",
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        or 0
    )
    complaint_rate = complained / total_sent * 100

    return AdminDashboardResponse(
        total_notifications=total_notifications,
        pending_notifications=pending_notifications,
        successful_submissions=successful_submissions,
        confirmed_deliveries=confirmed_deliveries,
        failed_deliveries=failed_deliveries,
        suppressed_notifications=suppressed_notifications,
        queue_backlog=queue_backlog,
        avg_processing_time_ms=avg_processing,
        provider_health=provider_health,
        bounce_rate=bounce_rate,
        complaint_rate=complaint_rate,
    )


# =============================================================================
# DELIVERY LOGS & FAILURE INVESTIGATION
# =============================================================================


@router.get("/delivery-logs", response_model=list[DeliveryLogResponse])
def list_delivery_logs(
    request: Request,
    organization_id: UUID | None = Query(None),
    channel: str | None = Query(None),
    status: str | None = Query(None),
    provider: str | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[DeliveryLogResponse]:
    """List notification delivery logs for investigation."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.delivery_logs",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access notification delivery logs",
        )

    # Build query joining attempts, recipients, notifications
    query = (
        select(
            NotificationDeliveryAttempt,
            NotificationRecipient,
            Notification,
        )
        .join(
            NotificationRecipient,
            NotificationDeliveryAttempt.recipient_id == NotificationRecipient.recipient_id,
        )
        .join(Notification, NotificationRecipient.notification_id == Notification.notification_id)
    )

    if organization_id:
        query = query.where(Notification.organization_id == organization_id)
    elif tenant.organization_id:
        query = query.where(Notification.organization_id == tenant.organization_id)

    if channel:
        query = query.where(NotificationDeliveryAttempt.channel == channel)

    if status:
        query = query.where(NotificationDeliveryAttempt.status == status)

    if provider:
        query = query.where(NotificationDeliveryAttempt.provider_name == provider)

    if start_date:
        query = query.where(NotificationDeliveryAttempt.created_at >= start_date)

    if end_date:
        query = query.where(NotificationDeliveryAttempt.created_at <= end_date)

    query = query.order_by(desc(NotificationDeliveryAttempt.created_at)).limit(limit).offset(offset)

    results = []
    for attempt, recipient, notification in db.execute(query).all():
        # Get recipient email
        from invoicetruth.db.models import User

        user = db.get(User, recipient.user_id)

        results.append(
            DeliveryLogResponse(
                notification_id=notification.notification_id,
                event_id=notification.event_id,
                event_type=notification.event_type,
                recipient_id=recipient.recipient_id,
                recipient_email=user.email if user else None,
                channel=attempt.channel,
                provider=attempt.provider_name,
                attempt_count=attempt.attempt_number,
                latest_status=attempt.status,
                latest_error_class=attempt.error_class,
                latest_error_message=attempt.error_message,
                created_at=notification.created_at.isoformat(),
                last_attempt_at=attempt.sent_at.isoformat() if attempt.sent_at else None,
                correlation_id=notification.correlation_id,
            )
        )

    return results


@router.get("/delivery-logs/{notification_id}", response_model=dict[str, Any])
def get_notification_delivery_detail(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, Any]:
    """Get detailed delivery information for a notification."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.delivery_logs",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access notification delivery logs",
        )

    notification = db.get(Notification, notification_id)
    if not notification:
        raise AppError(
            status=404,
            code="notification_not_found",
            title="Notification not found",
            detail="Notification not found",
        )

    # Get all recipients and their attempts
    recipients = db.scalars(
        select(NotificationRecipient).where(
            NotificationRecipient.notification_id == notification_id,
        )
    ).all()

    recipient_details = []
    for recipient in recipients:
        attempts = db.scalars(
            select(NotificationDeliveryAttempt)
            .where(
                NotificationDeliveryAttempt.recipient_id == recipient.recipient_id,
            )
            .order_by(NotificationDeliveryAttempt.attempt_number)
        ).all()

        from invoicetruth.db.models import User

        user = db.get(User, recipient.user_id)

        recipient_details.append(
            {
                "recipient_id": str(recipient.recipient_id),
                "user_id": str(recipient.user_id),
                "user_email": user.email if user else None,
                "channel": recipient.channel,
                "status": recipient.status,
                "read_at": recipient.read_at.isoformat() if recipient.read_at else None,
                "delivered_at": recipient.delivered_at.isoformat()
                if recipient.delivered_at
                else None,
                "attempts": [
                    {
                        "attempt_id": str(a.attempt_id),
                        "attempt_number": a.attempt_number,
                        "provider": a.provider_name,
                        "status": a.status,
                        "error_class": a.error_class,
                        "error_message": a.error_message,
                        "sent_at": a.sent_at.isoformat() if a.sent_at else None,
                        "delivered_at": a.delivered_at.isoformat() if a.delivered_at else None,
                        "provider_response": a.provider_response,
                    }
                    for a in attempts
                ],
            }
        )

    return {
        "notification_id": str(notification.notification_id),
        "event_id": str(notification.event_id) if notification.event_id else None,
        "event_type": notification.event_type,
        "organization_id": str(notification.organization_id),
        "priority": notification.priority,
        "category": notification.category,
        "title": notification.title,
        "status": notification.status,
        "created_at": notification.created_at.isoformat(),
        "correlation_id": notification.correlation_id,
        "recipients": recipient_details,
    }


# =============================================================================
# ANALYTICS
# =============================================================================


@router.get("/analytics", response_model=AnalyticsResponse)
def get_notification_analytics(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> AnalyticsResponse:
    """Get notification analytics and operational metrics."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.analytics",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access notification analytics",
        )

    since = datetime.now(UTC) - timedelta(days=days)
    period_end = datetime.now(UTC)

    # Base filter
    org_filter = []
    if organization_id:
        org_filter.append(Notification.organization_id == organization_id)
    elif tenant.organization_id:
        org_filter.append(Notification.organization_id == tenant.organization_id)

    # Total notifications
    total_query = select(func.count(Notification.notification_id)).where(
        Notification.created_at >= since,
        *org_filter,
    )
    total_notifications = db.scalar(total_query) or 0

    # By channel
    by_channel = dict(
        db.execute(
            select(NotificationRecipient.channel, func.count(NotificationRecipient.recipient_id))
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(Notification.created_at >= since, *org_filter)
            .group_by(NotificationRecipient.channel)
        ).all()
    )

    # By category
    by_category = dict(
        db.execute(
            select(Notification.category, func.count(Notification.notification_id))
            .where(Notification.created_at >= since, *org_filter)
            .group_by(Notification.category)
        ).all()
    )

    # By priority
    by_priority = dict(
        db.execute(
            select(Notification.priority, func.count(Notification.notification_id))
            .where(Notification.created_at >= since, *org_filter)
            .group_by(Notification.priority)
        ).all()
    )

    # By status
    by_status = dict(
        db.execute(
            select(Notification.status, func.count(Notification.notification_id))
            .where(Notification.created_at >= since, *org_filter)
            .group_by(Notification.status)
        ).all()
    )

    # Delivery latency (average ms)
    delivery_latency = {}
    for channel in ["email", "in_app", "digest"]:
        avg_ms = db.scalar(
            select(
                func.avg(
                    func.extract(
                        "epoch",
                        NotificationDeliveryAttempt.delivered_at
                        - NotificationDeliveryAttempt.sent_at,
                    )
                    * 1000
                )
            ).where(
                NotificationDeliveryAttempt.channel == channel,
                NotificationDeliveryAttempt.status == "delivered",
                NotificationDeliveryAttempt.sent_at.isnot(None),
                NotificationDeliveryAttempt.delivered_at.isnot(None),
                NotificationDeliveryAttempt.created_at >= since,
            )
        )
        delivery_latency[channel] = avg_ms or 0.0

    # Provider acceptance rates
    provider_acceptance = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.provider_name,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "accepted")
                .label("accepted"),
                func.count(NotificationDeliveryAttempt.attempt_id).label("total"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.provider_name)
        ).all()
    )

    provider_acceptance_rates = {
        p: (a / t * 100) if t > 0 else 0
        for p, a, t in [(k, v[0], v[1]) for k, v in provider_acceptance.items()]
    }

    # Confirmed delivery rates
    confirmed_delivery = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.channel,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "delivered")
                .label("delivered"),
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "accepted")
                .label("accepted"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.channel)
        ).all()
    )

    confirmed_delivery_rates = {
        c: (d / a * 100) if a > 0 else 0
        for c, d, a in [(k, v[0], v[1]) for k, v in confirmed_delivery.items()]
    }

    # Failure rates
    failure_rates = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.channel,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(
                    NotificationDeliveryAttempt.status.in_(
                        ["failed", "rejected", "bounced", "complained"]
                    )
                )
                .label("failed"),
                func.count(NotificationDeliveryAttempt.attempt_id).label("total"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.channel)
        ).all()
    )

    failure_rates_pct = {
        c: (f / t * 100) if t > 0 else 0
        for c, f, t in [(k, v[0], v[1]) for k, v in failure_rates.items()]
    }

    # Retry rates
    retry_rates = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.channel,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.attempt_number > 1)
                .label("retries"),
                func.count(NotificationDeliveryAttempt.attempt_id).label("total"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.channel)
        ).all()
    )

    retry_rates_pct = {
        c: (r / t * 100) if t > 0 else 0
        for c, r, t in [(k, v[0], v[1]) for k, v in retry_rates.items()]
    }

    # Suppression rates
    total_recipients = (
        db.scalar(
            select(func.count(NotificationRecipient.recipient_id))
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(Notification.created_at >= since, *org_filter)
        )
        or 1
    )

    suppressed = (
        db.scalar(
            select(func.count(NotificationRecipient.recipient_id))
            .join(
                Notification, NotificationRecipient.notification_id == Notification.notification_id
            )
            .where(
                NotificationRecipient.status == "suppressed",
                Notification.created_at >= since,
                *org_filter,
            )
        )
        or 0
    )

    suppression_rates = {"overall": suppressed / total_recipients * 100}

    # Bounce rates
    bounce_rates = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.channel,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "bounced")
                .label("bounced"),
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "accepted")
                .label("accepted"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.channel)
        ).all()
    )

    bounce_rates_pct = {
        c: (b / a * 100) if a > 0 else 0
        for c, b, a in [(k, v[0], v[1]) for k, v in bounce_rates.items()]
    }

    # Complaint rates
    complaint_rates = dict(
        db.execute(
            select(
                NotificationDeliveryAttempt.channel,
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "complained")
                .label("complained"),
                func.count(NotificationDeliveryAttempt.attempt_id)
                .filter(NotificationDeliveryAttempt.status == "accepted")
                .label("accepted"),
            )
            .where(NotificationDeliveryAttempt.created_at >= since)
            .group_by(NotificationDeliveryAttempt.channel)
        ).all()
    )

    complaint_rates_pct = {
        c: (c_ / a * 100) if a > 0 else 0
        for c, c_, a in [(k, v[0], v[1]) for k, v in complaint_rates.items()]
    }

    # Unread trends (daily for period)
    unread_trends = []
    for i in range(days):
        day_start = (datetime.now(UTC) - timedelta(days=days - i)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        day_end = day_start + timedelta(days=1)

        unread_count = (
            db.scalar(
                select(func.count(NotificationRecipient.recipient_id))
                .join(
                    Notification,
                    NotificationRecipient.notification_id == Notification.notification_id,
                )
                .where(
                    NotificationRecipient.status.in_(["pending", "sent", "delivered"]),
                    NotificationRecipient.created_at >= day_start,
                    NotificationRecipient.created_at < day_end,
                    *org_filter,
                )
            )
            or 0
        )

        unread_trends.append(
            {
                "date": day_start.date().isoformat(),
                "unread_count": unread_count,
            }
        )

    return AnalyticsResponse(
        period_start=since.isoformat(),
        period_end=period_end.isoformat(),
        total_notifications=total_notifications,
        by_channel=by_channel,
        by_category=by_category,
        by_priority=by_priority,
        by_status=by_status,
        delivery_latency=delivery_latency,
        provider_acceptance_rates=provider_acceptance_rates,
        confirmed_delivery_rates=confirmed_delivery_rates,
        failure_rates=failure_rates_pct,
        retry_rates=retry_rates_pct,
        suppression_rates=suppression_rates,
        bounce_rates=bounce_rates_pct,
        complaint_rates=complaint_rates_pct,
        unread_trends=unread_trends,
    )


# =============================================================================
# SUPPRESSION MANAGEMENT
# =============================================================================


@router.get("/suppressions", response_model=list[SuppressionAdminResponse])
def list_suppressions_admin(
    request: Request,
    reason: str | None = Query(None),
    provider: str | None = Query(None),
    active_only: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    suppression_service: SuppressionService = Depends(get_suppression_service),
) -> list[SuppressionAdminResponse]:
    """List email suppressions (admin view)."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.suppressions",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access email suppressions",
        )

    suppressions = suppression_service.list_suppressions(
        reason=reason,
        provider=provider,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )

    return [
        SuppressionAdminResponse(
            suppression_id=s.suppression_id,
            email=s.email_lower,
            reason=s.reason,
            source=s.source,
            provider=s.provider,
            provider_event_id=s.provider_event_id,
            suppressed_at=s.suppressed_at.isoformat(),
            expires_at=s.expires_at.isoformat() if s.expires_at else None,
            created_by_user_id=s.created_by_user_id,
            notes=s.notes,
        )
        for s in suppressions
    ]


@router.get("/suppressions/stats", response_model=dict[str, Any])
def get_suppression_stats(
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    suppression_service: SuppressionService = Depends(get_suppression_service),
) -> dict[str, Any]:
    """Get suppression statistics."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.suppressions",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access email suppressions",
        )

    return suppression_service.get_suppression_stats()


@router.post("/suppressions/cleanup", response_model=dict[str, int])
def cleanup_expired_suppressions(
    request: Request,
    db: Session = Depends(get_session),
    auth_service: AuthorizationService = Depends(get_auth_service),
    suppression_service: SuppressionService = Depends(get_suppression_service),
) -> dict[str, int]:
    """Clean up expired suppressions."""
    tenant = _tenant_context(request)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.suppressions",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot manage email suppressions",
        )

    count = suppression_service.cleanup_expired_suppressions()
    return {"removed": count}


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)
