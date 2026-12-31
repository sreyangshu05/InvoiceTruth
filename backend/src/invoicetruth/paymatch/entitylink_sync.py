"""Tenant-scoped EntityLink merge event handler for PayMatch reconciliation."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from invoicetruth.entitylink.pipeline.propagation import propagate_supplier_merge


def handle_entity_merge_event(
    db: Session,
    *,
    organization_id: UUID,
    source_entity_id: UUID,
    target_entity_id: UUID,
    target_legal_name: str,
) -> dict[str, int]:
    """Handle an EntityLink supplier merge event inside the active DB transaction."""
    if not target_legal_name.strip():
        raise ValueError("target_legal_name must not be empty")
    return propagate_supplier_merge(
        db,
        organization_id=organization_id,
        source_entity_id=source_entity_id,
        target_entity_id=target_entity_id,
        target_legal_name=target_legal_name.strip(),
    )
