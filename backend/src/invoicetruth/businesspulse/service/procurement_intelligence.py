"""BusinessPulse Procurement & Supplier Intelligence Service.

P15-013 — Procurement Performance Analytics
P15-014 — Supplier Performance Intelligence
P15-015 — Supplier Concentration & Dependency Analysis
P15-016 — Purchase Price & Cost Trend Analytics
P15-017 — Procurement Cycle Time & Approval Efficiency

Procurement analytics using PurchaseVerify and DeliveryProof data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.deliveryproof.domain.models import (
    FulfilmentReconciliation,
    Shipment,
)
from invoicetruth.purchaseverify.domain.models import (
    GoodsReceipt,
    GoodsReceiptItem,
    POInvoiceMatch,
    PurchaseInvoice,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderRevision,
    PurchaseRequisition,
    VerificationDecision,
    VerificationFinding,
)


class ProcurementIntelligenceService:
    """Procurement and supplier analytics using verified InvoiceTruth data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-013 — PROCUREMENT PERFORMANCE ANALYTICS
    # =========================================================================

    def get_procurement_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get comprehensive procurement performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access procurement analytics",
            )

        # Purchase orders
        po_query = select(PurchaseOrder).where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
            PurchaseOrder.order_date >= period_start,
            PurchaseOrder.order_date <= period_end,
        )
        if currency:
            po_query = po_query.where(PurchaseOrder.currency == currency)
        pos = list(self._session.scalars(po_query).all())

        # Purchase invoices
        inv_query = select(PurchaseInvoice).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.is_deleted.is_(False),
            PurchaseInvoice.invoice_date >= period_start,
            PurchaseInvoice.invoice_date <= period_end,
        )
        if currency:
            inv_query = inv_query.where(PurchaseInvoice.currency == currency)
        invoices = list(self._session.scalars(inv_query).all())

        # PO-Invoice matches
        match_query = select(POInvoiceMatch).where(
            POInvoiceMatch.organization_id == organization_id,
            POInvoiceMatch.is_deleted.is_(False),
        )
        matches = list(self._session.scalars(match_query).all())

        # Verification findings
        findings_query = select(VerificationFinding).where(
            VerificationFinding.organization_id == organization_id,
            VerificationFinding.is_deleted.is_(False),
            VerificationFinding.detected_at >= period_start,
            VerificationFinding.detected_at <= period_end,
        )
        findings = list(self._session.scalars(findings_query).all())

        # Requisitions
        req_query = select(PurchaseRequisition).where(
            PurchaseRequisition.organization_id == organization_id,
            PurchaseRequisition.is_deleted.is_(False),
            PurchaseRequisition.requested_date >= period_start,
            PurchaseRequisition.requested_date <= period_end,
        )
        requisitions = list(self._session.scalars(req_query).all())

        # Calculate metrics
        po_count = len(pos)
        po_value = sum(po.total_amount for po in pos)
        inv_value = sum(inv.total_amount for inv in invoices)

        # PO status breakdown
        po_by_status = defaultdict(lambda: {"count": 0, "value": Decimal("0")})
        for po in pos:
            po_by_status[po.status]["count"] += 1
            po_by_status[po.status]["value"] += po.total_amount

        # Invoice status breakdown
        inv_by_status = defaultdict(lambda: {"count": 0, "value": Decimal("0")})
        for inv in invoices:
            inv_by_status[inv.status]["count"] += 1
            inv_by_status[inv.status]["value"] += inv.total_amount

        # Match results
        match_results = defaultdict(int)
        for m in matches:
            match_results[m.match_status] += 1

        # Verification findings by severity
        findings_by_severity = defaultdict(int)
        for f in findings:
            findings_by_severity[f.severity] += 1

        # Department distribution
        dept_distribution = defaultdict(lambda: {"po_count": 0, "po_value": Decimal("0")})
        for po in pos:
            if po.department:
                dept_distribution[po.department]["po_count"] += 1
                dept_distribution[po.department]["po_value"] += po.total_amount

        # Supplier distribution
        supplier_distribution = defaultdict(lambda: {"po_count": 0, "po_value": Decimal("0")})
        for po in pos:
            if po.supplier_entity_id:
                supplier_distribution[po.supplier_entity_id]["po_count"] += 1
                supplier_distribution[po.supplier_entity_id]["po_value"] += po.total_amount

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "po_count": po_count,
                "po_value": str(po_value),
                "invoice_value": str(inv_value),
                "requisition_count": len(requisitions),
                "avg_po_value": str(po_value / po_count) if po_count > 0 else "0",
                "match_rate": len([m for m in matches if m.match_status == "matched"])
                / len(matches)
                if matches
                else 0,
            },
            "po_by_status": {
                k: {"count": v["count"], "value": str(v["value"])} for k, v in po_by_status.items()
            },
            "invoice_by_status": {
                k: {"count": v["count"], "value": str(v["value"])} for k, v in inv_by_status.items()
            },
            "match_results": dict(match_results),
            "findings_by_severity": dict(findings_by_severity),
            "department_distribution": {
                k: {"po_count": v["po_count"], "po_value": str(v["po_value"])}
                for k, v in dept_distribution.items()
            },
            "supplier_distribution": {
                str(k): {"po_count": v["po_count"], "po_value": str(v["po_value"])}
                for k, v in supplier_distribution.items()
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_procurement_discrepancies(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get procurement discrepancies and verification findings."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access procurement discrepancies",
            )

        findings_query = select(VerificationFinding).where(
            VerificationFinding.organization_id == organization_id,
            VerificationFinding.is_deleted.is_(False),
            VerificationFinding.detected_at >= period_start,
            VerificationFinding.detected_at <= period_end,
        )
        findings = list(self._session.scalars(findings_query).all())

        # Get related PO/Invoice details
        po_ids = set(f.purchase_order_id for f in findings if f.purchase_order_id)
        inv_ids = set(f.purchase_invoice_id for f in findings if f.purchase_invoice_id)

        pos = {}
        if po_ids:
            for po in self._session.scalars(
                select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
            ):
                pos[po.id] = po

        invoices = {}
        if inv_ids:
            for inv in self._session.scalars(
                select(PurchaseInvoice).where(PurchaseInvoice.id.in_(inv_ids))
            ):
                invoices[inv.id] = inv

        # Group by finding type
        by_type = defaultdict(list)
        for f in findings:
            by_type[f.finding_type].append(f)

        # Decisions
        decision_query = select(VerificationDecision).where(
            VerificationDecision.organization_id == organization_id,
            VerificationDecision.is_deleted.is_(False),
            VerificationDecision.decided_at >= period_start,
            VerificationDecision.decided_at <= period_end,
        )
        decisions = list(self._session.scalars(decision_query).all())

        decision_outcomes = defaultdict(int)
        for d in decisions:
            decision_outcomes[d.decision] += 1

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_findings": len(findings),
            "by_type": {k: len(v) for k, v in by_type.items()},
            "decision_outcomes": dict(decision_outcomes),
            "findings": [
                {
                    "finding_id": str(f.id),
                    "type": f.finding_type,
                    "severity": f.severity,
                    "description": f.description,
                    "amount_variance": str(f.amount_variance) if f.amount_variance else None,
                    "quantity_variance": str(f.quantity_variance) if f.quantity_variance else None,
                    "po_number": pos.get(f.purchase_order_id).po_number
                    if f.purchase_order_id and f.purchase_order_id in pos
                    else None,
                    "invoice_number": invoices.get(f.purchase_invoice_id).invoice_number
                    if f.purchase_invoice_id and f.purchase_invoice_id in invoices
                    else None,
                    "detected_at": f.detected_at.isoformat(),
                }
                for f in findings
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-014 — SUPPLIER PERFORMANCE INTELLIGENCE
    # =========================================================================

    def get_supplier_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get supplier performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier performance",
            )

        # Base PO query for period
        po_query = select(PurchaseOrder).where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
            PurchaseOrder.order_date >= period_start,
            PurchaseOrder.order_date <= period_end,
        )
        if currency:
            po_query = po_query.where(PurchaseOrder.currency == currency)
        if supplier_entity_id:
            po_query = po_query.where(PurchaseOrder.supplier_entity_id == supplier_entity_id)

        pos = list(self._session.scalars(po_query).all())

        # Invoice query
        inv_query = select(PurchaseInvoice).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.is_deleted.is_(False),
            PurchaseInvoice.invoice_date >= period_start,
            PurchaseInvoice.invoice_date <= period_end,
        )
        if currency:
            inv_query = inv_query.where(PurchaseInvoice.currency == currency)
        if supplier_entity_id:
            inv_query = inv_query.where(PurchaseInvoice.supplier_entity_id == supplier_entity_id)

        invoices = list(self._session.scalars(inv_query).all())

        # Shipment/Delivery query
        shipment_query = select(Shipment).where(
            Shipment.organization_id == organization_id,
            Shipment.is_deleted.is_(False),
            Shipment.dispatch_date >= period_start,
            Shipment.dispatch_date <= period_end,
        )
        if supplier_entity_id:
            shipment_query = shipment_query.where(Shipment.supplier_entity_id == supplier_entity_id)

        shipments = list(self._session.scalars(shipment_query).all())

        # Fulfilment reconciliations (replaces goods receipts)
        reconciliation_query = select(FulfilmentReconciliation).where(
            FulfilmentReconciliation.organization_id == organization_id,
            FulfilmentReconciliation.created_at >= period_start,
            FulfilmentReconciliation.created_at <= period_end,
        )
        if supplier_entity_id:
            # Join through purchase order
            reconciliation_query = reconciliation_query.join(
                PurchaseOrder, FulfilmentReconciliation.purchase_order_id == PurchaseOrder.id
            ).where(PurchaseOrder.supplier_entity_id == supplier_entity_id)

        reconciliations = list(self._session.scalars(reconciliation_query).all())

        # Group by supplier
        supplier_performance = defaultdict(
            lambda: {
                "entity_id": None,
                "po_count": 0,
                "po_value": Decimal("0"),
                "invoice_count": 0,
                "invoice_value": Decimal("0"),
                "shipment_count": 0,
                "total_shipped_qty": Decimal("0"),
                "receipt_count": 0,
                "total_received_qty": Decimal("0"),
                "accepted_qty": Decimal("0"),
                "rejected_qty": Decimal("0"),
                "on_time_deliveries": 0,
                "late_deliveries": 0,
                "discrepancy_count": 0,
            }
        )

        for po in pos:
            sid = po.supplier_entity_id
            if not sid:
                continue
            perf = supplier_performance[sid]
            perf["entity_id"] = str(sid)
            perf["po_count"] += 1
            perf["po_value"] += po.total_amount

        for inv in invoices:
            sid = inv.supplier_entity_id
            if not sid:
                continue
            perf = supplier_performance[sid]
            perf["entity_id"] = str(sid)
            perf["invoice_count"] += 1
            perf["invoice_value"] += inv.total_amount

        for shipment in shipments:
            sid = shipment.supplier_entity_id
            if not sid:
                continue
            perf = supplier_performance[sid]
            perf["entity_id"] = str(sid)
            perf["shipment_count"] += 1
            perf["total_shipped_qty"] += shipment.total_shipped_quantity

        for recon in reconciliations:
            # Get supplier via purchase order
            po = self._session.get(PurchaseOrder, recon.purchase_order_id)
            if not po or not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            perf = supplier_performance[sid]
            perf["entity_id"] = str(sid)
            perf["receipt_count"] += 1
            perf["total_received_qty"] += recon.quantity_received
            perf["accepted_qty"] += recon.quantity_accepted
            perf["rejected_qty"] += recon.quantity_rejected

            # On-time delivery - check if received by expected date
            po = self._session.get(PurchaseOrder, recon.purchase_order_id)
            if po and po.expected_delivery_date and recon.updated_at:
                if recon.updated_at.date() <= po.expected_delivery_date:
                    perf["on_time_deliveries"] += 1
                else:
                    perf["late_deliveries"] += 1

        # Convert to list and calculate derived metrics
        results = []
        for _, perf in supplier_performance.items():
            if perf["entity_id"] is None:
                continue

            # On-time delivery rate
            total_deliveries = perf["on_time_deliveries"] + perf["late_deliveries"]
            on_time_rate = (
                perf["on_time_deliveries"] / total_deliveries if total_deliveries > 0 else None
            )

            # Fill rate
            fill_rate = None
            if perf["total_shipped_qty"] > 0:
                fill_rate = float(perf["accepted_qty"] / perf["total_shipped_qty"])

            # Rejection rate
            rejection_rate = None
            total_received = perf["accepted_qty"] + perf["rejected_qty"]
            if total_received > 0:
                rejection_rate = float(perf["rejected_qty"] / total_received)

            results.append(
                {
                    "supplier_entity_id": perf["entity_id"],
                    "po_count": perf["po_count"],
                    "po_value": str(perf["po_value"]),
                    "invoice_count": perf["invoice_count"],
                    "invoice_value": str(perf["invoice_value"]),
                    "shipment_count": perf["shipment_count"],
                    "total_shipped_qty": str(perf["total_shipped_qty"]),
                    "receipt_count": perf["receipt_count"],
                    "total_received_qty": str(perf["total_received_qty"]),
                    "accepted_qty": str(perf["accepted_qty"]),
                    "rejected_qty": str(perf["rejected_qty"]),
                    "on_time_delivery_rate": on_time_rate,
                    "fill_rate": fill_rate,
                    "rejection_rate": rejection_rate,
                    "on_time_deliveries": perf["on_time_deliveries"],
                    "late_deliveries": perf["late_deliveries"],
                }
            )

        # Sort by PO value descending
        results.sort(key=lambda x: Decimal(x["po_value"]), reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "supplier_count": len(results),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_delivery_reliability(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier delivery performance."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access delivery reliability",
            )

        shipments = list(
            self._session.scalars(
                select(Shipment).where(
                    Shipment.organization_id == organization_id,
                    Shipment.is_deleted.is_(False),
                    Shipment.dispatch_date >= period_start,
                    Shipment.dispatch_date <= period_end,
                )
            )
        )

        if supplier_entity_id:
            shipments = [s for s in shipments if s.supplier_entity_id == supplier_entity_id]

        purchase_order_ids = {shipment.purchase_order_id for shipment in shipments}
        goods_receipts = (
            list(
                self._session.scalars(
                    select(GoodsReceipt).where(
                        GoodsReceipt.organization_id == organization_id,
                        GoodsReceipt.purchase_order_id.in_(purchase_order_ids),
                        GoodsReceipt.is_deleted.is_(False),
                        GoodsReceipt.gr_date >= period_start,
                        GoodsReceipt.gr_date <= period_end,
                    )
                )
            )
            if purchase_order_ids
            else []
        )
        receipt_ids = {receipt.id for receipt in goods_receipts}
        receipt_items = (
            list(
                self._session.scalars(
                    select(GoodsReceiptItem).where(
                        GoodsReceiptItem.goods_receipt_id.in_(receipt_ids)
                    )
                )
            )
            if receipt_ids
            else []
        )
        rejected_by_receipt: dict[UUID, Decimal] = defaultdict(Decimal)
        for item in receipt_items:
            rejected_by_receipt[item.goods_receipt_id] += item.quantity_rejected

        receipts_by_order: dict[UUID, list[SimpleNamespace]] = defaultdict(list)
        for receipt in goods_receipts:
            receipts_by_order[receipt.purchase_order_id].append(
                SimpleNamespace(
                    receipt_date=receipt.gr_date.date(),
                    total_received_quantity=receipt.total_quantity_received,
                    total_rejected_quantity=rejected_by_receipt[receipt.id],
                )
            )
        shipment_receipts = {
            shipment.id: receipts_by_order.get(shipment.purchase_order_id, [])
            for shipment in shipments
        }

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        # Match reconciliations to shipments
        shipment_recon = defaultdict(list)
        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if po:
                # Find shipments for this PO
                shipments_for_po = self._session.scalars(
                    select(Shipment).where(Shipment.purchase_order_id == po.id)
                ).all()
                for s in shipments_for_po:
                    shipment_recon[s.id].append(r)

        # Group by supplier
        supplier_delivery = defaultdict(
            lambda: {
                "total_shipments": 0,
                "on_time": 0,
                "late": 0,
                "partial": 0,
                "rejected": 0,
                "avg_delay_days": [],
            }
        )

        for s in shipments:
            sid = s.supplier_entity_id
            if not sid:
                continue
            perf = supplier_delivery[sid]
            perf["total_shipments"] += 1

            expected = s.expected_delivery_date
            shipment_receipts_list = shipment_receipts.get(s.id, [])

            if not shipment_receipts_list:
                # Not yet received
                if expected and date.today() > expected:
                    perf["late"] += 1
                continue

            # Check first receipt date
            first_receipt = min(shipment_receipts_list, key=lambda r: r.receipt_date)
            if expected:
                delay = (first_receipt.receipt_date - expected).days
                perf["avg_delay_days"].append(delay)
                if delay <= 0:
                    perf["on_time"] += 1
                else:
                    perf["late"] += 1
            else:
                perf["on_time"] += 1

            # Check for partial/rejected
            total_received = sum(r.total_received_quantity for r in shipment_receipts_list)
            total_rejected = sum(r.total_rejected_quantity for r in shipment_receipts_list)
            if total_rejected > 0:
                perf["rejected"] += 1
            if s.total_shipped_quantity > 0 and total_received < s.total_shipped_quantity:
                perf["partial"] += 1

        results = []
        for sid, perf in supplier_delivery.items():
            avg_delay = (
                sum(perf["avg_delay_days"]) / len(perf["avg_delay_days"])
                if perf["avg_delay_days"]
                else 0
            )
            (perf["on_time"] / perf["total_shipments"] if perf["total_shipments"] > 0 else 0)

            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "total_shipments": perf["total_shipments"],
                    "on_time_deliveries": perf["on_time"],
                    "late_deliveries": perf["late"],
                    "partial_deliveries": perf["partial"],
                    "rejected_deliveries": perf["rejected"],
                    "on_time_rate": perf["on_time"] / perf["total_shipments"]
                    if perf["total_shipments"] > 0
                    else 0,
                    "avg_delay_days": round(avg_delay, 1),
                }
            )

        results.sort(key=lambda x: x["on_time_rate"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_discrepancy_frequency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get supplier invoice discrepancy frequency."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier discrepancies",
            )

        findings_query = select(VerificationFinding).where(
            VerificationFinding.organization_id == organization_id,
            VerificationFinding.is_deleted.is_(False),
            VerificationFinding.detected_at >= period_start,
            VerificationFinding.detected_at <= period_end,
        )
        findings = list(self._session.scalars(findings_query).all())

        # Get supplier for each finding
        supplier_discrepancies = defaultdict(
            lambda: {"count": 0, "by_type": defaultdict(int), "total_variance": Decimal("0")}
        )

        for f in findings:
            po = (
                self._session.get(PurchaseOrder, f.purchase_order_id)
                if f.purchase_order_id
                else None
            )
            if not po:
                continue
            if supplier_entity_id and po.supplier_entity_id != supplier_entity_id:
                continue

            sid = po.supplier_entity_id
            if not sid:
                continue

            perf = supplier_discrepancies[sid]
            perf["count"] += 1
            perf["by_type"][f.finding_type] += 1
            if f.amount_variance:
                perf["total_variance"] += abs(f.amount_variance)

        results = []
        for sid, perf in supplier_discrepancies.items():
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "discrepancy_count": perf["count"],
                    "by_type": dict(perf["by_type"]),
                    "total_variance_amount": str(perf["total_variance"]),
                }
            )

        results.sort(key=lambda x: x["discrepancy_count"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_credit_frequency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get supplier credit note frequency."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access credit notes",
            )

        # Credit notes are invoices with negative amounts or specific status
        invoices = list(
            self._session.scalars(
                select(PurchaseInvoice).where(
                    PurchaseInvoice.organization_id == organization_id,
                    PurchaseInvoice.is_deleted.is_(False),
                    PurchaseInvoice.invoice_date >= period_start,
                    PurchaseInvoice.invoice_date <= period_end,
                    PurchaseInvoice.total_amount < 0,
                )
            )
        )

        if supplier_entity_id:
            invoices = [inv for inv in invoices if inv.supplier_entity_id == supplier_entity_id]

        by_supplier = defaultdict(lambda: {"count": 0, "total_amount": Decimal("0")})
        for inv in invoices:
            if not inv.supplier_entity_id:
                continue
            sid = inv.supplier_entity_id
            by_supplier[sid]["count"] += 1
            by_supplier[sid]["total_amount"] += abs(inv.total_amount)

        results = []
        for sid, perf in by_supplier.items():
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "credit_note_count": perf["count"],
                    "total_credit_amount": str(perf["total_amount"]),
                }
            )

        results.sort(key=lambda x: x["count"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-015 — SUPPLIER CONCENTRATION & DEPENDENCY ANALYSIS
    # =========================================================================

    def get_supplier_concentration(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier spend concentration and dependency."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access concentration analysis",
            )

        # Get all POs in period
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]

        # Group by supplier
        supplier_spend = defaultdict(Decimal)
        for po in pos:
            if po.supplier_entity_id:
                supplier_spend[po.supplier_entity_id] += po.total_amount

        # Sort by spend
        sorted_suppliers = sorted(supplier_spend.items(), key=lambda x: x[1], reverse=True)

        total_spend = sum(supplier_spend.values())
        supplier_count = len(supplier_spend)

        # Calculate concentration metrics
        results = []
        cumulative = Decimal("0")
        for i, (sid, spend) in enumerate(sorted_suppliers):
            share = spend / total_spend if total_spend > 0 else Decimal("0")
            cumulative += spend
            cumulative_share = cumulative / total_spend if total_spend > 0 else Decimal("0")

            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "spend": str(spend),
                    "share_pct": str(round(share * 100, 2)),
                    "cumulative_share_pct": str(round(cumulative_share * 100, 2)),
                    "rank": i + 1,
                }
            )

        # Herfindahl-Hirschman Index (HHI)
        hhi = (
            sum((spend / total_spend) ** 2 for spend in supplier_spend.values())
            if total_spend > 0
            else Decimal("0")
        )
        hhi_scaled = hhi * 10000  # Scale to 0-10000

        # Concentration ratios
        top5_share = (
            sum(spend for _, spend in sorted_suppliers[:5]) / total_spend
            if total_spend > 0
            else Decimal("0")
        )
        top10_share = (
            sum(spend for _, spend in sorted_suppliers[:10]) / total_spend
            if total_spend > 0
            else Decimal("0")
        )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_spend": str(total_spend),
            "supplier_count": supplier_count,
            "hhi": str(round(hhi_scaled, 2)),
            "hhi_interpretation": self._interpret_hhi(hhi_scaled),
            "top5_share_pct": str(round(top5_share * 100, 2)),
            "top10_share_pct": str(round(top10_share * 100, 2)),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_dependency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier dependency risk."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access dependency analysis",
            )

        # Get all POs in period
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]

        # Get invoices for payment data
        invoices = list(
            self._session.scalars(
                select(PurchaseInvoice).where(
                    PurchaseInvoice.organization_id == organization_id,
                    PurchaseInvoice.is_deleted.is_(False),
                    PurchaseInvoice.invoice_date >= period_start,
                    PurchaseInvoice.invoice_date <= period_end,
                )
            )
        )

        if currency:
            invoices = [inv for inv in invoices if inv.currency == currency]

        # Group by supplier
        supplier_data = defaultdict(
            lambda: {
                "po_count": 0,
                "po_value": Decimal("0"),
                "invoice_count": 0,
                "invoice_value": Decimal("0"),
                "categories": set(),
            }
        )

        for po in pos:
            if not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            d = supplier_data[sid]
            d["po_count"] += 1
            d["po_value"] += po.total_amount
            # Would need category from PO items

        for inv in invoices:
            if not inv.supplier_entity_id:
                continue
            sid = inv.supplier_entity_id
            d = supplier_data[sid]
            d["invoice_count"] += 1
            d["invoice_value"] += inv.total_amount

        # Calculate dependency metrics
        total_po_value = sum(d["po_value"] for d in supplier_data.values())
        total_invoice_value = sum(d["invoice_value"] for d in supplier_data.values())

        results = []
        for sid, data in supplier_data.items():
            dependency_score = Decimal("0")
            if total_po_value > 0:
                dependency_score = data["po_value"] / total_po_value

            # Risk level
            if dependency_score >= Decimal("0.3"):
                risk = "high"
            elif dependency_score >= Decimal("0.15"):
                risk = "medium"
            elif dependency_score >= Decimal("0.05"):
                risk = "low"
            else:
                risk = "minimal"

            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "po_count": data["po_count"],
                    "po_value": str(data["po_value"]),
                    "invoice_count": data["invoice_count"],
                    "invoice_value": str(data["invoice_value"]),
                    "dependency_score": str(round(dependency_score, 4)),
                    "risk_level": risk,
                }
            )

        results.sort(key=lambda x: Decimal(x["dependency_score"]), reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_po_value": str(total_po_value),
            "total_invoice_value": str(total_invoice_value),
            "supplier_count": len(supplier_data),
            "high_dependency_count": len([r for r in results if r["risk_level"] == "high"]),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_category_concentration(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze procurement category concentration."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access category concentration",
            )

        # Get PO items for category data
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]

        # Get PO items
        po_ids = [p.id for p in pos]
        items = []
        if po_ids:
            items = list(
                self._session.scalars(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id.in_(po_ids),
                        PurchaseOrderItem.is_deleted.is_(False),
                    )
                )
            )

        # Group by category
        category_spend = defaultdict(Decimal)
        for item in items:
            if item.category:
                category_spend[item.category] += item.line_total

        total_spend = sum(category_spend.values())
        sorted_categories = sorted(category_spend.items(), key=lambda x: x[1], reverse=True)

        results = []
        for cat, spend in sorted_categories:
            share = spend / total_spend if total_spend > 0 else Decimal("0")
            results.append(
                {
                    "category": cat,
                    "spend": str(spend),
                    "share_pct": str(round(share * 100, 2)),
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_spend": str(total_spend),
            "category_count": len(category_spend),
            "categories": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-016 — PURCHASE PRICE & COST TREND ANALYTICS
    # =========================================================================

    def get_price_trends(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        product_id: UUID | None = None,
        category: str | None = None,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze purchase price trends."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access price trends",
            )

        # Get PO items with prices
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]
        if supplier_entity_id:
            pos = [p for p in pos if p.supplier_entity_id == supplier_entity_id]

        po_ids = [p.id for p in pos]
        items = []
        if po_ids:
            item_query = select(PurchaseOrderItem).where(
                PurchaseOrderItem.purchase_order_id.in_(po_ids),
                PurchaseOrderItem.is_deleted.is_(False),
            )
            if product_id:
                item_query = item_query.where(PurchaseOrderItem.product_id == product_id)
            if category:
                item_query = item_query.where(PurchaseOrderItem.category == category)
            items = list(self._session.scalars(item_query).all())

        # Group by product
        product_prices = defaultdict(list)
        for item in items:
            key = item.product_id or item.category or "unknown"
            product_prices[key].append(
                {
                    "date": item.purchase_order.order_date if item.purchase_order else None,
                    "unit_price": item.unit_price,
                    "quantity": item.quantity,
                    "supplier": item.purchase_order.supplier_entity_id
                    if item.purchase_order
                    else None,
                }
            )

        # Calculate trends per product
        results = []
        for product_key, prices in product_prices.items():
            prices.sort(key=lambda x: x["date"] or date.min)
            unit_prices = [Decimal(str(p["unit_price"])) for p in prices if p["unit_price"]]

            if len(unit_prices) < 2:
                continue

            # Simple trend calculation
            values = [float(p) for p in unit_prices]
            trend = self._calculate_trend(values)

            avg_price = sum(unit_prices) / len(unit_prices)
            min_price = min(unit_prices)
            max_price = max(unit_prices)

            results.append(
                {
                    "product_key": str(product_key),
                    "observation_count": len(prices),
                    "avg_unit_price": str(round(avg_price, 4)),
                    "min_price": str(min_price),
                    "max_price": str(max_price),
                    "trend_direction": trend["direction"],
                    "trend_slope": trend["slope"],
                }
            )

        results.sort(key=lambda x: abs(x["trend_slope"]), reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "product_count": len(results),
            "products": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_price_comparison(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        product_id: UUID,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Compare prices across suppliers for a product."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access price comparison",
            )

        # Get POs with the product
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]

        po_ids = [p.id for p in pos]
        items = []
        if po_ids:
            items = list(
                self._session.scalars(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id.in_(po_ids),
                        PurchaseOrderItem.is_deleted.is_(False),
                        PurchaseOrderItem.product_id == product_id,
                    )
                )
            )

        # Group by supplier
        supplier_prices = defaultdict(list)
        for item in items:
            if not item.purchase_order or not item.purchase_order.supplier_entity_id:
                continue
            sid = item.purchase_order.supplier_entity_id
            supplier_prices[sid].append(
                {
                    "unit_price": item.unit_price,
                    "quantity": item.quantity,
                    "date": item.purchase_order.order_date,
                }
            )

        results = []
        for sid, prices in supplier_prices.items():
            prices.sort(key=lambda x: x["date"] or date.min)
            unit_prices = [Decimal(str(p["unit_price"])) for p in prices]
            avg_price = sum(unit_prices) / len(unit_prices)
            min_price = min(unit_prices)
            max_price = max(unit_prices)
            total_qty = sum(p["quantity"] for p in prices)

            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "order_count": len(prices),
                    "total_quantity": str(total_qty),
                    "avg_unit_price": str(round(avg_price, 4)),
                    "min_price": str(min_price),
                    "max_price": str(max_price),
                }
            )

        results.sort(key=lambda x: Decimal(x["avg_unit_price"]))

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "product_id": str(product_id),
            "supplier_count": len(results),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_cost_trends_by_category(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze cost trends by procurement category."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access category cost trends",
            )

        # Get POs in period
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        if currency:
            pos = [p for p in pos if p.currency == currency]

        po_ids = [p.id for p in pos]
        items = []
        if po_ids:
            items = list(
                self._session.scalars(
                    select(PurchaseOrderItem).where(
                        PurchaseOrderItem.purchase_order_id.in_(po_ids),
                        PurchaseOrderItem.is_deleted.is_(False),
                    )
                )
            )

        # Group by category and month
        category_monthly = defaultdict(lambda: defaultdict(list))

        for item in items:
            cat = item.category or "uncategorized"
            po = item.purchase_order
            if not po:
                continue
            month_key = po.order_date.replace(day=1)
            category_monthly[cat][month_key].append(item.unit_price)

        # Calculate monthly averages per category
        results = []
        for cat, months in category_monthly.items():
            monthly_avg = []
            for month, prices in sorted(months.items()):
                avg = sum(Decimal(str(p)) for p in prices) / len(prices)
                monthly_avg.append(
                    {
                        "month": month.isoformat(),
                        "avg_price": str(round(avg, 4)),
                    }
                )

            # Trend
            values = [float(m["avg_price"]) for m in monthly_avg]
            trend = (
                self._calculate_trend(values)
                if len(values) >= 2
                else {"direction": "insufficient_data"}
            )

            results.append(
                {
                    "category": cat,
                    "monthly_averages": monthly_avg,
                    "trend": trend,
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "categories": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-017 — PROCUREMENT CYCLE TIME & APPROVAL EFFICIENCY
    # =========================================================================

    def get_procurement_cycle_times(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze procurement workflow cycle times."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access cycle time analytics",
            )

        # Requisition to PO approval
        requisitions = list(
            self._session.scalars(
                select(PurchaseRequisition).where(
                    PurchaseRequisition.organization_id == organization_id,
                    PurchaseRequisition.is_deleted.is_(False),
                    PurchaseRequisition.status.in_(["approved", "converted_to_po"]),
                    PurchaseRequisition.approved_at is not None,
                    PurchaseRequisition.requested_date >= period_start,
                    PurchaseRequisition.requested_date <= period_end,
                )
            )
        )

        req_to_approval = []
        for req in requisitions:
            if req.approved_at and req.requested_date:
                days = (req.approved_at.date() - req.requested_date).days
                req_to_approval.append(days)

        # PO creation to approval
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status.in_(["approved", "sent", "acknowledged"]),
                    PurchaseOrder.approved_at is not None,
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        po_approval = []
        for po in pos:
            if po.approved_at and po.order_date:
                days = (po.approved_at.date() - po.order_date).days
                po_approval.append(days)

        # Invoice verification time
        invoices = list(
            self._session.scalars(
                select(PurchaseInvoice).where(
                    PurchaseInvoice.organization_id == organization_id,
                    PurchaseInvoice.is_deleted.is_(False),
                    PurchaseInvoice.verification_completed_at is not None,
                    PurchaseInvoice.invoice_date >= period_start,
                    PurchaseInvoice.invoice_date <= period_end,
                )
            )
        )

        verification_time = []
        for inv in invoices:
            if inv.verification_completed_at and inv.invoice_date:
                days = (inv.verification_completed_at.date() - inv.invoice_date).days
                verification_time.append(days)

        # Fulfilment reconciliation to acceptance
        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.accepted_at is not None,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        receipt_to_accept = []
        for r in reconciliations:
            if r.accepted_at and r.created_at:
                days = (r.accepted_at.date() - r.created_at.date()).days
                receipt_to_accept.append(days)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "requisition_to_approval": {
                "count": len(req_to_approval),
                "avg_days": round(sum(req_to_approval) / len(req_to_approval), 1)
                if req_to_approval
                else 0,
                "median_days": sorted(req_to_approval)[len(req_to_approval) // 2]
                if req_to_approval
                else 0,
            },
            "po_approval": {
                "count": len(po_approval),
                "avg_days": round(sum(po_approval) / len(po_approval), 1) if po_approval else 0,
                "median_days": sorted(po_approval)[len(po_approval) // 2] if po_approval else 0,
            },
            "invoice_verification": {
                "count": len(verification_time),
                "avg_days": round(sum(verification_time) / len(verification_time), 1)
                if verification_time
                else 0,
                "median_days": sorted(verification_time)[len(verification_time) // 2]
                if verification_time
                else 0,
            },
            "receipt_to_acceptance": {
                "count": len(receipt_to_accept),
                "avg_days": round(sum(receipt_to_accept) / len(receipt_to_accept), 1)
                if receipt_to_accept
                else 0,
                "median_days": sorted(receipt_to_accept)[len(receipt_to_accept) // 2]
                if receipt_to_accept
                else 0,
            },
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_approval_efficiency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze approval efficiency and bottlenecks."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.procurement.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access approval efficiency",
            )

        # PO revisions as proxy for rework
        revisions = list(
            self._session.scalars(
                select(PurchaseOrderRevision).where(
                    PurchaseOrderRevision.organization_id == organization_id,
                    PurchaseOrderRevision.is_deleted.is_(False),
                    PurchaseOrderRevision.created_at >= period_start,
                    PurchaseOrderRevision.created_at <= period_end,
                )
            )
        )

        # Verification decisions
        decisions = list(
            self._session.scalars(
                select(VerificationDecision).where(
                    VerificationDecision.organization_id == organization_id,
                    VerificationDecision.is_deleted.is_(False),
                    VerificationDecision.decided_at >= period_start,
                    VerificationDecision.decided_at <= period_end,
                )
            )
        )

        # Approval outcomes
        approval_outcomes = defaultdict(int)
        for d in decisions:
            approval_outcomes[d.decision] += 1

        # Requisition outcomes
        req_outcomes = defaultdict(int)
        requisitions = list(
            self._session.scalars(
                select(PurchaseRequisition).where(
                    PurchaseRequisition.organization_id == organization_id,
                    PurchaseRequisition.is_deleted.is_(False),
                    PurchaseRequisition.requested_date >= period_start,
                    PurchaseRequisition.requested_date <= period_end,
                )
            )
        )
        for req in requisitions:
            req_outcomes[req.status] += 1

        # Revision rate
        pos_count = len(set(r.purchase_order_id for r in revisions))
        revision_rate = pos_count / max(
            1, len(set(r.purchase_order_id for r in revisions))
        )  # Simplified

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "approval_outcomes": dict(approval_outcomes),
            "requisition_outcomes": dict(req_outcomes),
            "revision_count": len(revisions),
            "revision_rate": revision_rate,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _calculate_trend(self, values: list[float]) -> dict[str, Any]:
        """Calculate simple trend from values."""
        if len(values) < 2:
            return {"direction": "insufficient_data", "slope": 0, "r_squared": 0}

        n = len(values)
        x = list(range(n))
        y = values

        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(x[i] * y[i] for i in range(n))
        sum_x2 = sum(x[i] ** 2 for i in range(n))

        slope = (
            (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x**2)
            if (n * sum_x2 - sum_x**2) != 0
            else 0
        )
        intercept = (sum_y - slope * sum_x) / n

        y_pred = [slope * xi + intercept for xi in x]
        ss_res = sum((y[i] - y_pred[i]) ** 2 for i in range(n))
        ss_tot = sum((yi - sum_y / n) ** 2 for yi in y)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

        direction = "increasing" if slope > 0.01 else "decreasing" if slope < -0.01 else "stable"

        return {
            "direction": direction,
            "slope": round(slope, 4),
            "intercept": round(intercept, 4),
            "r_squared": round(r_squared, 4),
        }

    def _interpret_hhi(self, hhi_scaled: Decimal) -> str:
        """Interpret HHI value."""
        if hhi_scaled < 1500:
            return "low_concentration"
        elif hhi_scaled < 2500:
            return "moderate_concentration"
        else:
            return "high_concentration"
