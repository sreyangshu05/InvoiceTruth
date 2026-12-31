"""Real-Time Notification API Routes.

P18-024 — Real-Time Notification Delivery.
Server-Sent Events (SSE) endpoint for live notification updates.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session
from invoicetruth.notifications.service.realtime_service import (
    RealTimeNotificationService,
    get_realtime_service,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications-realtime"])


# =============================================================================
# SSE ENDPOINT
# =============================================================================


@router.get("/stream")
async def notification_stream(
    request: Request,
    db: Session = Depends(get_session),
    realtime: RealTimeNotificationService = Depends(get_realtime_service),
) -> StreamingResponse:
    """Server-Sent Events endpoint for real-time notifications.

    The client connects to this endpoint and receives real-time events:
    - notification: New notification arrived
    - unread_count: Unread count updated
    - ping: Keepalive heartbeat
    - close: Connection closed by server

    Event format (SSE):
    ```
    event: notification
    data: {"type": "notification", "data": {...}, "timestamp": "..."}

    event: unread_count
    data: {"type": "unread_count", "count": 5, "timestamp": "..."}
    ```
    """
    tenant = _tenant_context(request)

    # Register connection
    queue = realtime.add_connection(tenant.user_id, tenant.organization_id)

    async def event_generator():
        """Generate SSE events from the user's queue."""
        try:
            # Send initial connection event
            yield "event: connected\n"
            yield (
                f'data: {{"user_id": "{tenant.user_id}", '
                f'"timestamp": "'
                f"{__import__('datetime').datetime.now(__import__('datetime').UTC).isoformat()}"
                f'"}}\n\n'
            )

            # Send current unread count
            from invoicetruth.notifications.service.in_app_service import InAppNotificationService

            in_app_service = InAppNotificationService(db)
            unread = in_app_service.get_unread_count(tenant.user_id, tenant.organization_id)
            yield "event: unread_count\n"
            yield (
                f'data: {{"type": "unread_count", "count": '
                f'{unread}, "timestamp": "'
                f"{__import__('datetime').datetime.now(__import__('datetime').UTC).isoformat()}"
                f'"}}\n\n'
            )

            # Heartbeat interval
            import asyncio

            __import__("time").time()

            while True:
                # Check if client disconnected
                if await request.is_disconnected():
                    break

                try:
                    # Wait for events with timeout for heartbeat
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)

                    # Format as SSE
                    event_type = event.get("type", "message")
                    event_data = __import__("json").dumps(event)
                    yield f"event: {event_type}\n"
                    yield f"data: {event_data}\n\n"

                except TimeoutError:
                    # Send heartbeat
                    now = (
                        __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat()
                    )
                    yield "event: ping\n"
                    yield f'data: {{"timestamp": "{now}"}}\n\n'

        except asyncio.CancelledError:
            pass
        finally:
            # Clean up connection
            realtime.remove_connection(tenant.user_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


# =============================================================================
# CONNECTION STATS (Admin)
# =============================================================================


@router.get("/stream/stats")
def get_stream_stats(
    request: Request,
    db: Session = Depends(get_session),
    realtime: RealTimeNotificationService = Depends(get_realtime_service),
) -> dict[str, Any]:
    """Get real-time connection statistics (admin only)."""
    tenant = _tenant_context(request)

    # Check admin permission
    from invoicetruth.auth.authorization import AuthorizationService

    auth = AuthorizationService(db)
    if not auth.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="notification.admin.realtime",
    ):
        from invoicetruth.core.errors import AppError

        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access real-time connection stats",
        )

    return realtime.get_connection_stats()


def get_realtime_service() -> RealTimeNotificationService:
    """Dependency injection for RealTimeNotificationService."""
    return get_realtime_service()
