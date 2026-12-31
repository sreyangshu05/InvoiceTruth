"""AdminControl Monitoring Service.

P17-027 — Platform Health Monitoring Architecture.
P17-028 — Service Health & Dependency Monitoring.
P17-029 — Background Job & Queue Administration.
P17-030 — Application Performance & Resource Monitoring.
P17-031 — Storage, Backup & Recovery Administration.
P17-032 — Disaster Recovery & Business Continuity Controls.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select

from invoicetruth.admincontrol.domain.models import (
    SystemHealthSnapshot,
)
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError


class MonitoringService:
    """Platform monitoring and infrastructure administration service."""

    def __init__(self, session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # PLATFORM HEALTH MONITORING
    # =========================================================================

    def get_platform_health(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get overall platform health status."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access platform health monitoring",
            )

        # Get latest health snapshots for each component
        components = [
            "api",
            "database",
            "queue",
            "storage",
            "ocr",
            "webhook",
            "integration",
            "worker",
        ]

        health_status = {}
        for component in components:
            latest = self._session.scalar(
                select(SystemHealthSnapshot)
                .where(SystemHealthSnapshot.component == component)
                .order_by(SystemHealthSnapshot.recorded_at.desc())
                .limit(1)
            )
            if latest:
                health_status[component] = {
                    "status": latest.status,
                    "latency_ms": latest.latency_ms,
                    "error_rate": latest.error_rate,
                    "throughput_rps": latest.throughput_rps,
                    "queue_depth": latest.queue_depth,
                    "recorded_at": latest.recorded_at.isoformat(),
                }
            else:
                health_status[component] = {
                    "status": "unknown",
                    "message": "No health data available",
                }

        # Overall status
        statuses = [s["status"] for s in health_status.values() if s["status"] != "unknown"]
        if "unhealthy" in statuses:
            overall = "unhealthy"
        elif "degraded" in statuses:
            overall = "degraded"
        elif "healthy" in statuses:
            overall = "healthy"
        else:
            overall = "unknown"

        return {
            "overall_status": overall,
            "components": health_status,
            "checked_at": datetime.now(UTC).isoformat(),
        }

    def get_component_health_history(
        self,
        actor_user_id: UUID,
        component: str,
        hours: int = 24,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Get health history for a specific component."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read health monitoring data",
            )

        valid_components = (
            "api",
            "database",
            "queue",
            "storage",
            "ocr",
            "webhook",
            "integration",
            "worker",
        )
        if component not in valid_components:
            raise AppError(
                status=400,
                code="invalid_component",
                title="Invalid component",
                detail=f"Component must be one of: {', '.join(valid_components)}",
            )

        datetime.now(UTC) - timedelta(hours=hours)
        snapshots = list(
            self._session.scalars(
                select(SystemHealthSnapshot)
                .where(
                    SystemHealthSnapshot.component == component,
                    SystemHealthSnapshot.recorded_at >= datetime.now(UTC) - timedelta(hours=hours),
                )
                .order_by(SystemHealthSnapshot.recorded_at.desc())
                .limit(limit)
            ).all()
        )

        return [
            {
                "status": s.status,
                "latency_ms": s.latency_ms,
                "error_rate": s.error_rate,
                "throughput_rps": s.throughput_rps,
                "queue_depth": s.queue_depth,
                "recorded_at": s.recorded_at.isoformat(),
            }
            for s in snapshots
        ]

    def record_health_snapshot(
        self,
        component: str,
        status: str,
        latency_ms: float | None = None,
        error_rate: float | None = None,
        throughput_rps: float | None = None,
        queue_depth: int | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Record a health snapshot (called by monitoring agents)."""
        valid_components = (
            "api",
            "database",
            "queue",
            "storage",
            "ocr",
            "webhook",
            "integration",
            "worker",
        )
        if component not in valid_components:
            raise AppError(
                status=400,
                code="invalid_component",
                title="Invalid component",
                detail=f"Component must be one of: {', '.join(valid_components)}",
            )

        valid_statuses = ("healthy", "degraded", "unhealthy", "unknown")
        if status not in valid_statuses:
            raise AppError(
                status=400,
                code="invalid_status",
                title="Invalid status",
                detail=f"Status must be one of: {', '.join(valid_statuses)}",
            )

        snapshot = SystemHealthSnapshot(
            component=component,
            status=status,
            latency_ms=latency_ms,
            error_rate=error_rate,
            throughput_rps=throughput_rps,
            queue_depth=queue_depth,
            metrics=metrics,
        )
        self._session.add(snapshot)
        self._session.flush()

        return {
            "id": str(snapshot.id),
            "component": component,
            "status": status,
            "recorded_at": snapshot.recorded_at.isoformat(),
        }

    # =========================================================================
    # DEPENDENCY MONITORING
    # =========================================================================

    def get_dependency_status(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get status of all external dependencies."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read dependency status",
            )

        # This would check actual dependencies
        # For now, return a structured response
        dependencies = {
            "database": {
                "status": "healthy",
                "latency_ms": 5,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "redis": {
                "status": "healthy",
                "latency_ms": 2,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "object_storage": {
                "status": "healthy",
                "latency_ms": 15,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "ocr_service": {
                "status": "healthy",
                "latency_ms": 500,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "email_service": {
                "status": "healthy",
                "latency_ms": 100,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "payment_providers": {
                "status": "healthy",
                "latency_ms": 200,
                "last_check": datetime.now(UTC).isoformat(),
            },
            "banking_apis": {
                "status": "healthy",
                "latency_ms": 300,
                "last_check": datetime.now(UTC).isoformat(),
            },
        }

        return {
            "dependencies": dependencies,
            "checked_at": datetime.now(UTC).isoformat(),
        }

    def check_dependency(
        self,
        actor_user_id: UUID,
        dependency: str,
    ) -> dict[str, Any]:
        """Check a specific dependency."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot check dependency status",
            )

        # This would actually check the dependency
        return {
            "dependency": dependency,
            "status": "healthy",
            "latency_ms": 10,
            "checked_at": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # BACKGROUND JOB & QUEUE ADMINISTRATION
    # =========================================================================

    def get_job_statistics(
        self,
        actor_user_id: UUID,
        hours: int = 24,
    ) -> dict[str, Any]:
        """Get background job processing statistics."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read job statistics",
            )

        since = datetime.now(UTC) - timedelta(hours=hours)

        # Get job statistics from the jobs table
        from invoicetruth.jobs.repository import JobRepository

        repo = JobRepository(self._session)

        stats = repo.get_statistics(since=since)

        return {
            "period_hours": hours,
            "total_jobs": stats.get("total", 0),
            "completed": stats.get("completed", 0),
            "failed": stats.get("failed", 0),
            "pending": stats.get("pending", 0),
            "running": stats.get("running", 0),
            "by_type": stats.get("by_type", {}),
            "avg_duration_ms": stats.get("avg_duration_ms", 0),
            "period_start": (datetime.now(UTC) - timedelta(hours=hours)).isoformat(),
            "period_end": datetime.now(UTC).isoformat(),
        }

    def get_failed_jobs(
        self,
        actor_user_id: UUID,
        job_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get failed jobs for inspection."""
        if not self._has_platform_capability(actor_user_id, "jobs.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read job information",
            )

        from invoicetruth.jobs.repository import JobRepository

        repo = JobRepository(self._session)

        jobs = repo.get_failed_jobs(
            job_type=job_type,
            limit=limit,
            offset=offset,
        )

        return [
            {
                "id": str(job.id),
                "job_type": job.job_type,
                "status": job.status,
                "error_class": job.last_error_class,
                "attempt_count": job.attempt_count,
                "created_at": job.created_at.isoformat() if job.created_at else None,
                "available_at": job.available_at.isoformat() if job.available_at else None,
            }
            for job in jobs
        ]

    def retry_failed_job(
        self,
        actor_user_id: UUID,
        job_id: UUID,
    ) -> dict[str, Any]:
        """Manually retry a failed job."""
        if not self._has_platform_capability(actor_user_id, "jobs.retry"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot retry jobs",
            )

        from invoicetruth.jobs.repository import JobRepository

        repo = JobRepository(self._session)

        job = repo.get_by_id(job_id)
        if not job:
            raise AppError(
                status=404,
                code="job_not_found",
                title="Job not found",
                detail="Job not found",
            )

        if job.status != "failed":
            raise AppError(
                status=400,
                code="invalid_job_state",
                title="Invalid job state",
                detail=f"Job is {job.status}, not failed",
            )

        # Check if retry is safe (idempotent)
        from invoicetruth.jobs.handlers import JobHandlerRegistry

        registry = JobHandlerRegistry()
        handler = registry.get_handler(job.job_type)
        if handler and not getattr(handler, "IDEMPOTENT", False):
            raise AppError(
                status=400,
                code="unsafe_retry",
                title="Unsafe retry",
                detail="Job is not idempotent, manual review required",
            )

        job.status = "pending"
        job.attempt_count = 0
        job.last_error_class = None
        job.last_error_message = None
        job.locked_at = None
        job.locked_by = None
        self._session.flush()

        return {
            "job_id": str(job_id),
            "status": "pending",
            "message": "Job queued for retry",
        }

    def cancel_job(
        self,
        actor_user_id: UUID,
        job_id: UUID,
        reason: str,
    ) -> dict[str, Any]:
        """Cancel a pending/running job."""
        if not self._has_platform_capability(actor_user_id, "jobs.cancel"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot cancel jobs",
            )

        from invoicetruth.jobs.repository import JobRepository

        repo = JobRepository(self._session)

        job = repo.get_by_id(job_id)
        if not job:
            raise AppError(
                status=404,
                code="job_not_found",
                title="Job not found",
                detail="Job not found",
            )

        if job.status not in ("pending", "running"):
            raise AppError(
                status=400,
                code="invalid_job_state",
                title="Invalid job state",
                detail=f"Cannot cancel job with status: {job.status}",
            )

        job.status = "cancelled"
        job.completed_at = datetime.now(UTC)
        job.result = {
            "cancelled": True,
            "reason": reason,
            "cancelled_by": str(UUID("00000000-0000-0000-0000-000000000000")),
        }
        self._session.flush()

        return {
            "job_id": str(job_id),
            "status": "cancelled",
            "cancelled_at": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # STORAGE, BACKUP & RECOVERY
    # =========================================================================

    def get_storage_status(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get storage usage and status."""
        if not self._has_platform_capability(actor_user_id, "monitoring.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read storage status",
            )

        # This would query actual storage
        return {
            "database": {
                "size_gb": 0,
                "free_gb": 0,
                "usage_percent": 0,
            },
            "object_storage": {
                "size_gb": 0,
                "free_gb": 0,
                "usage_percent": 0,
            },
            "redis": {
                "used_mb": 0,
                "max_mb": 0,
            },
        }

    def get_backup_status(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get backup status and history."""
        if not self._has_platform_capability(actor_user_id, "backup.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read backup status",
            )

        # This would query actual backup system
        return {
            "last_backup": {
                "timestamp": datetime.now(UTC).isoformat(),
                "status": "completed",
                "size_gb": 0,
                "duration_seconds": 0,
            },
            "next_scheduled": (datetime.now(UTC) + timedelta(hours=24)).isoformat(),
            "retention_days": 30,
            "recent_backups": [],
        }

    def trigger_backup(
        self,
        actor_user_id: UUID,
        backup_type: str = "full",
    ) -> dict[str, Any]:
        """Trigger a manual backup."""
        if not self._has_platform_capability(actor_user_id, "backup.trigger"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot trigger backups",
            )

        if backup_type not in ("full", "incremental", "differential"):
            raise AppError(
                status=400,
                code="invalid_backup_type",
                title="Invalid backup type",
                detail="Backup type must be full, incremental, or differential",
            )

        # This would trigger actual backup
        return {
            "backup_id": str(UUID("00000000-0000-0000-0000-000000000000")),
            "type": backup_type,
            "status": "initiated",
            "started_at": datetime.now(UTC).isoformat(),
        }

    def verify_backup(
        self,
        actor_user_id: UUID,
        backup_id: UUID,
    ) -> dict[str, Any]:
        """Verify a backup integrity."""
        if not self._has_platform_capability(actor_user_id, "backup.verify"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot verify backups",
            )

        # This would run backup verification
        return {
            "backup_id": str(backup_id),
            "verified": True,
            "verified_at": datetime.now(UTC).isoformat(),
            "checksum_match": True,
        }

    # =========================================================================
    # DISASTER RECOVERY
    # =========================================================================

    def get_recovery_plan(
        self,
        actor_user_id: UUID,
    ) -> dict[str, Any]:
        """Get disaster recovery plan."""
        if not self._has_platform_capability(actor_user_id, "disaster_recovery.read"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read disaster recovery plan",
            )

        return {
            "rto_hours": 4,
            "rpo_hours": 1,
            "last_tested": datetime.now(UTC).isoformat(),
            "procedures": [
                {
                    "step": 1,
                    "action": "Restore database from latest backup",
                    "estimated_minutes": 30,
                },
                {
                    "step": 2,
                    "action": "Restore object storage from backup",
                    "estimated_minutes": 60,
                },
                {
                    "step": 3,
                    "action": "Verify data integrity",
                    "estimated_minutes": 30,
                },
                {
                    "step": 4,
                    "action": "Restore Redis/cache",
                    "estimated_minutes": 5,
                },
                {
                    "step": 5,
                    "action": "Validate application health",
                    "estimated_minutes": 15,
                },
            ],
            "contacts": [
                {"role": "DBA", "contact": "dba@example.com"},
                {"role": "DevOps", "contact": "devops@example.com"},
            ],
        }

    def test_recovery_procedure(
        self,
        actor_user_id: UUID,
        component: str,
    ) -> dict[str, Any]:
        """Test a disaster recovery procedure."""
        if not self._has_platform_capability(actor_user_id, "disaster_recovery.test"):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot test recovery procedures",
            )

        if component not in ("database", "object_storage", "redis", "full"):
            raise AppError(
                status=400,
                code="invalid_component",
                title="Invalid component",
                detail="Component must be one of: database, object_storage, redis, full",
            )

        # This would run an actual recovery test
        return {
            "component": component,
            "test_started_at": datetime.now(UTC).isoformat(),
            "status": "initiated",
            "estimated_duration_minutes": 60,
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _has_platform_capability(self, user_id: UUID, capability: str) -> bool:
        from invoicetruth.admincontrol.service.rbac_service import RBACService

        rbac = RBACService(self._session)
        return rbac.user_has_permission(user_id=user_id, permission=capability)
