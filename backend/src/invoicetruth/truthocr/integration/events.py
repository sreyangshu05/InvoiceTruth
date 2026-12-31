"""TruthOCR downstream module event contracts and durable outbox dispatch.

Defines versioned, tenant-scoped event contracts between TruthOCR and:
- EvidenceVault (provenance storage)
- WorkflowFlow (review orchestration)
- EntityLink (entity resolution)
- PurchaseVerify (purchase order matching)
- DeliveryProof (delivery verification)
- PayMatch (payment reconciliation)

Events are persisted atomically to the durable `jobs` + `outbox_messages`
tables via `invoicetruth.jobs.repository.enqueue_job` and processed by
tenant-scoped consumer handlers registered in `invoicetruth.jobs.handlers`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.db.models import Document, Job
from invoicetruth.identity.tenant_context import set_database_tenant_context
from invoicetruth.jobs.repository import enqueue_job

EVENT_SCHEMA_VERSION = "1"

# Canonical contract map: event_type -> target_module
DOWNSTREAM_EVENT_CONTRACTS: dict[str, str] = {
    "evidencevault.provenance_recorded": "evidencevault",
    "workflowflow.review_requested": "workflowflow",
    "workflowflow.review_completed": "workflowflow",
    "entitylink.entities_extracted": "entitylink",
    "purchaseverify.po_match_requested": "purchaseverify",
    "purchaseverify.po_match_completed": "purchaseverify",
    "deliveryproof.verification_requested": "deliveryproof",
    "paymatch.match_requested": "paymatch",
    "paymatch.match_completed": "paymatch",
}

DownstreamHandler = Callable[[dict[str, Any], Session], dict[str, Any] | None]

_CUSTOM_HANDLERS: dict[str, list[DownstreamHandler]] = {}


@dataclass(frozen=True)
class DownstreamOutboxReceipt:
    """Receipt returned after durably enqueuing a downstream event."""

    job_id: UUID
    event_type: str
    target_module: str
    organization_id: UUID
    document_id: UUID
    correlation_id: str
    schema_version: str = EVENT_SCHEMA_VERSION


def register_downstream_consumer(event_type: str, handler: DownstreamHandler) -> None:
    """Register an in-process consumer callback for a contract event type."""
    if event_type not in DOWNSTREAM_EVENT_CONTRACTS:
        raise ValueError(f"Unsupported downstream event type: {event_type!r}")
    _CUSTOM_HANDLERS.setdefault(event_type, []).append(handler)


def clear_downstream_consumers(event_type: str | None = None) -> None:
    """Remove registered downstream callbacks (used by tests)."""
    if event_type is None:
        _CUSTOM_HANDLERS.clear()
    else:
        _CUSTOM_HANDLERS.pop(event_type, None)


def publish_downstream_event(
    session: Session,
    *,
    event_type: str,
    organization_id: UUID,
    document_id: UUID,
    payload: dict[str, Any],
    correlation_id: str,
    idempotency_key: str,
) -> DownstreamOutboxReceipt:
    """Validate and enqueue a tenant-scoped downstream event in the outbox."""
    target_module = DOWNSTREAM_EVENT_CONTRACTS.get(event_type)
    if target_module is None:
        raise ValueError(f"Unsupported downstream event type: {event_type!r}")

    envelope_payload = {
        "schema_version": EVENT_SCHEMA_VERSION,
        "event_type": event_type,
        "target_module": target_module,
        "organization_id": str(organization_id),
        "document_id": str(document_id),
        "correlation_id": correlation_id,
        "data": payload,
    }
    job = enqueue_job(
        session,
        job_type=event_type,
        payload=envelope_payload,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
    )
    return DownstreamOutboxReceipt(
        job_id=job.id,
        event_type=event_type,
        target_module=target_module,
        organization_id=organization_id,
        document_id=document_id,
        correlation_id=correlation_id,
    )


def handle_downstream_event_job(job: Job, session: Session | None = None) -> dict[str, Any]:
    """Consume a queued TruthOCR downstream event with strict tenant verification."""
    if session is None:
        raise ValueError("Downstream event consumer requires an active database session")

    event_type = job.job_type
    target_module = DOWNSTREAM_EVENT_CONTRACTS.get(event_type)
    if target_module is None:
        raise ValueError(f"Unsupported downstream event type: {event_type!r}")

    organization_id = UUID(str(job.payload["organization_id"]))
    document_id = UUID(str(job.payload["document_id"]))

    set_database_tenant_context(session, organization_id)
    document = session.get(Document, document_id)
    if document is None or document.organization_id != organization_id:
        raise ValueError("Document tenant mismatch or unavailable for downstream event")

    handler_results: list[dict[str, Any]] = []
    for handler in _CUSTOM_HANDLERS.get(event_type, ()):
        outcome = handler(dict(job.payload), session)
        if isinstance(outcome, dict):
            handler_results.append(outcome)

    return {
        "status": "accepted",
        "schema_version": str(job.payload.get("schema_version", EVENT_SCHEMA_VERSION)),
        "event_type": event_type,
        "target_module": target_module,
        "organization_id": str(organization_id),
        "document_id": str(document_id),
        "correlation_id": str(job.payload.get("correlation_id", job.correlation_id)),
        "handlers_invoked": len(_CUSTOM_HANDLERS.get(event_type, ())),
        "handler_results": handler_results,
    }
