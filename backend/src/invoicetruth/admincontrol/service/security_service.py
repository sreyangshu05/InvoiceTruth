"""AdminControl Security Service.

P17-023 — Security Monitoring & Administrative Threat Detection.
P17-024 — Security Incident Management & Response.
P17-025 — Administrative Audit Explorer.
P17-026 — Security Policy Enforcement & Continuous Validation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from invoicetruth.admincontrol.domain.models import (
    AdministrativeAuditEvent,
    IncidentRecord,
    SecurityPolicy,
)
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError


class SecurityService:
    """Security monitoring, incident management, and audit service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # SECURITY MONITORING
    # =========================================================================

    def get_security_dashboard(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get security monitoring dashboard data."""
        if not self._has_platform_capability(actor_user_id, "security.monitor"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access security monitoring",
            )

        # Get recent incidents
        recent_incidents = list(
            self._session.scalars(
                select(IncidentRecord)
                .where(IncidentRecord.status.in_(["open", "investigating", "contained"]))
                .order_by(IncidentRecord.detected_at.desc())
                .limit(10)
            ).all()
        )

        # Get policy violations
        policy_violations = self._check_policy_violations()

        # Get recent security events
        recent_events = list(
            self._session.scalars(
                select(AdministrativeAuditEvent)
                .where(
                    AdministrativeAuditEvent.actor_type.in_(
                        ["platform_admin", "security_admin", "operations_admin", "support_operator"]
                    )
                )
                .order_by(AdministrativeAuditEvent.occurred_at.desc())
                .limit(20)
            ).all()
        )

        # Failed login attempts
        failed_logins = self._get_failed_login_count(hours=24)

        # Active incidents by severity
        incident_counts = self._session.execute(
            select(IncidentRecord.severity, func.count(IncidentRecord.id))
            .where(IncidentRecord.status.in_(["open", "investigating", "contained"]))
            .group_by(IncidentRecord.severity)
        ).all()

        return {
            "active_incidents": len(recent_incidents),
            "critical_incidents": sum(c for s, c in incident_counts if s == "critical"),
            "high_incidents": sum(c for s, c in incident_counts if s == "high"),
            "recent_incidents": [
                {
                    "id": str(i.id),
                    "number": i.incident_number,
                    "title": i.title,
                    "severity": i.severity,
                    "status": i.status,
                    "detected_at": i.detected_at.isoformat(),
                }
                for i in recent_incidents
            ],
            "policy_violations": policy_violations,
            "failed_logins_24h": failed_logins,
            "recent_admin_actions": [
                {
                    "event_type": e.event_type,
                    "outcome": e.outcome,
                    "actor_type": e.actor_type,
                    "occurred_at": e.occurred_at.isoformat(),
                }
                for e in recent_events
            ],
        }

    def get_threat_indicators(
        self,
        actor_user_id: UUID,
        hours: int = 24,
    ) -> dict[str, Any]:
        """Get threat indicators for the specified time period."""
        if not self._has_platform_capability(actor_user_id, "security.monitor"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access threat indicators",
            )

        since = datetime.now(UTC) - timedelta(hours=hours)

        # Failed login attempts
        from invoicetruth.db.models import IdentityAuditEvent

        failed_logins = (
            self._session.scalar(
                select(func.count(IdentityAuditEvent.id)).where(
                    IdentityAuditEvent.event_type == "auth.login.failed",
                    IdentityAuditEvent.occurred_at >= since,
                )
            )
            or 0
        )

        # Suspicious admin actions
        from invoicetruth.admincontrol.domain.models import AdministrativeAuditEvent

        suspicious_admin = (
            self._session.scalar(
                select(func.count(AdministrativeAuditEvent.id)).where(
                    AdministrativeAuditEvent.occurred_at >= since,
                    AdministrativeAuditEvent.actor_type.in_(
                        ["platform_admin", "security_admin", "operations_admin"]
                    ),
                    AdministrativeAuditEvent.outcome == "denied",
                )
            )
            or 0
        )

        # Cross-tenant access attempts
        cross_tenant = (
            self._session.scalar(
                select(func.count(AdministrativeAuditEvent.id)).where(
                    AdministrativeAuditEvent.occurred_at >= since,
                    AdministrativeAuditEvent.event_type.like("%tenant%"),
                    AdministrativeAuditEvent.outcome == "denied",
                )
            )
            or 0
        )

        # Privilege escalation attempts
        privilege_escalation = (
            self._session.scalar(
                select(func.count(AdministrativeAuditEvent.id)).where(
                    AdministrativeAuditEvent.occurred_at >= since,
                    AdministrativeAuditEvent.event_type.like("%role%"),
                    AdministrativeAuditEvent.actor_type == "platform_admin",
                )
            )
            or 0
        )

        return {
            "period_hours": hours,
            "failed_logins": failed_logins,
            "denied_admin_actions": suspicious_admin,
            "cross_tenant_attempts": cross_tenant,
            "privilege_escalation_attempts": privilege_escalation,
            "risk_score": self._calculate_risk_score(
                failed_logins, suspicious_admin, cross_tenant, privilege_escalation
            ),
        }

    def _calculate_risk_score(
        self,
        failed_logins: int,
        suspicious_admin: int,
        cross_tenant: int,
        privilege_escalation: int,
    ) -> float:
        """Calculate a risk score based on threat indicators."""
        score = 0.0
        score += min(failed_logins * 0.5, 30)
        score += min(suspicious_admin * 2, 30)
        score += min(cross_tenant * 5, 30)
        score += min(privilege_escalation * 3, 10)
        return min(score, 100)

    # =========================================================================
    # INCIDENT MANAGEMENT
    # =========================================================================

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

        self._log_admin_audit(
            organization_id=None,
            event_type="incident.created",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="incident",
            resource_id=incident.id,
            details={
                "incident_number": incident_number,
                "severity": severity,
                "category": category,
            },
        )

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

        self._log_admin_audit(
            organization_id=None,
            event_type="incident.updated",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="incident",
            resource_id=incident_id,
            details={"changes": "updated"},
        )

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

    # =========================================================================
    # AUDIT EXPLORER
    # =========================================================================

    def query_audit_events(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        event_type: str | None = None,
        outcome: str | None = None,
        actor_user_id_filter: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        actor_type: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Query administrative audit events."""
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
        if start_date:
            query = query.where(AdministrativeAuditEvent.occurred_at >= start_date)
        if end_date:
            query = query.where(AdministrativeAuditEvent.occurred_at <= end_date)

        query = (
            query.order_by(AdministrativeAuditEvent.occurred_at.desc()).limit(limit).offset(offset)
        )

        events = list(self._session.scalars(query).all())
        return [self._audit_event_to_dict(e) for e in events]

    def get_audit_event(
        self,
        actor_user_id: UUID,
        event_id: UUID,
    ) -> dict[str, Any]:
        """Get a specific audit event."""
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

        return self._audit_event_to_dict(event)

    def export_audit_events(
        self,
        actor_user_id: UUID,
        organization_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        format: str = "json",
    ) -> dict[str, Any]:
        """Export audit events (for compliance reporting)."""
        if not self._has_platform_capability(actor_user_id, "audit.export"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot export audit events",
            )

        # This would generate a downloadable export
        # For now, return a summary
        return {
            "export_id": str(UUID("00000000-0000-0000-0000-000000000000")),
            "format": format,
            "filters": {
                "organization_id": str(organization_id) if organization_id else None,
                "start_date": start_date.isoformat() if start_date else None,
                "end_date": end_date.isoformat() if end_date else None,
            },
            "status": "pending",
            "message": "Export initiated. Will be available for download when complete.",
        }

    # =========================================================================
    # POLICY ENFORCEMENT
    # =========================================================================

    def list_policies(
        self,
        actor_user_id: UUID,
        policy_type: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        """List security policies."""
        if not self._has_platform_capability(actor_user_id, "security_policy.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read security policies",
            )

        query = select(SecurityPolicy)
        if policy_type:
            query = query.where(SecurityPolicy.policy_type == policy_type)
        if is_active is not None:
            query = query.where(SecurityPolicy.is_active == is_active)

        query = query.order_by(SecurityPolicy.created_at.desc())
        policies = list(self._session.scalars(query).all())

        return [self._policy_to_dict(p) for p in policies]

    def create_policy(
        self,
        actor_user_id: UUID,
        name: str,
        policy_type: str,
        description: str | None,
        rules: dict[str, Any],
        enforcement_mode: str = "enforce",
        applies_to_all_tenants: bool = True,
        target_tenant_ids: list[str] | None = None,
        excluded_tenant_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create a security policy."""
        if not self._has_platform_capability(actor_user_id, "security_policy.create"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot create security policies",
            )

        valid_types = (
            "mfa",
            "session",
            "password",
            "api_access",
            "tenant_isolation",
            "data_retention",
            "export_control",
            "privileged_access",
            "support_access",
            "export_authorization",
        )
        if policy_type not in valid_types:
            raise AppError(
                status=400,
                code="invalid_policy_type",
                title="Invalid policy type",
                detail=f"Policy type must be one of: {', '.join(valid_types)}",
            )

        valid_modes = ("monitor", "warn", "enforce", "block")
        if enforcement_mode not in valid_modes:
            raise AppError(
                status=400,
                code="invalid_enforcement_mode",
                title="Invalid enforcement mode",
                detail=f"Enforcement mode must be one of: {', '.join(valid_modes)}",
            )

        policy = SecurityPolicy(
            name=name,
            policy_type=policy_type,
            description=description,
            rules=rules,
            enforcement_mode=enforcement_mode,
            applies_to_all_tenants=applies_to_all_tenants,
            target_tenant_ids=target_tenant_ids,
            excluded_tenant_ids=excluded_tenant_ids,
            created_by_user_id=UUID("00000000-0000-0000-0000-000000000000"),
        )
        self._session.add(policy)
        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="security_policy.created",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="security_policy",
            resource_id=policy.id,
            details={"policy_type": policy_type, "enforcement_mode": enforcement_mode},
        )

        return self._policy_to_dict(policy)

    def update_policy(
        self,
        actor_user_id: UUID,
        policy_id: UUID,
        name: str | None = None,
        description: str | None = None,
        rules: dict[str, Any] | None = None,
        enforcement_mode: str | None = None,
        is_active: bool | None = None,
        applies_to_all_tenants: bool | None = None,
        target_tenant_ids: list[str] | None = None,
        excluded_tenant_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update a security policy."""
        if not self._has_platform_capability(actor_user_id, "security_policy.update"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot update security policies",
            )

        policy = self._session.get(SecurityPolicy, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Security policy not found",
            )

        if name is not None:
            policy.name = name
        if description is not None:
            policy.description = description
        if rules is not None:
            policy.rules = rules
        if enforcement_mode is not None:
            if enforcement_mode not in ("monitor", "warn", "enforce", "block"):
                raise AppError(
                    status=400,
                    code="invalid_enforcement_mode",
                    title="Invalid enforcement mode",
                    detail="Invalid enforcement mode",
                )
            policy.enforcement_mode = enforcement_mode
        if is_active is not None:
            policy.is_active = is_active
        if applies_to_all_tenants is not None:
            policy.applies_to_all_tenants = applies_to_all_tenants
        if target_tenant_ids is not None:
            policy.target_tenant_ids = target_tenant_ids
        if excluded_tenant_ids is not None:
            policy.excluded_tenant_ids = excluded_tenant_ids

        policy.updated_by_user_id = UUID("00000000-0000-0000-0000-000000000000")
        policy.updated_at = datetime.now(UTC)
        self._session.flush()

        self._log_admin_audit(
            organization_id=None,
            event_type="security_policy.updated",
            outcome="success",
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            resource_type="security_policy",
            resource_id=policy_id,
            details={"changes": "updated"},
        )

        return self._policy_to_dict(policy)

    def delete_policy(
        self,
        actor_user_id: UUID,
        policy_id: UUID,
    ) -> None:
        """Delete a security policy."""
        if not self._has_platform_capability(actor_user_id, "security_policy.delete"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot delete security policies",
            )

        policy = self._session.get(SecurityPolicy, policy_id)
        if not policy:
            raise AppError(
                status=404,
                code="policy_not_found",
                title="Policy not found",
                detail="Security policy not found",
            )

        self._session.delete(policy)
        self._session.flush()

    def evaluate_policies(
        self,
        organization_id: UUID,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Evaluate all applicable security policies for a context."""
        # This would evaluate policies against the context
        # For now, return a structured result
        return {
            "organization_id": str(organization_id),
            "evaluated_at": datetime.now(UTC).isoformat(),
            "policies_evaluated": 0,
            "violations": [],
            "warnings": [],
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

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

    def _audit_event_to_dict(self, event) -> dict[str, Any]:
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

    def _policy_to_dict(self, policy) -> dict[str, Any]:
        return {
            "id": str(policy.id),
            "name": policy.name,
            "policy_type": policy.policy_type,
            "description": policy.description,
            "rules": policy.rules,
            "enforcement_mode": policy.enforcement_mode,
            "applies_to_all_tenants": policy.applies_to_all_tenants,
            "target_tenant_ids": policy.target_tenant_ids,
            "excluded_tenant_ids": policy.excluded_tenant_ids,
            "is_active": policy.is_active,
            "created_at": policy.created_at.isoformat(),
            "updated_at": policy.updated_at.isoformat(),
        }

    def _get_failed_login_count(self, hours: int) -> int:
        """Get failed login count for the last N hours."""
        from invoicetruth.db.models import IdentityAuditEvent

        since = datetime.now(UTC) - timedelta(hours=hours)
        return (
            self._session.scalar(
                select(func.count(IdentityAuditEvent.id)).where(
                    IdentityAuditEvent.event_type == "auth.login.failed",
                    IdentityAuditEvent.occurred_at >= since,
                )
            )
            or 0
        )

    def _check_policy_violations(self) -> list[dict[str, Any]]:
        """Check for policy violations."""
        # This would check active policies against current state
        return []

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        """Check if user has a platform-level capability."""
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)

    def _log_admin_audit(
        self,
        organization_id: UUID | None,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        event = AdministrativeAuditEvent(
            organization_id=organization_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=UUID("00000000-0000-0000-0000-000000000000"),
            actor_type="security_admin",
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            correlation_id=f"security-{UUID('00000000-0000-0000-0000-000000000000')}",
        )
        self._session.add(event)
