"""Notification API Routes.

P18-021 — In-App Notification API & Service Layer.
P18-022 — Global Notification Centre Interface.
P18-023 — Notification List, Filtering & Search.
P18-025 — Notification Read State & Synchronization.
P18-026 — Contextual Notification Deep Links & Action Handling.
P18-027 — Notification Grouping & Intelligent Aggregation.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.api.tenant_context import (
    notification_mutation_context,
    notification_tenant_context,
)
from invoicetruth.notifications.domain.models import Notification, NotificationRecipient
from invoicetruth.notifications.service.in_app_service import InAppNotificationService
from invoicetruth.notifications.service.lifecycle_service import NotificationLifecycleService

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


# =============================================================================
# SCHEMAS
# =============================================================================


class NotificationResponse(BaseModel):
    notification_id: UUID
    recipient_id: UUID
    event_type: str
    category: str
    priority: str
    title: str
    body: str
    deep_link: str | None
    deep_link_target: str | None
    deep_link_target_id: UUID | None
    status: str
    channel: str
    read_at: str | None
    delivered_at: str | None
    created_at: str
    expires_at: str | None


class UnreadCountResponse(BaseModel):
    unread_count: int


class MarkReadRequest(BaseModel):
    notification_ids: list[UUID] = Field(min_length=1, max_length=100)


class GroupedNotificationResponse(BaseModel):
    group_key: str
    category: str
    window_start: str
    window_end: str
    notifications: list[NotificationResponse]
    count: int
    highest_priority: str


class DeepLinkRequest(BaseModel):
    token: str


class DeepLinkResponse(BaseModel):
    target_type: str | None
    target_id: UUID | None
    url: str | None


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_in_app_service(
    db: Session = Depends(get_session),
) -> InAppNotificationService:
    return InAppNotificationService(db)


def get_lifecycle_service(
    db: Session = Depends(get_session),
) -> NotificationLifecycleService:
    return NotificationLifecycleService(db)


def _require_notification_in_tenant(
    db: Session,
    *,
    user_id: UUID,
    organization_id: UUID,
    notification_id: UUID,
) -> None:
    exists = db.scalar(
        select(Notification.notification_id)
        .join(
            NotificationRecipient,
            NotificationRecipient.notification_id == Notification.notification_id,
        )
        .where(
            Notification.notification_id == notification_id,
            Notification.organization_id == organization_id,
            NotificationRecipient.user_id == user_id,
        )
    )
    if exists is None:
        raise AppError(
            status=404,
            code="notification_not_found",
            title="Notification not found",
            detail="Notification not found for this user and organization.",
        )


# =============================================================================
# NOTIFICATION ENDPOINTS
# =============================================================================


@router.get("", response_model=list[NotificationResponse])
def list_notifications(
    request: Request,
    organization_id: UUID | None = Query(None),
    status: str | None = Query(
        None,
        pattern="^(unread|read|all|pending|sent|delivered|failed|suppressed)$",
    ),
    category: str | None = Query(None),
    priority: str | None = Query(None, pattern="^(info|normal|important|urgent|critical)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> list[NotificationResponse]:
    """List notifications for the current user."""
    tenant = notification_tenant_context(request, db, organization_id)
    org_id = tenant.organization_id

    notifications = in_app_service.list_notifications(
        user_id=tenant.user_id,
        organization_id=org_id,
        status=status,
        category=category,
        priority=priority,
        limit=limit,
        offset=offset,
    )

    return [NotificationResponse(**n) for n in notifications]


@router.get("/unread-count", response_model=UnreadCountResponse)
def get_unread_count(
    request: Request,
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> UnreadCountResponse:
    """Get unread notification count for the current user."""
    tenant = notification_tenant_context(request, db, organization_id)
    org_id = tenant.organization_id

    count = in_app_service.get_unread_count(
        user_id=tenant.user_id,
        organization_id=org_id,
    )

    return UnreadCountResponse(unread_count=count)


@router.get("/grouped", response_model=list[GroupedNotificationResponse])
def get_grouped_notifications(
    request: Request,
    organization_id: UUID | None = Query(None),
    group_window_minutes: int = Query(5, ge=1, le=60),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> list[GroupedNotificationResponse]:
    """Get notifications grouped by category and time window."""
    tenant = notification_tenant_context(request, db, organization_id)
    org_id = tenant.organization_id

    grouped = in_app_service.get_grouped_notifications(
        user_id=tenant.user_id,
        organization_id=org_id,
        group_window_minutes=group_window_minutes,
        limit=limit,
        offset=offset,
    )

    return [GroupedNotificationResponse(**g) for g in grouped]


@router.get("/{notification_id:uuid}", response_model=NotificationResponse)
def get_notification(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> NotificationResponse:
    """Get a single notification by ID."""
    tenant = notification_tenant_context(request, db)
    _require_notification_in_tenant(
        db,
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        notification_id=notification_id,
    )

    notification = in_app_service.get_notification(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )

    if not notification:
        raise AppError(
            status=404,
            code="notification_not_found",
            title="Notification not found",
            detail="Notification not found for this user",
        )

    return NotificationResponse(**notification)


@router.post("/{notification_id:uuid}/read", response_model=NotificationResponse)
def mark_as_read(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> NotificationResponse:
    """Mark a notification as read."""
    tenant = notification_mutation_context(request, db)
    _require_notification_in_tenant(
        db,
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        notification_id=notification_id,
    )

    in_app_service.mark_as_read(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )
    db.commit()

    # Return updated notification
    notification = in_app_service.get_notification(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )

    return NotificationResponse(**notification)


@router.post("/{notification_id:uuid}/unread", response_model=NotificationResponse)
def mark_as_unread(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> NotificationResponse:
    """Mark a notification as unread."""
    tenant = notification_mutation_context(request, db)
    _require_notification_in_tenant(
        db,
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        notification_id=notification_id,
    )

    in_app_service.mark_as_unread(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )
    db.commit()

    # Return updated notification
    notification = in_app_service.get_notification(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )

    return NotificationResponse(**notification)


@router.post("/read-all", response_model=dict[str, int])
def mark_all_as_read(
    request: Request,
    organization_id: UUID | None = None,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> dict[str, int]:
    """Mark all notifications as read for the current user."""
    tenant = notification_mutation_context(request, db)
    if organization_id is not None and organization_id != tenant.organization_id:
        tenant = notification_tenant_context(request, db, organization_id, mutation=True)
    org_id = tenant.organization_id

    count = in_app_service.mark_all_as_read(
        user_id=tenant.user_id,
        organization_id=org_id,
    )
    db.commit()

    return {"marked_count": count}


@router.post("/{notification_id:uuid}/dismiss", response_model=NotificationResponse)
def dismiss_notification(
    notification_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> NotificationResponse:
    """Dismiss (suppress) a notification."""
    tenant = notification_mutation_context(request, db)
    _require_notification_in_tenant(
        db,
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        notification_id=notification_id,
    )

    in_app_service.dismiss_notification(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )
    db.commit()

    # Return updated notification
    notification = in_app_service.get_notification(
        user_id=tenant.user_id,
        notification_id=notification_id,
    )

    return NotificationResponse(**notification)


@router.post("/deep-link", response_model=DeepLinkResponse)
def handle_deep_link(
    request: Request,
    deep_link_data: DeepLinkRequest,
    db: Session = Depends(get_session),
    in_app_service: InAppNotificationService = Depends(get_in_app_service),
) -> DeepLinkResponse:
    """Handle a deep link click from a notification."""
    # In production, would extract notification_id from token
    # For now, require notification_id in request body
    raise AppError(
        status=501,
        code="not_implemented",
        title="Not implemented",
        detail="Deep link handling requires token parsing implementation",
    )


def get_in_app_service(
    db: Session = Depends(get_session),
) -> InAppNotificationService:
    return InAppNotificationService(db)
