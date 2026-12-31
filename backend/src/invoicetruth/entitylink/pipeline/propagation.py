"""EntityLink merge/split supplier reference propagation across downstream modules."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import update
from sqlalchemy.orm import Session

from invoicetruth.deliveryproof.domain.models import Shipment
from invoicetruth.purchaseverify.domain.models import PurchaseInvoice, PurchaseOrder


def propagate_supplier_merge(
    db: Session,
    *,
    organization_id: UUID,
    source_entity_id: UUID,
    target_entity_id: UUID,
    target_legal_name: str,
) -> dict[str, int]:
    """Atomically re-point tenant-scoped downstream references after an entity merge.

    Caller owns transaction commit/rollback so merge history and downstream updates
    commit together.
    """
    if source_entity_id == target_entity_id:
        return {"purchase_orders": 0, "purchase_invoices": 0, "shipments": 0}

    po_result = db.execute(
        update(PurchaseOrder)
        .where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.supplier_id == source_entity_id,
        )
        .values(supplier_id=target_entity_id)
    )
    inv_result = db.execute(
        update(PurchaseInvoice)
        .where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.supplier_id == source_entity_id,
        )
        .values(supplier_id=target_entity_id, supplier_name=target_legal_name)
    )
    shp_result = db.execute(
        update(Shipment)
        .where(
            Shipment.organization_id == organization_id,
            Shipment.supplier_entity_id == source_entity_id,
        )
        .values(supplier_entity_id=target_entity_id)
    )
    db.flush()
    return {
        "purchase_orders": int(po_result.rowcount or 0),
        "purchase_invoices": int(inv_result.rowcount or 0),
        "shipments": int(shp_result.rowcount or 0),
    }
