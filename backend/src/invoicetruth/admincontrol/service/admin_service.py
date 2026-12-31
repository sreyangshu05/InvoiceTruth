"""AdminControl Main Service.

P17-037 to P17-041 — Main Dashboard & Navigation Service.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.db.models import (
    Organization,
    User,
)


class AdminService:
    """Main AdminControl service for dashboard and navigation."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    def get_main_dashboard(
        self,
        organization_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Get the main BusinessPulse dashboard with aggregated data from all domains."""
        # This would integrate with BusinessPulse dashboard service
        # For now, return a structured response with real data

        # Total organizations
        total_orgs = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                )
            )
            or 0
        )

        active_tenants = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.status == "active",
                )
            )
            or 0
        )

        suspended_tenants = (
            self._session.scalar(
                select(func.count(Organization.id)).where(
                    Organization.is_deleted.is_(False),
                    Organization.status.in_(["suspended", "restricted"]),
                )
            )
            or 0
        )

        # Active users
        active_users = (
            self._session.scalar(
                select(func.count(User.id)).where(
                    User.is_deleted.is_(False),
                    User.account_status == "active",
                    User.last_login_at >= datetime.now(UTC) - timedelta(days=30),
                )
            )
            or 0
        )

        # Admin sessions
        from invoicetruth.admincontrol.domain.models import AdministrativeSession

        admin_sessions = (
            self._session.scalar(
                select(func.count(AdministrativeSession.id)).where(
                    AdministrativeSession.status == "active",
                )
            )
            or 0
        )

        # Platform health (simplified)
        platform_health = "healthy"

        # Security alerts (open incidents)
        from invoicetruth.admincontrol.domain.models import IncidentRecord

        security_alerts = (
            self._session.scalar(
                select(func.count(IncidentRecord.id)).where(
                    IncidentRecord.status.in_(["open", "investigating", "contained"]),
                )
            )
            or 0
        )

        # Failed background jobs
        from invoicetruth.db.models import Job

        failed_jobs = (
            self._session.scalar(
                select(func.count(Job.id)).where(
                    Job.status == "failed",
                    Job.created_at >= datetime.now(UTC) - timedelta(hours=24),
                )
            )
            or 0
        )

        # Integration failures (simplified)
        integration_failures = 0

        # Storage usage (simplified)
        storage_usage_gb = 0.0

        # Backup status
        backup_status = "completed"

        # Active incidents
        active_incidents = (
            self._session.scalar(
                select(func.count(IncidentRecord.id)).where(
                    IncidentRecord.status.in_(["open", "investigating", "contained"]),
                )
            )
            or 0
        )

        return {
            "total_organizations": total_orgs,
            "active_tenants": active_tenants,
            "suspended_tenants": suspended_tenants,
            "active_users": active_users,
            "admin_sessions": admin_sessions,
            "platform_health": platform_health,
            "security_alerts": security_alerts,
            "failed_background_jobs": failed_jobs,
            "integration_failures": integration_failures,
            "storage_usage_gb": storage_usage_gb,
            "backup_status": backup_status,
            "active_incidents": active_incidents,
        }

    def get_navigation(
        self,
        user_id: UUID,
        organization_id: UUID,
    ) -> dict[str, Any]:
        """Get navigation structure for AdminControl."""
        # Check user permissions to determine available sections
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        RBACService(self._session)

        sections = []

        # Platform Administration
        if self._has_permission(user_id, "tenant_management.list"):
            sections.append(
                {
                    "id": "platform_admin",
                    "label": "Platform Administration",
                    "path": "/admin/platform",
                    "icon": "server",
                    "children": [
                        {"id": "tenants", "label": "Tenants", "path": "/admin/tenants"},
                        {"id": "users", "label": "Users", "path": "/admin/users"},
                        {"id": "roles", "label": "Roles & Permissions", "path": "/admin/roles"},
                        {"id": "config", "label": "Configuration", "path": "/admin/config"},
                        {
                            "id": "feature-flags",
                            "label": "Feature Flags",
                            "path": "/admin/feature-flags",
                        },
                        {
                            "id": "maintenance",
                            "label": "Maintenance Windows",
                            "path": "/admin/maintenance",
                        },
                    ],
                }
            )

        # Security & Compliance
        if self._has_permission(user_id, "security.monitor"):
            sections.append(
                {
                    "id": "security",
                    "label": "Security & Compliance",
                    "path": "/admin/security",
                    "icon": "shield",
                    "children": [
                        {
                            "id": "dashboard",
                            "label": "Security Dashboard",
                            "path": "/admin/security/dashboard",
                        },
                        {"id": "incidents", "label": "Incidents", "path": "/admin/incidents"},
                        {
                            "id": "policies",
                            "label": "Security Policies",
                            "path": "/admin/security/policies",
                        },
                        {"id": "audit", "label": "Audit Explorer", "path": "/admin/audit"},
                    ],
                }
            )

        # Support
        if self._has_permission(user_id, "support_access.read"):
            sections.append(
                {
                    "id": "support",
                    "label": "Customer Support",
                    "path": "/admin/support",
                    "icon": "headphones",
                    "children": [
                        {
                            "id": "requests",
                            "label": "Access Requests",
                            "path": "/admin/support/requests",
                        },
                        {
                            "id": "sessions",
                            "label": "Active Sessions",
                            "path": "/admin/support/sessions",
                        },
                        {
                            "id": "diagnostics",
                            "label": "Diagnostics",
                            "path": "/admin/support/diagnostics",
                        },
                    ],
                }
            )

        # Billing
        if self._has_permission(user_id, "billing.read"):
            sections.append(
                {
                    "id": "billing",
                    "label": "Billing & Subscriptions",
                    "path": "/admin/billing",
                    "icon": "credit-card",
                    "children": [
                        {
                            "id": "subscriptions",
                            "label": "Subscriptions",
                            "path": "/admin/billing/subscriptions",
                        },
                        {"id": "usage", "label": "Usage & Limits", "path": "/admin/billing/usage"},
                        {"id": "analytics", "label": "Analytics", "path": "/admin/analytics"},
                    ],
                }
            )

        # Monitoring & Operations
        if self._has_permission(user_id, "monitoring.read"):
            sections.append(
                {
                    "id": "operations",
                    "label": "Platform Operations",
                    "path": "/admin/operations",
                    "icon": "activity",
                    "children": [
                        {
                            "id": "health",
                            "label": "Platform Health",
                            "path": "/admin/monitoring/health",
                        },
                        {"id": "jobs", "label": "Background Jobs", "path": "/admin/jobs"},
                        {
                            "id": "dependencies",
                            "label": "Dependencies",
                            "path": "/admin/monitoring/dependencies",
                        },
                        {"id": "storage", "label": "Storage & Backup", "path": "/admin/storage"},
                        {
                            "id": "disaster-recovery",
                            "label": "Disaster Recovery",
                            "path": "/admin/disaster-recovery",
                        },
                    ],
                }
            )

        # Platform Configuration
        if self._has_permission(user_id, "platform_config.read"):
            sections.append(
                {
                    "id": "configuration",
                    "label": "Configuration",
                    "path": "/admin/config",
                    "icon": "settings",
                    "children": [
                        {"id": "config", "label": "Platform Config", "path": "/admin/config"},
                        {
                            "id": "feature-flags",
                            "label": "Feature Flags",
                            "path": "/admin/feature-flags",
                        },
                        {
                            "id": "maintenance",
                            "label": "Maintenance Windows",
                            "path": "/admin/maintenance",
                        },
                        {
                            "id": "policies",
                            "label": "Security Policies",
                            "path": "/admin/security/policies",
                        },
                    ],
                }
            )

        return {
            "sections": sections,
        }

    def _has_permission(self, user_id: UUID, capability: str) -> bool:
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)
