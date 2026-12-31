"""Database-backed IntegrationHub sync worker.

Start with ``python -m invoicetruth.workers.integrationhub``. It uses the same
PostgreSQL database and configured provider adapters as the API; no paid queue
service is required.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import signal
import time
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from invoicetruth.core.config import get_settings
from invoicetruth.core.logging import configure_logging, get_logger
from invoicetruth.db.session import configure_session, dispose_engine
from invoicetruth.integrationhub.domain.models import (
    ExternalResource,
    IntegrationConnection,
    IntegrationDefinition,
    IntegrationProvider,
    SyncExecution,
    SyncJob,
)
from invoicetruth.integrationhub.providers.registry import initialize_provider_registry
from invoicetruth.integrationhub.sdk.base import ProviderAdapter
from invoicetruth.integrationhub.sdk.registry import get_provider
from invoicetruth.integrationhub.service.credential_service import CredentialService

_shutdown = False


def _stop(_signum: int, _frame: object) -> None:
    global _shutdown
    _shutdown = True


async def _sync_resources(
    session: Session,
    adapter: ProviderAdapter,
    connection_id,
    resource_types: list[str],
    *,
    full: bool,
    date_from,
    timeout_seconds: int,
) -> tuple[int, int, int]:
    allowed = set(adapter.capability.supported_resources)
    unsupported = [kind for kind in resource_types if kind not in allowed]
    if unsupported:
        raise ValueError(
            "Provider does not support requested resource types: " + ", ".join(unsupported)
        )
    created = updated = skipped = 0

    async def retrieve_and_store() -> None:
        nonlocal created, updated, skipped
        for resource_type in resource_types:
            cursor = None
            for _page in range(100):
                result = await adapter.list_resources(
                    connection_id,
                    resource_type,
                    cursor=cursor,
                    limit=100,
                    date_from=None if full else date_from,
                )
                for payload in result.resources:
                    external_id = next(
                        (
                            payload.get(key)
                            for key in (
                                "id",
                                "external_id",
                                "transaction_id",
                                "account_id",
                                "customer_id",
                                "invoice_id",
                                "payment_id",
                                "refund_id",
                                "payout_id",
                                "dispute_id",
                            )
                            if payload.get(key)
                        ),
                        None,
                    )
                    if not external_id:
                        skipped += 1
                        continue
                    normalized = json.loads(json.dumps(payload, sort_keys=True, default=str))
                    digest = hashlib.sha256(
                        json.dumps(normalized, sort_keys=True).encode()
                    ).hexdigest()
                    record = session.scalar(
                        select(ExternalResource).where(
                            ExternalResource.connection_id == connection_id,
                            ExternalResource.resource_type == resource_type,
                            ExternalResource.external_id == str(external_id),
                        )
                    )
                    if record is None:
                        record = ExternalResource(
                            connection_id=connection_id,
                            resource_type=resource_type,
                            external_id=str(external_id),
                            status="active",
                            selected_for_sync=True,
                        )
                        session.add(record)
                        created += 1
                    elif record.sync_hash == digest:
                        skipped += 1
                        continue
                    else:
                        updated += 1
                    record.display_name = str(
                        payload.get("name") or payload.get("description") or external_id
                    )[:512]
                    record.external_parent_id = (
                        str(payload.get("parent_id")) if payload.get("parent_id") else None
                    )
                    record.resource_metadata = normalized
                    record.sync_hash = digest
                    record.last_synced_at = datetime.now(UTC)
                if not result.has_more or not result.next_cursor or result.next_cursor == cursor:
                    break
                cursor = result.next_cursor

    await asyncio.wait_for(retrieve_and_store(), timeout=max(1, timeout_seconds))
    session.flush()
    return created, updated, skipped


async def _sync_and_close(
    session: Session,
    adapter: ProviderAdapter,
    connection_id,
    resource_types: list[str],
    *,
    full: bool,
    date_from,
    timeout_seconds: int,
) -> tuple[int, int, int]:
    try:
        return await _sync_resources(
            session,
            adapter,
            connection_id,
            resource_types,
            full=full,
            date_from=date_from,
            timeout_seconds=timeout_seconds,
        )
    finally:
        close = getattr(adapter, "close", None)
        if close:
            await close()


def process_one(factory: sessionmaker[Session]) -> bool:
    session = factory()
    try:
        execution = session.scalar(
            select(SyncExecution)
            .where(SyncExecution.status == "pending")
            .order_by(SyncExecution.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if execution is None:
            session.rollback()
            return False
        connection = session.get(IntegrationConnection, execution.connection_id)
        job = session.get(SyncJob, execution.job_id) if execution.job_id else None
        execution.status = "running"
        execution.started_at = datetime.now(UTC)
        execution.current_resource_type = (
            execution.resource_types or (job.resource_types if job else []) or [None]
        )[0]
        if connection:
            connection.status = "synchronizing"
            connection.status_reason = "Provider synchronization is running"
        session.commit()

        if connection is None:
            raise RuntimeError("The connection for this sync run no longer exists.")
        definition = session.get(IntegrationDefinition, connection.definition_id)
        provider_record = (
            session.get(IntegrationProvider, definition.provider_id) if definition else None
        )
        if provider_record is None:
            raise RuntimeError("The provider definition is missing.")
        adapter = get_provider(provider_record.name)
        if adapter is None:
            raise RuntimeError(
                f"Provider '{provider_record.display_name}' is "
                f"not enabled. Configure its free sandbox/test "
                f"credentials and restart the API and worker."
            )
        credentials = CredentialService(session).get_connection_credentials(connection.id)
        if credentials:
            if credentials["type"] == "api_key" and hasattr(adapter, "set_connection_api_key"):
                adapter.set_connection_api_key(connection.id, credentials["api_key"])
            elif credentials["type"] == "oauth2_tokens":
                if provider_record.name == "plaid" and hasattr(adapter, "set_access_token"):
                    adapter.set_access_token(connection.id, credentials["access_token"])
                elif hasattr(adapter, "set_connection_tokens"):
                    adapter.set_connection_tokens(
                        connection.id, credentials, connection.provider_metadata or {}
                    )
        resource_types = execution.resource_types or (job.resource_types if job else []) or []
        if not resource_types:
            raise RuntimeError("This sync run has no resource types configured.")
        is_full = bool(job and job.job_type == "full")
        created, updated, skipped = asyncio.run(
            _sync_and_close(
                session,
                adapter,
                connection.id,
                resource_types,
                full=is_full,
                date_from=connection.last_sync_at,
                timeout_seconds=(job.timeout_minutes * 60 if job else 3600),
            )
        )
        _finish(session, execution.id, "completed", created, updated, skipped, 0, 0, None, None)
        return True
    except Exception as exc:
        session.rollback()
        current = (
            session.get(SyncExecution, execution.id)
            if "execution" in locals() and execution
            else None
        )
        if current is not None:
            # Keep provider response bodies and credential-bearing URLs out of persisted errors.
            safe_message = (
                f"Provider sync failed ({type(exc).__name__}). Check the worker log for details."
            )
            _finish(session, current.id, "failed", 0, 0, 0, 1, 1, type(exc).__name__, safe_message)
        get_logger().exception("integration_sync_failed", error_class=type(exc).__name__)
        return True
    finally:
        session.close()


def _finish(
    session: Session,
    execution_id,
    status: str,
    created: int,
    updated: int,
    skipped: int,
    failed: int,
    errors: int,
    error_class: str | None,
    error_message: str | None,
) -> None:
    execution = session.get(SyncExecution, execution_id)
    if execution is None:
        return
    now = datetime.now(UTC)
    execution.status = status
    execution.progress_percent = 100
    execution.completed_at = now
    execution.duration_seconds = (
        int((now - execution.started_at).total_seconds()) if execution.started_at else None
    )
    execution.records_created = created
    execution.records_updated = updated
    execution.records_skipped = skipped
    execution.records_failed = failed
    execution.error_count = errors
    execution.last_error_class = error_class
    execution.last_error_message = error_message
    connection = session.get(IntegrationConnection, execution.connection_id)
    if connection:
        connection.status = "connected"
        connection.status_reason = (
            "Synchronization completed"
            if status == "completed"
            else "Synchronization finished with errors"
        )
        connection.status_updated_at = now
        connection.last_sync_at = now
        connection.last_sync_status = status
        connection.last_sync_record_count = created + updated
        connection.consecutive_failures = (
            0 if status == "completed" else connection.consecutive_failures + 1
        )
        if status != "completed":
            connection.last_error_at = now
            connection.last_error_class = error_class
            connection.last_error_message = error_message
    if execution.job_id:
        job = session.get(SyncJob, execution.job_id)
        if job:
            job.last_executed_at = now
            job.next_execution_at = (
                now
                + __import__("datetime").timedelta(
                    minutes=connection.sync_interval_minutes if connection else 60
                )
                if job.enabled
                else None
            )
    session.commit()


def run_worker() -> None:
    settings = get_settings()
    configure_logging(
        settings.service_name,
        settings.service_version,
        settings.environment.value,
        settings.log_level,
    )
    factory = configure_session(settings)
    initialize_provider_registry()
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    worker_id = f"integrationhub-{uuid4().hex[:8]}"
    logger = get_logger(worker_id=worker_id)
    logger.info("integration_worker_started")
    try:
        while not _shutdown:
            if not process_one(factory):
                time.sleep(settings.worker_poll_interval_seconds)
    finally:
        dispose_engine()
        logger.info("integration_worker_stopped")


if __name__ == "__main__":
    run_worker()
