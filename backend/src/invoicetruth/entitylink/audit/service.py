"""EntityLink audit service.

P08-027 — Entity Audit History & Identity Change Tracking

Implements identity audit history:
- Entity creation
- Field changes
- Identifier changes
- Alias changes
- Role changes
- Relationship changes
- Match confirmation/rejection
- Merge/split
- Manual correction
- Verification status changes
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.entitylink.domain.models import EntityAuditEvent


class AuditService:
    """Service for recording and querying entity audit events."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record_event(
        self,
        entity_id: UUID,
        organization_id: UUID,
        actor_user_id: UUID | None,
        event_type: str,
        outcome: str,
        correlation_id: str = "",
        reason_code: str | None = None,
        previous_values: dict[str, Any] | None = None,
        new_values: dict[str, Any] | None = None,
    ) -> None:
        """Record an audit event."""
        event = EntityAuditEvent(
            entity_id=entity_id,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            outcome=outcome,
            correlation_id=correlation_id[:64],
            reason_code=reason_code,
            previous_values=previous_values,
            new_values=new_values,
        )
        self._session.add(event)
        self._session.flush()

    def get_audit_history(
        self,
        entity_id: UUID,
        organization_id: UUID,
        limit: int = 50,
        offset: int = 0,
        event_types: list[str] | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Get audit history for an entity."""
        stmt = select(EntityAuditEvent).where(
            EntityAuditEvent.entity_id == entity_id,
            EntityAuditEvent.organization_id == organization_id,
        )

        if event_types:
            stmt = stmt.where(EntityAuditEvent.event_type.in_(event_types))

        if start_date:
            stmt = stmt.where(EntityAuditEvent.occurred_at >= start_date)

        if end_date:
            stmt = stmt.where(EntityAuditEvent.occurred_at <= end_date)

        stmt = stmt.order_by(EntityAuditEvent.occurred_at.desc()).limit(limit).offset(offset)

        events = self._session.execute(stmt).scalars().all()

        return [
            {
                "id": str(e.id),
                "event_type": e.event_type,
                "outcome": e.outcome,
                "actor_user_id": str(e.actor_user_id) if e.actor_user_id else None,
                "previous_values": e.previous_values,
                "new_values": e.new_values,
                "reason_code": e.reason_code,
                "occurred_at": e.occurred_at.isoformat(),
                "correlation_id": e.correlation_id,
            }
            for e in events
        ]

    def get_audit_count(
        self,
        entity_id: UUID,
        organization_id: UUID,
    ) -> int:
        """Get total audit event count for an entity."""
        return (
            self._session.scalar(
                select(func.count(EntityAuditEvent.id)).where(
                    EntityAuditEvent.entity_id == entity_id,
                    EntityAuditEvent.organization_id == organization_id,
                )
            )
            or 0
        )

    def get_entity_changes_summary(
        self,
        entity_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get summary of changes for an entity."""
        stmt = (
            select(
                EntityAuditEvent.event_type,
                func.count(EntityAuditEvent.id).label("count"),
            )
            .where(
                EntityAuditEvent.entity_id == entity_id,
                EntityAuditEvent.organization_id == organization_id,
            )
            .group_by(EntityAuditEvent.event_type)
        )

        results = self._session.execute(stmt).all()

        return {
            "entity_id": str(entity_id),
            "total_events": sum(r.count for r in results),
            "by_type": {r.event_type: r.count for r in results},
        }
