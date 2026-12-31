"""Push Notification API Routes.

P18-034 — Push Notification Architecture & Implementation.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.notifications.service.push_service import WebPushService

router = APIRouter(prefix="/api/v1/notifications/push", tags=["push-notifications"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PushSubscriptionRequest(BaseModel):
    endpoint: str = Field(..., min_length=1)
    keys: dict[str, str] = Field(..., min_length=2)
    # keys should contain: p256dh, auth


class PushSubscriptionResponse(BaseModel):
    subscription_id: str
    endpoint: str
    keys: dict[str, str]
    created_at: str


class VAPIDPublicKeyResponse(BaseModel):
    public_key: str


class PushTestRequest(BaseModel):
    title: str = "Test Notification"
    body: str = "This is a test push notification from InvoiceTruth"
    tag: str = "test"
    require_interaction: bool = False


class PushSendRequest(BaseModel):
    notification_id: UUID
    recipient_id: UUID


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_push_service(
    db: Session = Depends(get_session),
) -> WebPushService:
    return WebPushService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# VAPID PUBLIC KEY
# =============================================================================


@router.get("/vapid-key", response_model=VAPIDPublicKeyResponse)
def get_vapid_public_key(
    request: Request,
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> VAPIDPublicKeyResponse:
    """Get VAPID public key for client subscription."""
    _tenant_context(request)

    return VAPIDPublicKeyResponse(
        public_key=push_service.get_vapid_public_key(),
    )


# =============================================================================
# PUSH SUBSCRIPTIONS
# =============================================================================


@router.post("/subscribe", response_model=PushSubscriptionResponse, status_code=201)
def subscribe_push(
    request: Request,
    subscription_data: PushSubscriptionRequest,
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> PushSubscriptionResponse:
    """Register a push subscription for the current user."""
    tenant = _tenant_context(request)

    # Validate keys
    if "p256dh" not in subscription_data.keys or "auth" not in subscription_data.keys:
        raise AppError(
            status=400,
            code="invalid_keys",
            title="Invalid subscription keys",
            detail="Keys must contain p256dh and auth",
        )

    result = push_service.create_push_subscription(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        endpoint=subscription_data.endpoint,
        p256dh=subscription_data.keys["p256dh"],
        auth=subscription_data.keys["auth"],
        user_agent=request.headers.get("user-agent"),
    )

    return PushSubscriptionResponse(**result)


@router.delete("/unsubscribe", response_model=dict[str, bool])
def unsubscribe_push(
    request: Request,
    endpoint: str = Query(...),
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> dict[str, bool]:
    """Unregister a push subscription."""
    _tenant_context(request)

    # In production, delete from database
    # For now, return success
    return {"unsubscribed": True}


@router.get("/subscriptions", response_model=list[PushSubscriptionResponse])
def list_push_subscriptions(
    request: Request,
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> list[PushSubscriptionResponse]:
    """List user's push subscriptions."""
    _tenant_context(request)

    # In production, query database
    return []


# =============================================================================
# SEND TEST PUSH
# =============================================================================


@router.post("/test", response_model=dict[str, Any])
def send_test_push(
    request: Request,
    test_data: PushTestRequest,
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> dict[str, Any]:
    """Send a test push notification to the current user."""
    tenant = _tenant_context(request)

    result = push_service.send_push_notification(
        user_id=tenant.user_id,
        notification_data={
            "title": test_data.title,
            "body": test_data.body,
            "tag": test_data.tag,
            "requireInteraction": test_data.require_interaction,
        },
    )

    return result


@router.post("/send", response_model=dict[str, Any])
def send_push_for_notification(
    request: Request,
    send_data: PushSendRequest,
    db: Session = Depends(get_session),
    push_service: WebPushService = Depends(get_push_service),
) -> dict[str, Any]:
    """Send a push notification for a specific notification (internal use)."""
    tenant = _tenant_context(request)

    # Check admin permission
    auth = AuthorizationService(db)
    if not auth.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.push.send",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot send push notifications",
        )

    success = push_service.send_notification_via_push(
        notification_id=send_data.notification_id,
        recipient_id=send_data.recipient_id,
    )

    return {"success": success}


def get_push_service(
    db: Session = Depends(get_session),
) -> WebPushService:
    return WebPushService(db)
