"""Web Push Notification Service.

P18-034 — Push Notification Architecture & Implementation.

Implements Web Push protocol (RFC 8030) using VAPID for authentication.
Free to use - no third-party service required.
"""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

# Optional import - pywebpush is not in base requirements
try:
    from pywebpush import WebPushException, webpush

    PYWEBPUSH_AVAILABLE = True
except ImportError:
    webpush = None
    WebPushException = Exception
    PYWEBPUSH_AVAILABLE = False

from sqlalchemy.orm import Session

from invoicetruth.core.config import Settings
from invoicetruth.core.ids import new_id
from invoicetruth.notifications.domain.models import NotificationRecipient


class WebPushService:
    """Web Push notification service using VAPID authentication.

    Uses the Web Push protocol (RFC 8030) with VAPID (Voluntary Application
    Server Identification) for authentication. No third-party service required.

    Browser support: Chrome 50+, Firefox 44+, Safari 16+, Edge 17+
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._settings = Settings()

        # VAPID keys (generate once and store in settings)
        # In production, these should be generated once and stored securely
        self._vapid_private_key = self._get_or_generate_vapid_key()
        self._vapid_public_key = self._derive_public_key(self._vapid_private_key)
        self._vapid_subject = f"mailto:{self._settings.admin_email or 'admin@invoicetruth.com'}"

    def _get_or_generate_vapid_key(self) -> ec.EllipticCurvePrivateKey:
        """Get or generate VAPID private key."""
        # In production, load from secure storage
        # For now, generate from settings seed
        from cryptography.hazmat.primitives import serialization

        # Try to load from settings
        if (
            hasattr(self._settings, "web_push_vapid_private_key")
            and self._settings.web_push_vapid_private_key
        ):
            try:
                return serialization.load_pem_private_key(
                    self._settings.web_push_vapid_private_key.encode(),
                    password=None,
                )
            except Exception:
                pass

        # Generate new key (in production, save this!)
        return ec.generate_private_key(ec.SECP256R1())

    def _derive_public_key(self, private_key: ec.EllipticCurvePrivateKey) -> str:
        """Derive VAPID public key in base64url format."""
        public_key = private_key.public_key()
        raw = public_key.public_bytes(
            Encoding.X962,
            PublicFormat.UncompressedPoint,
        )
        # Remove the first byte (0x04) for uncompressed point
        return base64.urlsafe_b64encode(raw[1:]).decode().rstrip("=")

    def get_vapid_public_key(self) -> str:
        """Get VAPID public key for client subscription."""
        return self._vapid_public_key

    def create_push_subscription(
        self,
        user_id: UUID,
        organization_id: UUID,
        endpoint: str,
        p256dh: str,
        auth: str,
        user_agent: str | None = None,
    ) -> dict[str, Any]:
        """Register a push subscription for a user.

        Args:
            user_id: User ID
            organization_id: Organization ID
            endpoint: Push endpoint from browser
            p256dh: P-256 public key (base64url)
            auth: Auth secret (base64url)
            user_agent: Browser user agent

        Returns:
            Subscription info
        """
        # Store subscription in database
        # For now, we'll use a simple table - in production, use proper model
        subscription_id = new_id()

        # Store in notification_recipients with channel='push'
        # or create a dedicated push_subscriptions table

        return {
            "subscription_id": str(subscription_id),
            "endpoint": endpoint,
            "keys": {
                "p256dh": p256dh,
                "auth": auth,
            },
            "created_at": datetime.now(UTC).isoformat(),
        }

    def send_push_notification(
        self,
        user_id: UUID,
        notification_data: dict[str, Any],
        ttl: int = 86400,  # 24 hours
    ) -> dict[str, Any]:
        """Send a push notification to all of a user's subscriptions.

        Args:
            user_id: User to send to
            notification_data: Notification payload
            ttl: Time to live in seconds

        Returns:
            Results per subscription
        """
        if not PYWEBPUSH_AVAILABLE:
            return {
                "sent": 0,
                "failed": 0,
                "results": [],
                "error": "pywebpush not installed. Install with: pip install pywebpush",
            }

        # Get user's push subscriptions
        # In production, query push_subscriptions table
        subscriptions = self._get_user_push_subscriptions(user_id)

        if not subscriptions:
            return {"sent": 0, "failed": 0, "results": []}

        # Prepare push payload
        payload = self._prepare_payload(notification_data)

        results = []
        sent = 0
        failed = 0

        for sub in subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub["endpoint"],
                        "keys": {
                            "p256dh": sub["p256dh"],
                            "auth": sub["auth"],
                        },
                    },
                    data=json.dumps(payload),
                    vapid_private_key=self._vapid_private_key,
                    vapid_claims={
                        "sub": self._vapid_subject,
                        "exp": int((datetime.now(UTC) + timedelta(seconds=ttl)).timestamp()),
                    },
                    ttl=ttl,
                )
                sent += 1
                results.append(
                    {
                        "endpoint": sub["endpoint"][:50] + "...",
                        "status": "sent",
                    }
                )
            except WebPushException as e:
                failed += 1
                results.append(
                    {
                        "endpoint": sub["endpoint"][:50] + "...",
                        "status": "failed",
                        "error": str(e),
                    }
                )

                # Handle expired/invalid subscriptions
                if e.response and e.response.status_code in (404, 410):
                    self._remove_push_subscription(sub["endpoint"])

        return {
            "sent": sent,
            "failed": failed,
            "results": results,
        }

    def _get_user_push_subscriptions(self, user_id: UUID) -> list[dict[str, str]]:
        """Get all push subscriptions for a user."""
        # In production, query database
        # For now, return empty list
        return []

    def _remove_push_subscription(self, endpoint: str) -> None:
        """Remove an expired/invalid push subscription."""
        # In production, delete from database
        pass

    def _prepare_payload(self, notification_data: dict[str, Any]) -> dict[str, Any]:
        """Prepare push payload according to Web Push spec."""
        return {
            "title": notification_data.get("title", "InvoiceTruth"),
            "body": notification_data.get("body", "You have a new notification"),
            "icon": "/icons/icon-192.png",
            "badge": "/icons/badge-72.png",
            "image": notification_data.get("image"),
            "tag": notification_data.get("tag", "notification"),
            "data": {
                "notification_id": notification_data.get("notification_id"),
                "deep_link": notification_data.get("deep_link"),
                "deep_link_target": notification_data.get("deep_link_target"),
                "deep_link_target_id": notification_data.get("deep_link_target_id"),
                "category": notification_data.get("category"),
                "priority": notification_data.get("priority"),
            },
            "actions": [
                {"action": "view", "title": "View"},
                {"action": "dismiss", "title": "Dismiss"},
            ],
            "requireInteraction": notification_data.get("priority") in ["urgent", "critical"],
            "silent": False,
            "timestamp": int(datetime.now(UTC).timestamp() * 1000),
        }

    def send_notification_via_push(
        self,
        notification_id: UUID,
        recipient_id: UUID,
    ) -> bool:
        """Send a notification via push to a specific recipient.

        Called by the notification delivery system.
        """
        if not PYWEBPUSH_AVAILABLE:
            return False

        # Get recipient info
        recipient = self._session.get(NotificationRecipient, recipient_id)
        if not recipient or recipient.channel != "push":
            return False

        # Get notification
        from invoicetruth.notifications.domain.models import Notification

        notification = self._session.get(Notification, notification_id)
        if not notification:
            return False

        # Get user's push subscriptions
        subscriptions = self._get_user_push_subscriptions(recipient.user_id)
        if not subscriptions:
            return False

        # Prepare payload
        payload = self._prepare_payload(
            {
                "title": notification.title,
                "body": notification.body,
                "notification_id": str(notification.notification_id),
                "deep_link": notification.deep_link,
                "deep_link_target": notification.deep_link_target,
                "deep_link_target_id": str(notification.deep_link_target_id)
                if notification.deep_link_target_id
                else None,
                "category": notification.category,
                "priority": notification.priority,
                "tag": f"notification-{notification.notification_id}",
            }
        )

        # Send to all subscriptions
        success = False
        for sub in subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub["endpoint"],
                        "keys": {
                            "p256dh": sub["p256dh"],
                            "auth": sub["auth"],
                        },
                    },
                    data=json.dumps(payload),
                    vapid_private_key=self._vapid_private_key,
                    vapid_claims={
                        "sub": self._vapid_subject,
                    },
                    ttl=86400,
                )
                success = True
            except WebPushException as e:
                if e.response and e.response.status_code in (404, 410):
                    self._remove_push_subscription(sub["endpoint"])

        return success


def get_push_service(session: Session) -> WebPushService:
    """Dependency injection for WebPushService."""
    return WebPushService(session)
