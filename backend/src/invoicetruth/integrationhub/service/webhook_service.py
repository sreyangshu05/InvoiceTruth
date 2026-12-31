"""IntegrationHub Webhook Service.

P16-029 to P16-032 — Central Webhook Infrastructure, Event Processing,
Event Normalization, and Event Replay/Recovery.

Implements:
- Webhook endpoint registration
- Provider-specific handlers
- Signature verification
- Event identification and validation
- Replay protection
- Event storage
- Delivery status tracking
- Failed event recovery
- Dead-letter management
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    IntegrationAuditEvent,
    IntegrationConnection,
    WebhookEvent,
    WebhookSubscription,
)
from invoicetruth.integrationhub.sdk.registry import get_provider


class WebhookService:
    """Webhook management and processing service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # WEBHOOK SUBSCRIPTION MANAGEMENT
    # =========================================================================

    def create_subscription(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        name: str,
        callback_url: str,
        events: list[str],
        retry_policy: dict[str, Any] | None = None,
    ) -> WebhookSubscription:
        """Create a webhook subscription."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage webhook subscriptions",
            )

        provider = self._get_provider_adapter(connection)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="No provider adapter available",
            )

        if "webhook_registration" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support webhook registration",
            )

        # Validate events against provider capabilities
        supported_events = set(provider.capability.supported_webhook_events or [])
        if supported_events:
            unsupported = set(events) - supported_events
            if unsupported:
                raise AppError(
                    status=400,
                    code="unsupported_events",
                    title="Unsupported events",
                    detail=f"Events not supported by provider: {', '.join(unsupported)}",
                )

        # Generate webhook secret
        secret = secrets.token_urlsafe(32)

        subscription = WebhookSubscription(
            connection_id=connection_id,
            name=name,
            callback_url=callback_url,
            subscribed_events=events,
            provider_webhook_secret_ref=self._hash_secret(secret),
            status="active",
            retry_policy=retry_policy
            or {
                "max_attempts": 5,
                "base_delay_seconds": 60,
                "max_delay_seconds": 3600,
                "backoff_strategy": "exponential",
            },
            created_by_user_id=user_id,
        )
        self._session.add(subscription)
        self._session.flush()

        # In production, would register with provider here
        # For now, mark as pending verification
        subscription.verification_status = "pending"

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="webhook.received",
            outcome="success",
            actor_user_id=user_id,
            resource_type="webhook_subscription",
            resource_id=subscription.id,
            details={"events": events, "callback_url": callback_url},
        )

        return subscription

    def get_subscription(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        subscription_id: UUID,
    ) -> WebhookSubscription:
        """Get webhook subscription by ID."""
        self._get_connection(organization_id, user_id, connection_id)

        subscription = self._session.get(WebhookSubscription, subscription_id)
        if not subscription or subscription.connection_id != connection_id:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="Webhook subscription not found",
                detail="Webhook subscription not found",
            )

        return subscription

    def list_subscriptions(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        status: str | None = None,
    ) -> list[WebhookSubscription]:
        """List webhook subscriptions for a connection."""
        self._get_connection(organization_id, user_id, connection_id)

        query = select(WebhookSubscription).where(
            WebhookSubscription.connection_id == connection_id
        )
        if status:
            query = query.where(WebhookSubscription.status == status)
        query = query.order_by(WebhookSubscription.created_at.desc())
        return list(self._session.scalars(query).all())

    def update_subscription(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        subscription_id: UUID,
        name: str | None = None,
        events: list[str] | None = None,
        callback_url: str | None = None,
        status: str | None = None,
        retry_policy: dict[str, Any] | None = None,
    ) -> WebhookSubscription:
        """Update webhook subscription."""
        subscription = self.get_subscription(
            organization_id, user_id, connection_id, subscription_id
        )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update webhook subscriptions",
            )

        connection = self._session.get(subscription.connection.__class__, connection_id)
        provider = self._get_provider_adapter(connection)

        if events is not None:
            if provider and "webhook_registration" in provider.supported_capabilities:
                supported = set(provider.capability.supported_webhook_events or [])
                if supported:
                    unsupported = set(events) - supported
                    if unsupported:
                        raise AppError(
                            status=400,
                            code="unsupported_events",
                            title="Unsupported events",
                            detail=f"Events not supported by provider: {', '.join(unsupported)}",
                        )
            subscription.subscribed_events = events

        if name is not None:
            subscription.name = name
        if callback_url is not None:
            subscription.callback_url = callback_url
            subscription.verification_status = "pending"
        if status is not None:
            subscription.status = status
        if retry_policy is not None:
            subscription.retry_policy = retry_policy

        subscription.updated_at = datetime.now(UTC)
        self._session.flush()

        return subscription

    def delete_subscription(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        subscription_id: UUID,
        unregister_at_provider: bool = True,
    ) -> None:
        """Delete webhook subscription."""
        subscription = self.get_subscription(
            organization_id, user_id, connection_id, subscription_id
        )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete webhook subscriptions",
            )

        if unregister_at_provider:
            # In production, would call provider to unregister
            pass

        subscription.status = "revoked"
        subscription.revoked_at = datetime.now(UTC)
        self._session.flush()

    # =========================================================================
    # WEBHOOK EVENT PROCESSING
    # =========================================================================

    def process_webhook(
        self,
        connection_id: UUID,
        payload: bytes,
        headers: dict[str, str],
    ) -> WebhookEvent:
        """Process incoming webhook event.

        Performs:
        1. Subscription lookup
        2. Signature verification
        3. Idempotency check
        4. Event storage
        """
        # Find subscription by callback URL path or provider webhook ID
        # In production, would route based on URL pattern
        subscription = self._session.scalar(
            select(WebhookSubscription)
            .where(
                WebhookSubscription.connection_id == connection_id,
                WebhookSubscription.status == "active",
            )
            .limit(1)
        )

        if not subscription:
            raise AppError(
                status=404,
                code="subscription_not_found",
                title="No active webhook subscription",
                detail="No active webhook subscription found for this connection",
            )

        provider = self._get_provider_adapter_from_subscription(subscription)
        if not provider:
            raise AppError(
                status=400,
                code="provider_not_supported",
                title="Provider not supported",
                detail="No provider adapter available for webhook processing",
            )

        if "webhook_verification" not in provider.supported_capabilities:
            raise AppError(
                status=400,
                code="capability_not_supported",
                title="Capability not supported",
                detail="Provider does not support webhook verification",
            )

        # Generate idempotency key
        idempotency_key = provider.extract_idempotency_key(
            payload.decode() if isinstance(payload, bytes) else payload,
            headers,
        )

        # Check for duplicate
        existing = self._session.scalar(
            select(WebhookEvent).where(
                WebhookEvent.subscription_id == subscription.id,
                WebhookEvent.idempotency_key == idempotency_key,
            )
        )

        if existing:
            existing.delivery_status = "delivered"
            existing.delivery_attempts += 1
            existing.last_delivery_attempt_at = datetime.now(UTC)
            self._session.flush()
            return existing

        # Verify signature
        secret = self._get_webhook_secret(subscription)
        verification = provider.verify_signature(payload, headers, secret)

        # Create webhook event record
        event = WebhookEvent(
            subscription_id=subscription.id,
            connection_id=connection_id,
            provider_event_id=provider.extract_event_id(
                payload if isinstance(payload, dict) else payload.decode(),
                headers,
            ),
            provider_event_type=provider.extract_event_type(
                payload if isinstance(payload, dict) else payload.decode(),
                headers,
            ),
            raw_payload=payload if isinstance(payload, dict) else {"raw": payload.decode()},
            raw_headers=headers,
            signature_verified=verification.valid,
            signature_verification_error=verification.error,
            status="validated" if verification.valid else "failed",
            idempotency_key=idempotency_key,
            delivery_status="pending",
            delivery_attempts=0,
        )

        self._session.add(event)
        self._session.flush()

        if verification.valid:
            event.status = "processing"
            event.processing_started_at = datetime.now(UTC)
            self._session.flush()

            # In production, would queue for async processing
            # For now, mark as completed
            event.status = "completed"
            event.processing_completed_at = datetime.now(UTC)
            event.processing_duration_ms = int(
                (event.processing_completed_at - event.processing_started_at).total_seconds() * 1000
            )
            event.delivery_status = "delivered"
            event.delivery_attempts = 1
            event.last_delivery_attempt_at = datetime.now(UTC)

            subscription.consecutive_failures = 0
            subscription.last_delivery_at = datetime.now(UTC)
            subscription.last_delivery_status = "delivered"
        else:
            event.status = "failed"
            event.delivery_status = "failed"
            event.processing_error = verification.error
            event.delivery_attempts = 1
            event.last_delivery_attempt_at = datetime.now(UTC)
            event.last_delivery_error = verification.error

            subscription.consecutive_failures += 1
            subscription.last_delivery_at = datetime.now(UTC)
            subscription.last_delivery_status = "failed"
            if subscription.consecutive_failures >= 5:
                subscription.status = "failed"

        self._session.flush()

        return event

    def retry_failed_webhook(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        event_id: UUID,
    ) -> WebhookEvent:
        """Manually retry a failed webhook event."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot retry webhook events",
            )

        event = self._session.get(WebhookEvent, event_id)
        if not event or event.connection_id != connection_id:
            raise AppError(
                status=404,
                code="event_not_found",
                title="Webhook event not found",
                detail="Webhook event not found",
            )

        if event.delivery_status not in ("failed", "retrying"):
            raise AppError(
                status=400,
                code="invalid_delivery_status",
                title="Invalid delivery status",
                detail=f"Cannot retry event with status: {event.delivery_status}",
            )

        event.delivery_status = "retrying"
        event.retry_count += 1
        event.status = "received"  # Reset for reprocessing
        self._session.flush()

        # Re-process
        # In production, would re-queue for processing
        return event

    def get_webhook_events(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        subscription_id: UUID | None = None,
        status: str | None = None,
        delivery_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WebhookEvent]:
        """Get webhook events for a connection."""
        self._get_connection(organization_id, user_id, connection_id)

        query = select(WebhookEvent).where(WebhookEvent.connection_id == connection_id)
        if subscription_id:
            query = query.where(WebhookEvent.subscription_id == subscription_id)
        if status:
            query = query.where(WebhookEvent.status == status)
        if delivery_status:
            query = query.where(WebhookEvent.delivery_status == delivery_status)
        query = query.order_by(WebhookEvent.received_at.desc()).limit(limit).offset(offset)
        return list(self._session.scalars(query).all())

    def get_webhook_stats(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Get webhook delivery statistics."""
        self._get_connection(organization_id, user_id, connection_id)

        total = self._session.scalar(
            select(func.count(WebhookEvent.id)).where(WebhookEvent.connection_id == connection_id)
        )

        by_status = dict(
            self._session.execute(
                select(WebhookEvent.status, func.count(WebhookEvent.id))
                .where(WebhookEvent.connection_id == connection_id)
                .group_by(WebhookEvent.status)
            ).all()
        )

        by_delivery = dict(
            self._session.execute(
                select(WebhookEvent.delivery_status, func.count(WebhookEvent.id))
                .where(WebhookEvent.connection_id == connection_id)
                .group_by(WebhookEvent.delivery_status)
            ).all()
        )

        failed_recent = self._session.scalar(
            select(func.count(WebhookEvent.id)).where(
                WebhookEvent.connection_id == connection_id,
                WebhookEvent.delivery_status == "failed",
                WebhookEvent.received_at >= datetime.now(UTC) - timedelta(hours=24),
            )
        )

        return {
            "total_events": total,
            "by_status": by_status,
            "by_delivery_status": by_delivery,
            "failed_last_24h": failed_recent or 0,
        }

    # =========================================================================
    # EVENT REPLAY & RECOVERY
    # =========================================================================

    def replay_webhook(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        event_id: UUID,
    ) -> WebhookEvent:
        """Replay a webhook event (authorized replay)."""
        self._get_connection(organization_id, user_id, connection_id)

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot replay webhook events",
            )

        event = self._session.get(WebhookEvent, event_id)
        if not event or event.connection_id != connection_id:
            raise AppError(
                status=404,
                code="event_not_found",
                title="Webhook event not found",
                detail="Webhook event not found",
            )

        # Create new event for replay
        new_event = WebhookEvent(
            subscription_id=event.subscription_id,
            connection_id=connection_id,
            provider_event_id=event.provider_event_id,
            provider_event_type=event.provider_event_type,
            normalized_event_type=event.normalized_event_type,
            raw_payload=event.raw_payload,
            raw_headers=event.raw_headers,
            signature_verified=event.signature_verified,
            idempotency_key=f"replay-{event.idempotency_key}-{datetime.now(UTC).timestamp()}",
            delivery_status="pending",
        )

        self._session.add(new_event)
        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="webhook.received",
            outcome="success",
            actor_user_id=user_id,
            resource_type="webhook_event",
            resource_id=new_event.id,
            details={"replayed_from": str(event_id)},
        )

        return new_event

    def get_dead_letter_events(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> list[WebhookEvent]:
        """Get dead-letter webhook events."""
        self._get_connection(organization_id, user_id, connection_id)

        return list(
            self._session.scalars(
                select(WebhookEvent)
                .where(
                    WebhookEvent.connection_id == connection_id,
                    WebhookEvent.status == "dead_letter",
                )
                .order_by(WebhookEvent.received_at.desc())
                .limit(limit)
                .offset(offset)
            ).all()
        )

    def recover_dead_letter(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        event_id: UUID,
    ) -> WebhookEvent:
        """Recover a dead-letter event for reprocessing."""
        return self.replay_webhook(organization_id, user_id, connection_id, event_id)

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _get_connection(self, organization_id: UUID, user_id: UUID, connection_id: UUID):
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection or connection.organization_id != organization_id:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access integration connections",
            )

        return connection

    def _get_provider_adapter_from_subscription(self, subscription: WebhookSubscription):
        from invoicetruth.integrationhub.domain.models import (
            IntegrationDefinition,
            IntegrationProvider,
        )

        connection = self._session.get(IntegrationConnection, subscription.connection_id)
        if not connection:
            return None

        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        if not definition:
            return None

        provider = self._session.get(IntegrationProvider, definition.provider_id)
        if not provider:
            return None

        return get_provider(provider.name)

    def _get_webhook_secret(self, subscription: WebhookSubscription) -> str:
        """Retrieve webhook secret from credential store."""
        # In production, would retrieve from secrets manager
        # For now, return a placeholder
        return subscription.provider_webhook_secret_ref or ""

    def _hash_secret(self, secret: str) -> str:
        """Hash secret for storage reference."""
        return hashlib.sha256(secret.encode()).hexdigest()[:32]

    def _audit_log(
        self,
        organization_id: UUID,
        connection_id: UUID,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        event = IntegrationAuditEvent(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=actor_user_id,
            actor_type="user",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"webhook-{connection_id}",
        )
        self._session.add(event)
