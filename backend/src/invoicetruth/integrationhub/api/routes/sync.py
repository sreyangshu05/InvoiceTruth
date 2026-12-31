"""IntegrationHub Synchronization API Routes.

P16-036 — Synchronization Scheduler & Job Orchestration API.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session
from invoicetruth.integrationhub.domain.models import (
    SyncCheckpoint,
    SyncExecution,
    SyncJob,
)
from invoicetruth.integrationhub.service.sync_service import SyncService

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-sync"])


def _job_dict(job: SyncJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "name": job.name,
        "job_type": job.job_type,
        "resource_types": job.resource_types or [],
        "cron_expression": job.cron_expression,
        "timezone": job.timezone,
        "filters": job.filters,
        "max_concurrent_executions": job.max_concurrent_executions,
        "timeout_minutes": job.timeout_minutes,
        "retry_on_failure": job.retry_on_failure,
        "max_retries": job.max_retries,
        "retry_backoff_minutes": job.retry_backoff_minutes,
        "status": job.status,
        "enabled": job.enabled,
        "last_executed_at": job.last_executed_at.isoformat() if job.last_executed_at else None,
        "next_execution_at": job.next_execution_at.isoformat() if job.next_execution_at else None,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat(),
    }


def _execution_dict(item: SyncExecution) -> dict[str, Any]:
    return {
        "id": item.id,
        "job_id": item.job_id,
        "execution_type": item.execution_type,
        "triggered_by": item.triggered_by,
        "resource_types": item.resource_types or [],
        "status": item.status,
        "progress_percent": item.progress_percent,
        "current_resource_type": item.current_resource_type,
        "records_created": item.records_created,
        "records_updated": item.records_updated,
        "records_skipped": item.records_skipped,
        "records_failed": item.records_failed,
        "duplicates_detected": item.duplicates_detected,
        "conflicts_detected": item.conflicts_detected,
        "error_count": item.error_count,
        "last_error_class": item.last_error_class,
        "last_error_message": item.last_error_message,
        "started_at": item.started_at.isoformat() if item.started_at else None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "duration_seconds": item.duration_seconds,
        "checkpoint_id": item.checkpoint_id,
        "created_at": item.created_at.isoformat(),
    }


# =============================================================================
# SCHEMAS
# =============================================================================


class SyncJobResponse(BaseModel):
    id: UUID
    name: str
    job_type: str
    resource_types: list[str]
    cron_expression: str | None
    timezone: str
    filters: dict[str, Any] | None
    max_concurrent_executions: int
    timeout_minutes: int
    retry_on_failure: bool
    max_retries: int
    retry_backoff_minutes: int
    status: str
    enabled: bool
    last_executed_at: str | None
    next_execution_at: str | None
    created_at: str
    updated_at: str


class SyncJobCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    job_type: str = Field(
        default="incremental", pattern="^(initial|incremental|full|catch_up|event_driven|manual)$"
    )
    resource_types: list[str] = Field(default_factory=list)
    cron_expression: str | None = None
    timezone: str = Field(default="UTC")
    filters: dict[str, Any] | None = None
    max_concurrent_executions: int = Field(default=1, ge=1, le=10)
    timeout_minutes: int = Field(default=60, ge=1, le=1440)
    retry_on_failure: bool = True
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_backoff_minutes: int = Field(default=5, ge=1, le=1440)


class SyncJobUpdateRequest(BaseModel):
    name: str | None = None
    job_type: str | None = Field(
        None, pattern="^(initial|incremental|full|catch_up|event_driven|manual)$"
    )
    resource_types: list[str] | None = None
    cron_expression: str | None = None
    timezone: str | None = None
    filters: dict[str, Any] | None = None
    enabled: bool | None = None
    max_concurrent_executions: int | None = None
    timeout_minutes: int | None = None
    retry_on_failure: bool | None = None
    max_retries: int | None = None
    retry_backoff_minutes: int | None = None


class SyncExecutionResponse(BaseModel):
    id: UUID
    job_id: UUID | None
    execution_type: str
    triggered_by: str | None
    status: str
    progress_percent: int
    current_resource_type: str | None
    records_created: int
    records_updated: int
    records_skipped: int
    records_failed: int
    duplicates_detected: int
    conflicts_detected: int
    error_count: int
    last_error_class: str | None
    last_error_message: str | None
    started_at: str | None
    completed_at: str | None
    duration_seconds: int | None
    checkpoint_id: UUID | None
    created_at: str


class TriggerSyncRequest(BaseModel):
    job_id: UUID | None = None
    job_type: str = Field(default="manual", pattern="^(manual|scheduled|event_driven)$")
    resource_types: list[str] = Field(default_factory=list)


class CompleteSyncRequest(BaseModel):
    status: str = Field(pattern="^(completed|failed|partial|cancelled)$")
    records_created: int = 0
    records_updated: int = 0
    records_skipped: int = 0
    records_failed: int = 0
    duplicates_detected: int = 0
    conflicts_detected: int = 0
    error_count: int = 0
    last_error_class: str | None = None
    last_error_message: str | None = None
    checkpoint_id: UUID | None = None


class SyncStatusResponse(BaseModel):
    connection_status: str
    last_sync_at: str | None
    last_sync_status: str | None
    last_sync_record_count: int
    next_sync_at: str | None
    consecutive_failures: int
    active_job: dict[str, Any] | None
    recent_executions: list[dict[str, Any]]
    checkpoints: list[dict[str, Any]]


class CheckpointResponse(BaseModel):
    id: UUID
    resource_type: str
    checkpoint_type: str
    checkpoint_value: str
    records_processed: int
    last_record_external_id: str | None
    last_record_timestamp: str | None
    is_complete: bool
    completed_at: str | None
    created_at: str
    updated_at: str


class CheckpointUpdateRequest(BaseModel):
    checkpoint_type: str = Field(pattern="^(cursor|timestamp|page_token|custom)$")
    checkpoint_value: str
    records_processed: int = 0
    last_record_external_id: str | None = None
    last_record_timestamp: str | None = None
    is_complete: bool = False


# =============================================================================
# DEPENDENCY
# =============================================================================


def get_sync_service(
    db: Session = Depends(get_session),
) -> SyncService:
    return SyncService(db)


# =============================================================================
# SYNC ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/organizations", tags=["integrationhub-sync"])


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/jobs",
    response_model=dict[str, Any],
    status_code=201,
)
def create_sync_job(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    job_data: SyncJobCreateRequest,
    db: Session = Depends(get_session),
    sync_service: SyncService = Depends(lambda db=Depends(get_session): SyncService(db)),
) -> dict[str, Any]:
    """Create a synchronization job."""
    from invoicetruth.api.routes.organizations import _tenant_context

    tenant = _tenant_context(request, db, organization_id)
    job = sync_service.create_sync_job(
        tenant.organization_id, tenant.user_id, connection_id, **job_data.model_dump()
    )
    return _job_dict(job)


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/jobs",
    response_model=list[dict[str, Any]],
)
def list_sync_jobs(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    status: str | None = Query(None),
    db: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """List sync jobs for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    return [
        _job_dict(job)
        for job in SyncService(db).list_sync_jobs(
            tenant.organization_id, tenant.user_id, connection_id, status
        )
    ]


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/jobs/{job_id}",
    response_model=dict[str, Any],
)
def get_sync_job(
    organization_id: UUID,
    connection_id: UUID,
    job_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Get sync job by ID."""
    tenant = _tenant_context(request, db, organization_id)
    return _job_dict(
        SyncService(db).get_sync_job(tenant.organization_id, tenant.user_id, connection_id, job_id)
    )


@router.patch(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/jobs/{job_id}",
    response_model=dict[str, Any],
)
def update_sync_job(
    organization_id: UUID,
    connection_id: UUID,
    job_id: UUID,
    request: Request,
    job_data: SyncJobUpdateRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Update sync job configuration."""
    tenant = _tenant_context(request, db, organization_id)
    job = SyncService(db).update_sync_job(
        tenant.organization_id,
        tenant.user_id,
        connection_id,
        job_id,
        **job_data.model_dump(exclude_unset=True),
    )
    return _job_dict(job)


@router.delete(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/jobs/{job_id}",
    status_code=204,
)
def delete_sync_job(
    organization_id: UUID,
    connection_id: UUID,
    job_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> None:
    """Delete a sync job."""
    tenant = _tenant_context(request, db, organization_id)
    SyncService(db).delete_sync_job(tenant.organization_id, tenant.user_id, connection_id, job_id)


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/trigger",
    response_model=dict[str, Any],
)
def trigger_sync(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    trigger_data: TriggerSyncRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Manually trigger a synchronization."""
    tenant = _tenant_context(request, db, organization_id)
    execution = SyncService(db).trigger_sync(
        tenant.organization_id,
        tenant.user_id,
        connection_id,
        job_id=trigger_data.job_id,
        job_type=trigger_data.job_type,
        resource_types=trigger_data.resource_types,
    )
    return _execution_dict(execution)


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/executions",
    response_model=list[dict[str, Any]],
)
def list_sync_executions(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    job_id: UUID | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """List sync executions for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    return [
        _execution_dict(item)
        for item in SyncService(db).list_sync_executions(
            tenant.organization_id, tenant.user_id, connection_id, job_id, status, limit, offset
        )
    ]


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/executions/{execution_id}",
    response_model=dict[str, Any],
)
def get_sync_execution(
    organization_id: UUID,
    connection_id: UUID,
    execution_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Get sync execution by ID."""
    tenant = _tenant_context(request, db, organization_id)
    return _execution_dict(
        SyncService(db).get_sync_execution(
            tenant.organization_id, tenant.user_id, connection_id, execution_id
        )
    )


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/executions/{execution_id}/complete",
    response_model=dict[str, Any],
)
def complete_sync_execution(
    organization_id: UUID,
    connection_id: UUID,
    execution_id: UUID,
    request: Request,
    complete_data: CompleteSyncRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Mark sync execution as complete (called by background worker)."""
    tenant = _tenant_context(request, db, organization_id)
    execution = SyncService(db).complete_sync_execution(
        tenant.organization_id,
        tenant.user_id,
        connection_id,
        execution_id,
        **complete_data.model_dump(),
    )
    return _execution_dict(execution)


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/status",
    response_model=dict[str, Any],
)
def get_sync_status(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Get synchronization status for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    return SyncService(db).get_sync_status(tenant.organization_id, tenant.user_id, connection_id)


# =============================================================================
# CHECKPOINTS
# =============================================================================


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/checkpoints",
    response_model=list[dict[str, Any]],
)
def list_checkpoints(
    organization_id: UUID,
    connection_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
) -> list[dict[str, Any]]:
    """List sync checkpoints for a connection."""
    tenant = _tenant_context(request, db, organization_id)
    SyncService(db).get_sync_status(tenant.organization_id, tenant.user_id, connection_id)
    return [
        {
            "id": item.id,
            "resource_type": item.resource_type,
            "checkpoint_type": item.checkpoint_type,
            "checkpoint_value": item.checkpoint_value,
            "records_processed": item.records_processed,
            "last_record_external_id": item.last_record_external_id,
            "last_record_timestamp": item.last_record_timestamp.isoformat()
            if item.last_record_timestamp
            else None,
            "is_complete": item.is_complete,
            "completed_at": item.completed_at.isoformat() if item.completed_at else None,
            "created_at": item.created_at.isoformat(),
            "updated_at": item.updated_at.isoformat(),
        }
        for item in db.query(SyncCheckpoint)
        .filter(SyncCheckpoint.connection_id == connection_id)
        .all()
    ]


@router.get(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/checkpoints/{resource_type}",
    response_model=dict[str, Any],
)
def get_checkpoint(
    organization_id: UUID,
    connection_id: UUID,
    resource_type: str,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Get sync checkpoint for a resource type."""
    tenant = _tenant_context(request, db, organization_id)
    item = SyncService(db).get_checkpoint(
        tenant.organization_id, tenant.user_id, connection_id, resource_type
    )
    if item is None:
        raise AppError(
            status=404,
            code="checkpoint_not_found",
            title="Checkpoint not found",
            detail="No checkpoint exists for this resource type",
        )
    return {
        "id": item.id,
        "resource_type": item.resource_type,
        "checkpoint_type": item.checkpoint_type,
        "checkpoint_value": item.checkpoint_value,
        "records_processed": item.records_processed,
        "last_record_external_id": item.last_record_external_id,
        "last_record_timestamp": item.last_record_timestamp.isoformat()
        if item.last_record_timestamp
        else None,
        "is_complete": item.is_complete,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


@router.post(
    "/{organization_id}/integrationhub/connections/{connection_id}/sync/checkpoints/{resource_type}",
    response_model=dict[str, Any],
)
def update_checkpoint(
    organization_id: UUID,
    connection_id: UUID,
    resource_type: str,
    request: Request,
    checkpoint_data: CheckpointUpdateRequest,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Update sync checkpoint."""
    tenant = _tenant_context(request, db, organization_id)
    item = SyncService(db).update_checkpoint(
        tenant.organization_id,
        tenant.user_id,
        connection_id,
        resource_type,
        checkpoint_data.checkpoint_type,
        checkpoint_data.checkpoint_value,
        checkpoint_data.records_processed,
        checkpoint_data.last_record_external_id,
        datetime.fromisoformat(checkpoint_data.last_record_timestamp)
        if checkpoint_data.last_record_timestamp
        else None,
        checkpoint_data.is_complete,
    )
    return {
        "id": item.id,
        "resource_type": item.resource_type,
        "checkpoint_type": item.checkpoint_type,
        "checkpoint_value": item.checkpoint_value,
        "records_processed": item.records_processed,
        "last_record_external_id": item.last_record_external_id,
        "last_record_timestamp": item.last_record_timestamp.isoformat()
        if item.last_record_timestamp
        else None,
        "is_complete": item.is_complete,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }
