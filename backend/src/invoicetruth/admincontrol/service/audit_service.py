"""AdminControl Audit Service.

P17-025 — Administrative Audit Explorer.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from invoicetruth.admincontrol.domain.models import AdministrativeAuditEvent
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError


class AuditService:
    """Administrative audit exploration service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def query_events(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        event_type: str | None = None,
        outcome: str | None = None,
        actor_user_id_filter: UUID | None = None,
        actor_type: str | None = None,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        correlation_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Query administrative audit events with filters."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        query = select(AdministrativeAuditEvent)

        if organization_id:
            query = query.where(AdministrativeAuditEvent.organization_id == organization_id)
        if event_type:
            query = query.where(AdministrativeAuditEvent.event_type == event_type)
        if outcome:
            query = query.where(AdministrativeAuditEvent.outcome == outcome)
        if actor_user_id_filter:
            query = query.where(AdministrativeAuditEvent.actor_user_id == actor_user_id_filter)
        if actor_type:
            query = query.where(AdministrativeAuditEvent.actor_type == actor_type)
        if resource_type:
            query = query.where(AdministrativeAuditEvent.resource_type == resource_type)
        if resource_id:
            query = query.where(AdministrativeAuditEvent.resource_id == resource_id)
        if start_date:
            query = query.where(AdministrativeAuditEvent.occurred_at >= start_date)
        if end_date:
            query = query.where(AdministrativeAuditEvent.occurred_at <= end_date)
        if correlation_id:
            query = query.where(AdministrativeAuditEvent.correlation_id == correlation_id)

        query = (
            query.order_by(AdministrativeAuditEvent.occurred_at.desc()).limit(limit).offset(offset)
        )

        events = list(self._session.scalars(query).all())
        return [self._event_to_dict(e) for e in events]

    def get_event(
        self,
        actor_user_id: UUID,
        event_id: UUID,
    ) -> dict[str, Any]:
        """Get a specific audit event by ID."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        event = self._session.get(AdministrativeAuditEvent, event_id)
        if not event:
            raise AppError(
                status=404,
                code="event_not_found",
                title="Audit event not found",
                detail="Audit event not found",
            )

        return self._event_to_dict(event)

    def get_event_statistics(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get audit event statistics for the specified period."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit statistics",
            )

        since = datetime.now(UTC) - timedelta(days=days)

        query = select(
            AdministrativeAuditEvent.event_type,
            AdministrativeAuditEvent.outcome,
            func.count(AdministrativeAuditEvent.id),
        ).where(AdministrativeAuditEvent.occurred_at >= since)

        if organization_id:
            query = query.where(AdministrativeAuditEvent.organization_id == organization_id)

        query = query.group_by(
            AdministrativeAuditEvent.event_type,
            AdministrativeAuditEvent.outcome,
        )

        results = self._session.execute(query).all()

        by_type = {}
        by_outcome = {}
        total = 0

        for event_type, outcome, count in results:
            total += count
            by_type[event_type] = by_type.get(event_type, 0) + count
            by_outcome[outcome] = by_outcome.get(outcome, 0) + count

        # Events per day
        daily = dict(
            self._session.execute(
                select(
                    func.date(AdministrativeAuditEvent.occurred_at),
                    func.count(AdministrativeAuditEvent.id),
                )
                .where(
                    AdministrativeAuditEvent.occurred_at >= since,
                )
                .group_by(func.date(AdministrativeAuditEvent.occurred_at))
                .order_by(func.date(AdministrativeAuditEvent.occurred_at))
            ).all()
        )

        return {
            "period_days": days,
            "total_events": total,
            "by_event_type": by_type,
            "by_outcome": by_outcome,
            "daily_counts": {str(k): v for k, v in daily.items()},
        }

    def get_event_types(
        self,
        actor_user_id: UUID,
    ) -> list[str]:
        """Get list of all event types in the audit log."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        types = self._session.scalars(
            select(AdministrativeAuditEvent.event_type)
            .distinct()
            .order_by(AdministrativeAuditEvent.event_type)
        ).all()

        return list(types)

    def get_actor_types(
        self,
        actor_user_id: UUID,
    ) -> list[str]:
        """Get list of all actor types in the audit log."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        types = self._session.scalars(
            select(AdministrativeAuditEvent.actor_type)
            .distinct()
            .order_by(AdministrativeAuditEvent.actor_type)
        ).all()

        return list(types)

    def export_events(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Export audit events for compliance reporting."""
        if not self._has_platform_capability(actor_user_id, "audit.export"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot export audit events",
            )

        if format not in ("json", "csv"):
            raise AppError(
                status=400,
                code="invalid_format",
                title="Invalid format",
                detail="Format must be json or csv",
            )

        # This would generate an actual export file
        # For now, return export metadata
        export_id = UUID("00000000-0000-0000-0000-000000000000")
        return {
            "export_id": str(export_id),
            "format": format,
            "filters": {
                "organization_id": str(organization_id) if organization_id else None,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
            },
            "status": "pending",
            "message": "Export initiated. Will be available for download when complete.",
            "created_at": datetime.now(UTC).isoformat(),
        }

    def get_event_summary(
        self,
        actor_user_id: UUID,
        correlation_id: str,
    ) -> dict[str, Any]:
        """Get all events related to a correlation ID."""
        if not self._has_platform_capability(actor_user_id, "audit.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read audit events",
            )

        events = list(
            self._session.scalars(
                select(AdministrativeAuditEvent)
                .where(AdministrativeAuditEvent.correlation_id == correlation_id)
                .order_by(AdministrativeAuditEvent.occurred_at)
            ).all()
        )

        return {
            "correlation_id": correlation_id,
            "total_events": len(events),
            "events": [self._event_to_dict(e) for e in events],
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _event_to_dict(self, event) -> dict[str, Any]:
        return {
            "id": str(event.id),
            "organization_id": str(event.organization_id) if event.organization_id else None,
            "event_type": event.event_type,
            "outcome": event.outcome,
            "actor_user_id": str(event.actor_user_id) if event.actor_user_id else None,
            "actor_type": event.actor_type,
            "resource_type": event.resource_type,
            "resource_id": str(event.resource_id) if event.resource_id else None,
            "details": event.details,
            "correlation_id": event.correlation_id,
            "reason_code": event.reason_code,
            "occurred_at": event.occurred_at.isoformat(),
        }

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)
