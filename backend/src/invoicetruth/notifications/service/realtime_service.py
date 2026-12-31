"""Real-Time Notification Delivery Service.

P18-024 — Real-Time Notification Delivery.

Implements Server-Sent Events (SSE) for real-time in-app notification updates.
SSE is simpler than WebSockets, works over HTTP/2, and handles reconnection automatically.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID


class SSEConnection:
    """Represents a single SSE connection."""

    def __init__(self, user_id: UUID, organization_id: UUID, queue: asyncio.Queue):
        self.user_id = user_id
        self.organization_id = organization_id
        self.queue = queue
        self.connected_at = datetime.now(UTC)
        self.last_ping = datetime.now(UTC)


class RealTimeNotificationService:
    """Manages real-time notification delivery via SSE.

    Uses Server-Sent Events for simplicity and reliability:
    - Works over standard HTTP/HTTPS
    - Automatic reconnection in browsers
    - Works through proxies/firewalls
    - No WebSocket upgrade needed
    """

    def __init__(self) -> None:
        # user_id -> list of SSEConnection
        self._connections: dict[UUID, list[SSEConnection]] = defaultdict(list)
        # Connection cleanup task
        self._cleanup_task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start background cleanup task."""
        self._cleanup_task = asyncio.create_task(self._cleanup_stale_connections())

    async def stop(self) -> None:
        """Stop background tasks and close all connections."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        # Close all connections
        for connections in self._connections.values():
            for conn in connections:
                await conn.queue.put({"type": "close", "reason": "server_shutdown"})
        self._connections.clear()

    def add_connection(self, user_id: UUID, organization_id: UUID) -> asyncio.Queue:
        """Register a new SSE connection for a user.

        Returns:
            Queue that the SSE endpoint will read from to send events.
        """
        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        conn = SSEConnection(user_id, organization_id, queue)
        self._connections[user_id].append(conn)
        return queue

    def remove_connection(self, user_id: UUID, queue: asyncio.Queue) -> None:
        """Remove an SSE connection."""
        if user_id in self._connections:
            self._connections[user_id] = [
                c for c in self._connections[user_id] if c.queue is not queue
            ]
            if not self._connections[user_id]:
                del self._connections[user_id]

    async def send_notification(
        self,
        user_id: UUID,
        notification_data: dict[str, Any],
    ) -> int:
        """Send a real-time notification to all of a user's connections.

        Returns:
            Number of connections the notification was sent to.
        """
        if user_id not in self._connections:
            return 0

        event = {
            "type": "notification",
            "data": notification_data,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        sent = 0
        stale_queues = []

        for conn in self._connections[user_id]:
            try:
                # Non-blocking put with timeout
                await asyncio.wait_for(conn.queue.put(event), timeout=1.0)
                sent += 1
            except TimeoutError:
                stale_queues.append(conn.queue)
            except Exception:
                stale_queues.append(conn.queue)

        # Clean up stale connections
        for queue in stale_queues:
            self.remove_connection(user_id, queue)

        return sent

    async def send_unread_count(self, user_id: UUID, count: int) -> int:
        """Send updated unread count to user's connections."""
        if user_id not in self._connections:
            return 0

        event = {
            "type": "unread_count",
            "count": count,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        sent = 0
        for conn in self._connections[user_id]:
            try:
                await asyncio.wait_for(conn.queue.put(event), timeout=1.0)
                sent += 1
            except Exception:
                pass

        return sent

    async def broadcast(
        self,
        organization_id: UUID,
        event: dict[str, Any],
    ) -> int:
        """Broadcast event to all users in an organization (admin use)."""
        sent = 0
        for _user_id, connections in self._connections.items():
            for conn in connections:
                if conn.organization_id == organization_id:
                    try:
                        await asyncio.wait_for(conn.queue.put(event), timeout=1.0)
                        sent += 1
                    except Exception:
                        pass
        return sent

    def get_connection_stats(self) -> dict[str, Any]:
        """Get connection statistics for monitoring."""
        total_connections = sum(len(conns) for conns in self._connections.values())
        users_connected = len(self._connections)

        org_counts: dict[str, int] = {}
        for conns in self._connections.values():
            for conn in conns:
                org_counts[str(conn.organization_id)] = (
                    org_counts.get(str(conn.organization_id), 0) + 1
                )

        return {
            "total_connections": total_connections,
            "users_connected": users_connected,
            "organizations": org_counts,
        }

    async def _cleanup_stale_connections(self) -> None:
        """Periodically remove connections that haven't received pings."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                now = datetime.now(UTC)

                for user_id, connections in list(self._connections.items()):
                    alive_connections = []
                    for conn in connections:
                        # Consider stale if no activity for 5 minutes
                        if (now - conn.last_ping).total_seconds() < 300:
                            alive_connections.append(conn)
                        else:
                            # Send close event
                            try:
                                await asyncio.wait_for(
                                    conn.queue.put({"type": "close", "reason": "timeout"}),
                                    timeout=0.5,
                                )
                            except Exception:
                                pass

                    if alive_connections:
                        self._connections[user_id] = alive_connections
                    else:
                        del self._connections[user_id]

            except asyncio.CancelledError:
                break
            except Exception:
                # Log error but continue
                pass


# Global instance (in production, would be managed by dependency injection)
_realtime_service: RealTimeNotificationService | None = None


def get_realtime_service() -> RealTimeNotificationService:
    """Get or create the global real-time service instance."""
    global _realtime_service
    if _realtime_service is None:
        _realtime_service = RealTimeNotificationService()
    return _realtime_service


async def startup_realtime() -> None:
    """Initialize real-time service on application startup."""
    service = get_realtime_service()
    await service.start()


async def shutdown_realtime() -> None:
    """Shutdown real-time service on application shutdown."""
    global _realtime_service
    if _realtime_service:
        await _realtime_service.stop()
        _realtime_service = None
