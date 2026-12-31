"""AdminControl Incident Service.

P17-024 — Security Incident Management & Response.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from invoicetruth.admincontrol.domain.models import IncidentRecord
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError


class IncidentService:
    """Security incident management service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def create_incident(
        self,
        actor_user_id: UUID,
        title: str,
        description: str,
        severity: str,
        category: str,
        affected_tenant_ids: list[str] | None = None,
        affected_resources: list[dict[str, Any]] | None = None,
        owner_user_id: UUID | None = None,
        assigned_to_user_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Create a security incident."""
        if not self._has_platform_capability(actor_user_id, "incident.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create incidents",
            )

        valid_severities = ("info", "low", "medium", "high", "critical")
        if severity not in valid_severities:
            raise AppError(
                status=400,
                code="invalid_severity",
                title="Invalid severity",
                detail=f"Severity must be one of: {', '.join(valid_severities)}",
            )

        valid_categories = (
            "authentication",
            "authorization",
            "data_exposure",
            "infrastructure",
            "provider",
            "data_integrity",
            "compliance",
        )
        if category not in valid_categories:
            raise AppError(
                status=400,
                code="invalid_category",
                title="Invalid category",
                detail=f"Category must be one of: {', '.join(valid_categories)}",
            )

        # Generate incident number
        incident_count = self._session.scalar(select(func.count(IncidentRecord.id))) or 0
        incident_number = f"INC-{datetime.now(UTC).strftime('%Y%m%d')}-{incident_count + 1:04d}"

        incident = IncidentRecord(
            incident_number=incident_number,
            title=title,
            description=description,
            severity=severity,
            category=category,
            status="open",
            affected_tenant_ids=affected_tenant_ids or [],
            affected_resources=affected_resources,
            owner_user_id=owner_user_id or UUID("00000000-0000-0000-0000-000000000000"),
            assigned_to_user_id=assigned_to_user_id,
        )
        self._session.add(incident)
        self._session.flush()

        return self._incident_to_dict(incident)

    def get_incident(
        self,
        actor_user_id: UUID,
        incident_id: UUID,
    ) -> dict[str, Any]:
        """Get incident details."""
        if not self._has_platform_capability(actor_user_id, "incident.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read incidents",
            )

        incident = self._session.get(IncidentRecord, incident_id)
        if not incident:
            raise AppError(
                status=404,
                code="incident_not_found",
                title="Incident not found",
                detail="Incident not found",
            )

        return self._incident_to_dict(incident)

    def list_incidents(
        self,
        actor_user_id: UUID,
        status: str | None = None,
        severity: str | None = None,
        category: str | None = None,
        assigned_to_me: bool = False,
        actor_user_id_filter: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List incidents with filters."""
        if not self._has_platform_capability(actor_user_id, "incident.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read incidents",
            )

        query = select(IncidentRecord)

        if status:
            query = query.where(IncidentRecord.status == status)
        if severity:
            query = query.where(IncidentRecord.severity == severity)
        if category:
            query = query.where(IncidentRecord.category == category)

        query = query.order_by(IncidentRecord.detected_at.desc()).limit(limit).offset(offset)

        incidents = list(self._session.scalars(query).all())
        return [self._incident_to_dict(i) for i in incidents]

    def update_incident(
        self,
        actor_user_id: UUID,
        incident_id: UUID,
        status: str | None = None,
        severity: str | None = None,
        assigned_to_user_id: UUID | None = None,
        resolution_summary: str | None = None,
        root_cause: str | None = None,
        remediation_steps: list[str] | None = None,
        lessons_learned: str | None = None,
    ) -> dict[str, Any]:
        """Update an incident."""
        if not self._has_platform_capability(actor_user_id, "incident.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update incidents",
            )

        incident = self._session.get(IncidentRecord, incident_id)
        if not incident:
            raise AppError(
                status=404,
                code="incident_not_found",
                title="Incident not found",
                detail="Incident not found",
            )

        if status:
            valid_statuses = (
                "open",
                "investigating",
                "contained",
                "recovered",
                "resolved",
                "closed",
            )
            if status not in valid_statuses:
                raise AppError(
                    status=400,
                    code="invalid_status",
                    title="Invalid status",
                    detail=f"Status must be one of: {', '.join(valid_statuses)}",
                )
            incident.status = status
            if status == "acknowledged" and not incident.acknowledged_at:
                incident.acknowledged_at = datetime.now(UTC)
            elif status == "contained" and not incident.contained_at:
                incident.contained_at = datetime.now(UTC)
            elif status == "resolved" and not incident.resolved_at:
                incident.resolved_at = datetime.now(UTC)
            elif status == "closed" and not incident.closed_at:
                incident.closed_at = datetime.now(UTC)
                incident.closed_by_user_id = UUID("00000000-0000-0000-0000-000000000000")

        if severity:
            valid_severities = ("info", "low", "medium", "high", "critical")
            if severity not in valid_severities:
                raise AppError(
                    status=400,
                    code="invalid_severity",
                    title="Invalid severity",
                    detail="Invalid severity",
                )
            incident.severity = severity

        if assigned_to_user_id is not None:
            incident.assigned_to_user_id = assigned_to_user_id

        if resolution_summary is not None:
            incident.resolution_summary = resolution_summary
        if root_cause is not None:
            incident.root_cause = root_cause
        if remediation_steps is not None:
            incident.remediation_steps = remediation_steps
        if lessons_learned is not None:
            incident.lessons_learned = lessons_learned

        incident.updated_at = datetime.now(UTC)
        self._session.flush()

        return self._incident_to_dict(incident)

    def resolve_incident(
        self,
        actor_user_id: UUID,
        incident_id: UUID,
        resolution_summary: str,
        root_cause: str | None = None,
        remediation_steps: list[str] | None = None,
        lessons_learned: str | None = None,
    ) -> dict[str, Any]:
        """Resolve an incident."""
        return self.update_incident(
            actor_user_id=actor_user_id,
            incident_id=incident_id,
            status="resolved",
            resolution_summary=resolution_summary,
            root_cause=root_cause,
            remediation_steps=remediation_steps,
            lessons_learned=lessons_learned,
        )

    def close_incident(
        self,
        actor_user_id: UUID,
        incident_id: UUID,
    ) -> dict[str, Any]:
        """Close a resolved incident."""
        return self.update_incident(
            actor_user_id=actor_user_id,
            incident_id=incident_id,
            status="closed",
        )

    def get_incident_statistics(
        self,
        actor_user_id: UUID,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get incident statistics for the specified period."""
        if not self._has_platform_capability(actor_user_id, "incident.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read incident statistics",
            )

        since = datetime.now(UTC) - timedelta(days=days)

        # Total incidents
        total = (
            self._session.scalar(
                select(func.count(IncidentRecord.id)).where(
                    IncidentRecord.detected_at >= since,
                )
            )
            or 0
        )

        # By severity
        by_severity = dict(
            self._session.execute(
                select(IncidentRecord.severity, func.count(IncidentRecord.id))
                .where(IncidentRecord.detected_at >= since)
                .group_by(IncidentRecord.severity)
            ).all()
        )

        # By category
        by_category = dict(
            self._session.execute(
                select(IncidentRecord.category, func.count(IncidentRecord.id))
                .where(IncidentRecord.detected_at >= since)
                .group_by(IncidentRecord.category)
            ).all()
        )

        # By status
        by_status = dict(
            self._session.execute(
                select(IncidentRecord.status, func.count(IncidentRecord.id))
                .where(IncidentRecord.detected_at >= since)
                .group_by(IncidentRecord.status)
            ).all()
        )

        # Average resolution time (for resolved incidents)
        resolved = self._session.execute(
            select(
                func.avg(
                    func.extract("epoch", IncidentRecord.resolved_at)
                    - func.extract("epoch", IncidentRecord.detected_at)
                )
            ).where(
                IncidentRecord.detected_at >= since,
                IncidentRecord.resolved_at.is_not(None),
            )
        ).scalar()

        avg_resolution_hours = None
        if resolved:
            avg_resolution_hours = round(resolved / 3600, 2)

        return {
            "period_days": days,
            "total_incidents": total,
            "by_severity": by_severity,
            "by_category": by_category,
            "by_status": by_status,
            "avg_resolution_hours": avg_resolution_hours,
        }

    def _incident_to_dict(self, incident) -> dict[str, Any]:
        return {
            "id": str(incident.id),
            "incident_number": incident.incident_number,
            "title": incident.title,
            "description": incident.description,
            "severity": incident.severity,
            "category": incident.category,
            "status": incident.status,
            "affected_tenant_ids": incident.affected_tenant_ids,
            "affected_resources": incident.affected_resources,
            "detected_at": incident.detected_at.isoformat(),
            "acknowledged_at": incident.acknowledged_at.isoformat()
            if incident.acknowledged_at
            else None,
            "contained_at": incident.contained_at.isoformat() if incident.contained_at else None,
            "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
            "closed_at": incident.closed_at.isoformat() if incident.closed_at else None,
            "owner_user_id": str(incident.owner_user_id) if incident.owner_user_id else None,
            "assigned_to_user_id": str(incident.assigned_to_user_id)
            if incident.assigned_to_user_id
            else None,
            "evidence_summary": incident.evidence_summary,
            "resolution_summary": incident.resolution_summary,
            "root_cause": incident.root_cause,
            "remediation_steps": incident.remediation_steps,
            "lessons_learned": incident.lessons_learned,
            "created_at": incident.created_at.isoformat(),
            "updated_at": incident.updated_at.isoformat(),
        }

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)
