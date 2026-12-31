"""AdminControl Monitoring API Routes.

P17-027 to P17-032 — Platform Health, Dependencies, Jobs, Storage, Backup, DR.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.admincontrol.service.monitoring_service import MonitoringService
from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-monitoring"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PlatformHealthResponse(BaseModel):
    overall_status: str
    components: dict[str, Any]
    checked_at: datetime


class ComponentHealthHistoryResponse(BaseModel):
    status: str
    latency_ms: float | None
    error_rate: float | None
    throughput_rps: float | None
    queue_depth: int | None
    recorded_at: datetime


class DependencyStatusResponse(BaseModel):
    dependencies: dict[str, Any]
    checked_at: datetime


class JobStatisticsResponse(BaseModel):
    period_hours: int
    total_jobs: int
    completed: int
    failed: int
    pending: int
    running: int
    by_type: dict[str, int]
    avg_duration_ms: int
    period_start: str
    period_end: str


class FailedJobResponse(BaseModel):
    id: UUID
    job_type: str
    status: str
    error_class: str | None
    attempt_count: int
    created_at: datetime
    available_at: datetime


class StorageStatusResponse(BaseModel):
    database: dict[str, Any]
    object_storage: dict[str, Any]
    redis: dict[str, Any]


class BackupStatusResponse(BaseModel):
    last_backup: dict[str, Any]
    next_scheduled: str
    retention_days: int
    recent_backups: list[dict[str, Any]]


class BackupTriggerResponse(BaseModel):
    backup_id: UUID
    type: str
    status: str
    started_at: datetime


class BackupVerificationResponse(BaseModel):
    backup_id: UUID
    verified: bool
    verified_at: str
    checksum_match: bool


class RecoveryPlanResponse(BaseModel):
    rto_hours: int
    rpo_hours: int
    last_tested: str
    procedures: list[dict[str, Any]]
    contacts: list[dict[str, str]]


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_monitoring_service(
    db: Session = Depends(get_session),
) -> MonitoringService:
    return MonitoringService(db)


# =============================================================================
# ROUTER
# =========================================================================

router = APIRouter(prefix="/api/v1/admin", tags=["admincontrol-monitoring"])


# =============================================================================
# PLATFORM HEALTH
# =========================================================================


@router.get(
    "/monitoring/health",
    response_model=dict[str, Any],
)
def get_platform_health(
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get overall platform health status."""
    tenant = _tenant_context(request)
    return monitoring_service.get_platform_health(
        actor_user_id=tenant.user_id,
    )


@router.get(
    "/monitoring/health/{component}/history",
    response_model=list[dict[str, Any]],
)
def get_component_health_history(
    component: str,
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> list[dict[str, Any]]:
    """Get health history for a specific component."""
    tenant = _tenant_context(request)
    return monitoring_service.get_component_health_history(
        actor_user_id=tenant.user_id,
        component=component,
        hours=hours,
        limit=limit,
    )


@router.post(
    "/monitoring/health/snapshot",
    response_model=dict[str, Any],
)
def record_health_snapshot(
    request: Request,
    component: str = Query(...),
    status: str = Query(...),
    latency_ms: float | None = Query(None),
    error_rate: float | None = Query(None),
    throughput_rps: float | None = Query(None),
    queue_depth: int | None = Query(None),
    metrics: dict[str, Any] | None = Body(None),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Record a health snapshot (called by monitoring agents)."""
    _tenant_context(request)
    return monitoring_service.record_health_snapshot(
        component=component,
        status=status,
        latency_ms=latency_ms,
        error_rate=error_rate,
        throughput_rps=throughput_rps,
        queue_depth=queue_depth,
        metrics=metrics,
    )


# =============================================================================
# DEPENDENCY MONITORING
# =========================================================================


@router.get(
    "/monitoring/dependencies",
    response_model=dict[str, Any],
)
def get_dependency_status(
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get status of all external dependencies."""
    tenant = _tenant_context(request)
    return monitoring_service.get_dependency_status(
        actor_user_id=tenant.user_id,
    )


@router.post(
    "/monitoring/dependencies/{dependency}/check",
    response_model=dict[str, Any],
)
def check_dependency(
    dependency: str,
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Check a specific dependency."""
    tenant = _tenant_context(request)
    return monitoring_service.check_dependency(
        actor_user_id=tenant.user_id,
        dependency=dependency,
    )


# =============================================================================
# BACKGROUND JOB & QUEUE ADMINISTRATION
# =========================================================================


@router.get(
    "/jobs/statistics",
    response_model=dict[str, Any],
)
def get_job_statistics(
    request: Request,
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get background job processing statistics."""
    tenant = _tenant_context(request)
    return monitoring_service.get_job_statistics(
        actor_user_id=tenant.user_id,
        hours=hours,
    )


@router.get(
    "/jobs/failed",
    response_model=list[dict[str, Any]],
)
def list_failed_jobs(
    request: Request,
    job_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> list[dict[str, Any]]:
    """Get failed jobs for inspection."""
    tenant = _tenant_context(request)
    return monitoring_service.get_failed_jobs(
        actor_user_id=tenant.user_id,
        job_type=job_type,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/jobs/{job_id}/retry",
    response_model=dict[str, Any],
)
def retry_failed_job(
    job_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Manually retry a failed job."""
    tenant = _tenant_context(request)
    return monitoring_service.retry_failed_job(
        actor_user_id=tenant.user_id,
        job_id=job_id,
    )


@router.post(
    "/jobs/{job_id}/cancel",
    response_model=dict[str, Any],
)
def cancel_job(
    job_id: UUID,
    request: Request,
    reason: str = Query(..., min_length=1, max_length=512),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Cancel a pending/running job."""
    tenant = _tenant_context(request)
    return monitoring_service.cancel_job(
        actor_user_id=tenant.user_id,
        job_id=job_id,
        reason=reason,
    )


# =============================================================================
# STORAGE, BACKUP & RECOVERY
# =========================================================================


@router.get(
    "/storage/status",
    response_model=dict[str, Any],
)
def get_storage_status(
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get storage usage and status."""
    tenant = _tenant_context(request)
    return monitoring_service.get_storage_status(
        actor_user_id=tenant.user_id,
    )


@router.get(
    "/backup/status",
    response_model=dict[str, Any],
)
def get_backup_status(
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get backup status and history."""
    tenant = _tenant_context(request)
    return monitoring_service.get_backup_status(
        actor_user_id=tenant.user_id,
    )


@router.post(
    "/backup/trigger",
    response_model=dict[str, Any],
)
def trigger_backup(
    request: Request,
    backup_type: str = Query("full", pattern="^(full|incremental|differential)$"),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Trigger a manual backup."""
    tenant = _tenant_context(request)
    return monitoring_service.trigger_backup(
        actor_user_id=tenant.user_id,
        backup_type=backup_type,
    )


@router.post(
    "/backup/{backup_id}/verify",
    response_model=dict[str, Any],
)
def verify_backup(
    backup_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Verify a backup integrity."""
    tenant = _tenant_context(request)
    return monitoring_service.verify_backup(
        actor_user_id=tenant.user_id,
        backup_id=backup_id,
    )


# =============================================================================
# DISASTER RECOVERY
# =========================================================================


@router.get(
    "/disaster-recovery/plan",
    response_model=dict[str, Any],
)
def get_recovery_plan(
    request: Request,
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Get disaster recovery plan."""
    tenant = _tenant_context(request)
    return monitoring_service.get_recovery_plan(
        actor_user_id=tenant.user_id,
    )


@router.post(
    "/disaster-recovery/test",
    response_model=dict[str, Any],
)
def test_recovery_procedure(
    request: Request,
    component: str = Query(..., pattern="^(database|object_storage|redis|full)$"),
    db: Session = Depends(get_session),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
) -> dict[str, Any]:
    """Test a disaster recovery procedure."""
    tenant = _tenant_context(request)
    return monitoring_service.test_recovery_procedure(
        actor_user_id=tenant.user_id,
        component=component,
    )


def get_monitoring_service(
    db: Session = Depends(get_session),
) -> MonitoringService:
    return MonitoringService(db)
