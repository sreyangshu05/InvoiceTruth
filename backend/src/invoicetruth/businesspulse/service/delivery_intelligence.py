"""BusinessPulse Delivery & Operational Intelligence Service.

P15-018 — Delivery & Fulfilment Performance Analytics
P15-019 — Supplier Delivery Reliability Analytics
P15-020 — Service Completion & Contractual Milestone Analytics
P15-021 — Operational Bottleneck & Process Efficiency Analytics

Delivery and operational analytics using DeliveryProof and PurchaseVerify data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.deliveryproof.domain.models import (
    AcceptanceRecord,
    DeliveryVerificationJob,
    FulfilmentReconciliation,
    ServiceAcceptance,
    ServiceAgreement,
    ServiceMilestone,
    ServiceWorkRecord,
    Shipment,
    ShipmentEvent,
)
from invoicetruth.purchaseverify.domain.models import (
    PurchaseOrder,
    PurchaseOrderItem,
)


class DeliveryIntelligenceService:
    """Delivery and operational analytics using verified InvoiceTruth data."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)

    # =========================================================================
    # P15-018 — DELIVERY & FULFILMENT PERFORMANCE ANALYTICS
    # =========================================================================

    def get_delivery_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get comprehensive delivery performance metrics."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.delivery.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access delivery analytics",
            )

        # Shipments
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

        # Fulfilment reconciliations (replaces goods receipts)
        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        # Acceptance records
        list(
            self._session.scalars(
                select(AcceptanceRecord).where(
                    AcceptanceRecord.organization_id == organization_id,
                    AcceptanceRecord.is_deleted.is_(False),
                    AcceptanceRecord.reviewed_at >= period_start,
                    AcceptanceRecord.reviewed_at <= period_end,
                )
            )
        )

        # Shipment events
        list(
            self._session.scalars(
                select(ShipmentEvent).where(
                    ShipmentEvent.organization_id == organization_id,
                    ShipmentEvent.is_deleted.is_(False),
                    ShipmentEvent.event_timestamp >= period_start,
                    ShipmentEvent.event_timestamp <= period_end,
                )
            )
        )

        # Calculate metrics
        total_shipments = len(shipments)
        total_shipped_qty = sum(s.total_shipped_quantity for s in shipments)
        sum(s.total_dispatched_quantity for s in shipments)

        # Fulfilment metrics
        total_ordered = sum(r.quantity_ordered for r in reconciliations)
        total_shipped = sum(r.quantity_shipped for r in reconciliations)
        total_received = sum(r.quantity_received for r in reconciliations)
        total_accepted = sum(r.quantity_accepted for r in reconciliations)
        total_rejected = sum(r.quantity_rejected for r in reconciliations)

        # On-time delivery
        on_time = sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and r.updated_at.date() <= r.expected_delivery_date
        )
        late = sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and r.updated_at.date() > r.expected_delivery_date
        )
        not_received = sum(
            1
            for r in reconciliations
            if r.expected_delivery_date
            and r.updated_at
            and date.today() > r.expected_delivery_date
            and r.quantity_received == 0
        )

        on_time_rate = on_time / (on_time + late) if (on_time + late) > 0 else 0

        # Fill rate
        fill_rate = float(total_received / total_shipped) if total_shipped > 0 else 0

        # Rejection rate
        total_inspected = total_accepted + total_rejected
        rejection_rate = float(total_rejected / total_inspected) if total_inspected > 0 else 0

        # Average delivery delay
        delays = []
        for r in reconciliations:
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                delays.append(delay)
        avg_delay = sum(delays) / len(delays) if delays else 0

        # Partial deliveries
        partial = sum(
            1
            for r in reconciliations
            if r.quantity_ordered > 0
            and r.quantity_received > 0
            and r.quantity_received < r.quantity_ordered
        )

        # Outstanding deliveries
        outstanding = sum(1 for r in reconciliations if r.quantity_received < r.quantity_ordered)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_shipments": total_shipments,
                "total_shipped_qty": str(total_shipped_qty),
                "total_ordered_qty": str(total_ordered),
                "total_shipped_qty_fulfilled": str(total_shipped),
                "total_received_qty": str(total_received),
                "total_accepted_qty": str(total_accepted),
                "total_rejected_qty": str(total_rejected),
                "fill_rate": round(fill_rate, 4),
                "rejection_rate": round(rejection_rate, 4),
                "on_time_rate": round(on_time_rate, 4),
                "avg_delay_days": round(avg_delay, 1),
            },
            "delivery_status": {
                "on_time": on_time,
                "late": late,
                "not_received": not_received,
                "partial": partial,
                "outstanding": outstanding,
            },
            "fill_rates": {
                "ordered_to_shipped": float(total_shipped / total_ordered)
                if total_ordered > 0
                else 0,
                "shipped_to_received": fill_rate,
                "received_to_accepted": float(total_accepted / total_received)
                if total_received > 0
                else 0,
            },
            "rejection_analysis": {
                "total_rejected": str(total_rejected),
                "rejection_rate": round(rejection_rate, 4),
            },
            "delivery_timing": {
                "avg_delay_days": round(avg_delay, 1),
                "on_time_deliveries": on_time,
                "late_deliveries": late,
                "on_time_rate": round(on_time_rate, 4),
            },
        }

    def get_fulfilment_reconciliation_summary(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get detailed fulfilment reconciliation summary."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.delivery.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access fulfilment reconciliation",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        # PO-level detail
        po_details = []
        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            po_item = self._session.get(PurchaseOrderItem, r.po_item_id)

            po_details.append(
                {
                    "po_id": str(r.purchase_order_id),
                    "po_number": po.po_number if po else None,
                    "item_description": po_item.description if po_item else None,
                    "quantity_ordered": str(r.quantity_ordered),
                    "quantity_shipped": str(r.quantity_shipped),
                    "quantity_received": str(r.quantity_received),
                    "quantity_accepted": str(r.quantity_accepted),
                    "quantity_rejected": str(r.quantity_rejected),
                    "shipped_pct": str(r.shipped_pct),
                    "received_pct": str(r.received_pct),
                    "accepted_pct": str(r.accepted_pct),
                    "fulfilment_pct": str(r.fulfilment_pct),
                    "expected_delivery_date": r.expected_delivery_date.isoformat()
                    if r.expected_delivery_date
                    else None,
                }
            )

        # Summary stats
        total_ordered = sum(r.quantity_ordered for r in reconciliations)
        total_fulfilled = sum(r.quantity_accepted for r in reconciliations)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_line_items": len(reconciliations),
            "total_ordered_qty": str(sum(r.quantity_ordered for r in reconciliations)),
            "total_fulfilled_qty": str(total_fulfilled),
            "overall_fulfilment_pct": float(total_fulfilled / total_ordered)
            if total_ordered > 0
            else 0,
            "line_items": po_details,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_partial_delivery_analysis(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze partial deliveries and shortfalls."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.delivery.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access partial delivery analysis",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        # Partial deliveries (received > 0 but < ordered)
        partials = [
            r
            for r in reconciliations
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered
        ]

        # Complete shortfalls (received = 0)
        shortfalls = [r for r in reconciliations if r.quantity_received == 0]

        # Over-shipments (received > ordered)
        excess = [r for r in reconciliations if r.quantity_excess > 0]

        # By supplier
        supplier_partials = defaultdict(lambda: {"count": 0, "shortfall_qty": Decimal("0")})
        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if po and po.supplier_entity_id:
                sid = po.supplier_entity_id
                supplier_partials[sid]["count"] += 1
                supplier_partials[sid]["shortfall_qty"] += r.quantity_ordered - r.quantity_received

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_line_items": len(reconciliations),
                "partial_deliveries": len(partials),
                "complete_shortfalls": len(shortfalls),
                "over_shipments": len(excess),
                "partial_rate": len(partials) / len(reconciliations) if reconciliations else 0,
            },
            "partial_deliveries": [
                {
                    "po_id": str(r.purchase_order_id),
                    "item_id": str(r.po_item_id),
                    "ordered": str(r.quantity_ordered),
                    "received": str(r.quantity_received),
                    "shortfall": str(r.quantity_ordered - r.quantity_received),
                    "fulfilment_pct": str(r.fulfilment_pct),
                }
                for r in partials
            ],
            "supplier_partials": [
                {
                    "supplier_entity_id": str(sid),
                    "partial_count": v["count"],
                    "total_shortfall_qty": str(v["shortfall_qty"]),
                }
                for sid, v in supplier_partials.items()
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-019 — SUPPLIER DELIVERY RELIABILITY ANALYTICS
    # =========================================================================

    def get_supplier_delivery_reliability(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier delivery performance and reliability."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access supplier delivery reliability",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        if supplier_entity_id:
            # Filter by supplier through PO
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        # Group by supplier
        supplier_reliability = defaultdict(
            lambda: {
                "total_line_items": 0,
                "on_time": 0,
                "late": 0,
                "partial": 0,
                "rejected": 0,
                "shortfalls": 0,
                "avg_fulfilment_pct": [],
                "delays": [],
            }
        )

        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if not po or not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            perf = supplier_reliability[sid]
            perf["total_line_items"] += 1

            # Fulfilment
            if r.fulfilment_pct:
                perf["avg_fulfilment_pct"].append(float(r.fulfilment_pct))

            # On-time
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                perf["delays"].append(delay)
                if delay <= 0:
                    perf["on_time"] += 1
                else:
                    perf["late"] += 1
            else:
                perf["on_time"] += 1

            # Partial
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered:
                perf["partial"] += 1

            # Rejected
            if r.quantity_rejected > 0:
                perf["rejected"] += 1

            # Shortfall
            if r.quantity_received == 0:
                perf["shortfalls"] += 1

        # Calculate metrics
        results = []
        for sid, perf in supplier_reliability.items():
            avg_fulfilment = (
                sum(perf["avg_fulfilment_pct"]) / len(perf["avg_fulfilment_pct"])
                if perf["avg_fulfilment_pct"]
                else 0
            )
            avg_delay = sum(perf["delays"]) / len(perf["delays"]) if perf["delays"] else 0
            on_time_rate = (
                perf["on_time"] / perf["total_line_items"] if perf["total_line_items"] > 0 else 0
            )
            partial_rate = (
                perf["partial"] / perf["total_line_items"] if perf["total_line_items"] > 0 else 0
            )
            rejection_rate = (
                perf["rejected"] / perf["total_line_items"] if perf["total_line_items"] > 0 else 0
            )

            # Risk score (0-100, lower is better)
            risk_score = ((1 - on_time_rate) * 40 + partial_rate * 30 + rejection_rate * 30) * 100

            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "total_line_items": perf["total_line_items"],
                    "on_time_rate": round(on_time_rate, 4),
                    "avg_fulfilment_pct": round(avg_fulfilment, 2),
                    "avg_delay_days": round(avg_delay, 1),
                    "partial_rate": round(partial_rate, 4),
                    "rejection_rate": round(rejection_rate, 4),
                    "risk_score": round(risk_score, 1),
                }
            )

        results.sort(key=lambda x: x["risk_score"])

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "supplier_count": len(results),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_on_time_delivery_rate(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get on-time delivery rate by supplier."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access on-time delivery rate",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        supplier_rates = defaultdict(lambda: {"total": 0, "on_time": 0})

        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if not po or not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            supplier_rates[sid]["total"] += 1
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                if delay <= 0:
                    supplier_rates[sid]["on_time"] += 1

        results = []
        for sid, data in supplier_rates.items():
            rate = data["on_time"] / data["total"] if data["total"] > 0 else 0
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "total_deliveries": data["total"],
                    "on_time_deliveries": data["on_time"],
                    "on_time_rate": round(rate, 4),
                }
            )

        results.sort(key=lambda x: x["on_time_rate"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_partial_delivery_frequency(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier partial delivery frequency."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access partial delivery frequency",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        supplier_partials = defaultdict(
            lambda: {"total": 0, "partial": 0, "shortfall_qty": Decimal("0")}
        )

        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if not po or not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            supplier_partials[sid]["total"] += 1
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered:
                supplier_partials[sid]["partial"] += 1
                supplier_partials[sid]["shortfall_qty"] += r.quantity_ordered - r.quantity_received

        results = []
        for sid, data in supplier_partials.items():
            rate = data["partial"] / data["total"] if data["total"] > 0 else 0
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "total_deliveries": data["total"],
                    "partial_deliveries": data["partial"],
                    "partial_rate": round(rate, 4),
                    "total_shortfall_qty": str(data["shortfall_qty"]),
                }
            )

        results.sort(key=lambda x: x["partial_rate"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_supplier_rejection_rate(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze supplier rejection rates."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access rejection rate",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        supplier_rejections = defaultdict(
            lambda: {"total_inspected": 0, "rejected": 0, "rejection_qty": Decimal("0")}
        )

        for r in reconciliations:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if not po or not po.supplier_entity_id:
                continue
            sid = po.supplier_entity_id
            supplier_rejections[sid]["total_inspected"] += r.quantity_accepted + r.quantity_rejected
            supplier_rejections[sid]["rejected"] += r.quantity_rejected
            supplier_rejections[sid]["rejection_qty"] += r.quantity_rejected

        results = []
        for sid, data in supplier_rejections.items():
            rate = data["rejected"] / data["total_inspected"] if data["total_inspected"] > 0 else 0
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "total_inspected": str(data["total_inspected"]),
                    "rejected_qty": str(data["rejection_qty"]),
                    "rejection_rate": round(rate, 4),
                }
            )

        results.sort(key=lambda x: x["rejection_rate"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_missing_receipt_evidence(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Identify shipments missing receipt evidence."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access missing receipt evidence",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        # Items with quantity_shipped > 0 but quantity_received == 0
        missing_receipt = [
            r for r in reconciliations if r.quantity_shipped > 0 and r.quantity_received == 0
        ]

        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in missing_receipt)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            missing_receipt = [
                r
                for r in missing_receipt
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        supplier_missing = defaultdict(lambda: {"count": 0, "total_qty": Decimal("0")})
        for r in missing_receipt:
            po = self._session.get(PurchaseOrder, r.purchase_order_id)
            if po and po.supplier_entity_id:
                sid = po.supplier_entity_id
                supplier_missing[sid]["count"] += 1
                supplier_missing[sid]["total_qty"] += r.quantity_shipped

        results = []
        for sid, data in supplier_missing.items():
            results.append(
                {
                    "supplier_entity_id": str(sid),
                    "missing_count": data["count"],
                    "total_missing_qty": str(data["total_qty"]),
                }
            )

        results.sort(key=lambda x: x["count"], reverse=True)

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "total_missing_receipts": len(missing_receipt),
            "suppliers": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_delivery_discrepancy_trends(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        supplier_entity_id: UUID | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Track delivery discrepancy trends over time."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.supplier.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access discrepancy trends",
            )

        reconciliations = list(
            self._session.scalars(
                select(FulfilmentReconciliation).where(
                    FulfilmentReconciliation.organization_id == organization_id,
                    FulfilmentReconciliation.created_at >= period_start,
                    FulfilmentReconciliation.created_at <= period_end,
                )
            )
        )

        if supplier_entity_id:
            po_ids = set(r.purchase_order_id for r in reconciliations)
            pos = {
                p.id: p
                for p in self._session.scalars(
                    select(PurchaseOrder).where(PurchaseOrder.id.in_(po_ids))
                )
            }
            reconciliations = [
                r
                for r in reconciliations
                if r.purchase_order_id in pos
                and pos[r.purchase_order_id].supplier_entity_id == supplier_entity_id
            ]

        # Monthly breakdown
        monthly = defaultdict(
            lambda: {"total": 0, "discrepancies": 0, "late": 0, "partial": 0, "rejected": 0}
        )

        for r in reconciliations:
            month_key = r.created_at.replace(day=1)
            m = monthly[month_key]
            m["total"] += 1

            if r.quantity_rejected > 0:
                m["rejected"] += 1
            if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered:
                m["partial"] += 1
            if r.expected_delivery_date and r.updated_at:
                delay = (r.updated_at.date() - r.expected_delivery_date).days
                if delay > 0:
                    m["late"] += 1
                if r.quantity_received > 0 and r.quantity_received < r.quantity_ordered:
                    m["discrepancies"] += 1

        results = []
        for month, data in sorted(monthly.items()):
            data["discrepancies"] / data["total"] if data["total"] > 0 else 0
            results.append(
                {
                    "month": month.isoformat(),
                    "total_line_items": data["total"],
                    "discrepancy_count": data["discrepancies"],
                    "late_count": data["late"],
                    "partial_count": data["partial"],
                    "rejected_count": data["rejected"],
                    "discrepancy_rate": round(data["discrepancies"] / data["total"], 4)
                    if data["total"] > 0
                    else 0,
                }
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "monthly_trends": results,
            "as_of": datetime.now(UTC).isoformat(),
        }

    # =========================================================================
    # P15-020 — SERVICE COMPLETION & CONTRACTUAL MILESTONE ANALYTICS
    # =========================================================================

    def get_service_completion_performance(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze service completion and milestone performance."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.service.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access service completion analytics",
            )

        # Service agreements
        agreements = list(
            self._session.scalars(
                select(ServiceAgreement).where(
                    ServiceAgreement.organization_id == organization_id,
                    ServiceAgreement.is_deleted.is_(False),
                    ServiceAgreement.start_date <= period_end,
                    ServiceAgreement.end_date >= period_start,
                )
            )
        )

        # Milestones
        milestones = list(
            self._session.scalars(
                select(ServiceMilestone).where(
                    ServiceMilestone.organization_id == organization_id,
                    ServiceMilestone.is_deleted.is_(False),
                    ServiceMilestone.due_date >= period_start,
                    ServiceMilestone.due_date <= period_end,
                )
            )
        )

        # Work records
        work_records = list(
            self._session.scalars(
                select(ServiceWorkRecord).where(
                    ServiceWorkRecord.organization_id == organization_id,
                    ServiceWorkRecord.is_deleted.is_(False),
                    ServiceWorkRecord.work_date >= period_start,
                    ServiceWorkRecord.work_date <= period_end,
                )
            )
        )

        # Acceptances
        acceptances = list(
            self._session.scalars(
                select(ServiceAcceptance).where(
                    ServiceAcceptance.organization_id == organization_id,
                    ServiceAcceptance.is_deleted.is_(False),
                    ServiceAcceptance.reviewed_at >= period_start,
                    ServiceAcceptance.reviewed_at <= period_end,
                )
            )
        )

        # Milestone metrics
        total_milestones = len(milestones)
        completed_milestones = sum(1 for m in milestones if m.status == "completed")
        overdue_milestones = sum(
            1 for m in milestones if m.due_date < date.today() and m.status != "completed"
        )
        accepted_milestones = sum(1 for a in acceptances if a.decision == "accepted")
        rejected_milestones = sum(1 for a in acceptances if a.decision == "rejected")

        # Work record metrics
        total_hours = sum(w.hours_worked for w in work_records)
        total_billed = sum(w.amount_billed for w in work_records)

        # By supplier
        supplier_work = defaultdict(
            lambda: {"hours": Decimal("0"), "billed": Decimal("0"), "milestones": 0}
        )
        for w in work_records:
            if w.supplier_entity_id:
                supplier_work[w.supplier_entity_id]["hours"] += w.hours_worked
                supplier_work[w.supplier_entity_id]["billed"] += w.amount_billed
                supplier_work[w.supplier_entity_id]["milestones"] += 1

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_agreements": len(agreements),
                "total_milestones": total_milestones,
                "completed_milestones": completed_milestones,
                "overdue_milestones": overdue_milestones,
                "completion_rate": completed_milestones / total_milestones
                if total_milestones > 0
                else 0,
                "total_work_hours": str(total_hours),
                "total_billed_amount": str(total_billed),
                "accepted_milestones": accepted_milestones,
                "rejected_milestones": rejected_milestones,
                "acceptance_rate": accepted_milestones / len(acceptances) if acceptances else 0,
            },
            "by_supplier": [
                {
                    "supplier_entity_id": str(sid),
                    "hours_worked": str(v["hours"]),
                    "amount_billed": str(v["billed"]),
                    "milestones_completed": v["milestones"],
                }
                for sid, v in supplier_work.items()
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_contractual_milestone_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze contractual milestone performance."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.service.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access milestone analytics",
            )

        milestones = list(
            self._session.scalars(
                select(ServiceMilestone).where(
                    ServiceMilestone.organization_id == organization_id,
                    ServiceMilestone.is_deleted.is_(False),
                    ServiceMilestone.due_date >= period_start,
                    ServiceMilestone.due_date <= period_end,
                )
            )
        )

        # Status breakdown
        status_counts = defaultdict(int)
        for m in milestones:
            status_counts[m.status] += 1

        # Delays
        completed_on_time = 0
        completed_late = 0
        for m in milestones:
            if m.status == "completed" and m.completed_at and m.due_date:
                if m.completed_at.date() <= m.due_date:
                    completed_on_time += 1
                else:
                    completed_late += 1

        # By supplier
        supplier_milestones = defaultdict(lambda: {"total": 0, "completed": 0, "overdue": 0})
        for m in milestones:
            if m.supplier_entity_id:
                supplier_milestones[m.supplier_entity_id]["total"] += 1
                if m.status == "completed":
                    supplier_milestones[m.supplier_entity_id]["completed"] += 1
                elif m.due_date < date.today() and m.status != "completed":
                    supplier_milestones[m.supplier_entity_id]["overdue"] += 1

        # Value at stake
        total_value = sum(m.amount for m in milestones)
        sum(m.amount for m in milestones if m.due_date < date.today() and m.status != "completed")

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_milestones": len(milestones),
                "by_status": dict(status_counts),
                "completed_on_time": completed_on_time,
                "completed_late": completed_late,
                "on_time_rate": completed_on_time / (completed_on_time + completed_late)
                if (completed_on_time + completed_late) > 0
                else 0,
                "total_milestone_value": str(total_value),
                "overdue_value": str(
                    sum(
                        m.amount
                        for m in milestones
                        if m.due_date < date.today() and m.status != "completed"
                    )
                ),
            },
            "by_supplier": [
                {
                    "supplier_entity_id": str(sid),
                    "total_milestones": v["total"],
                    "completed": v["completed"],
                    "overdue": v["overdue"],
                }
                for sid, v in supplier_milestones.items()
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_service_acceptance_analytics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Analyze service acceptance rates and outcomes."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.service.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access acceptance analytics",
            )

        acceptances = list(
            self._session.scalars(
                select(ServiceAcceptance).where(
                    ServiceAcceptance.organization_id == organization_id,
                    ServiceAcceptance.is_deleted.is_(False),
                    ServiceAcceptance.reviewed_at >= period_start,
                    ServiceAcceptance.reviewed_at <= period_end,
                )
            )
        )

        total = len(acceptances)
        accepted = sum(1 for a in acceptances if a.decision == "accepted")
        rejected = sum(1 for a in acceptances if a.decision == "rejected")
        conditional = sum(1 for a in acceptances if a.decision == "conditional")
        on_hold = sum(1 for a in acceptances if a.decision == "on_hold")

        # By supplier
        supplier_acceptances = defaultdict(lambda: {"total": 0, "accepted": 0, "rejected": 0})
        for a in acceptances:
            if a.supplier_entity_id:
                supplier_acceptances[a.supplier_entity_id]["total"] += 1
                if a.decision == "accepted":
                    supplier_acceptances[a.supplier_entity_id]["accepted"] += 1
                elif a.decision == "rejected":
                    supplier_acceptances[a.supplier_entity_id]["rejected"] += 1

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "summary": {
                "total_acceptances": total,
                "accepted": accepted,
                "rejected": rejected,
                "conditional": conditional,
                "on_hold": on_hold,
                "acceptance_rate": accepted / total if total > 0 else 0,
            },
            "by_supplier": [
                {
                    "supplier_entity_id": str(sid),
                    "total": v["total"],
                    "accepted": v["accepted"],
                    "rejected": v["rejected"],
                    "acceptance_rate": v["accepted"] / v["total"] if v["total"] > 0 else 0,
                }
                for sid, v in supplier_acceptances.items()
            ],
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_outstanding_service_deliverables(
        self,
        organization_id: UUID,
        user_id: UUID,
        as_of_date: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get outstanding service deliverables."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.service.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access outstanding deliverables",
            )

        milestones = list(
            self._session.scalars(
                select(ServiceMilestone).where(
                    ServiceMilestone.organization_id == organization_id,
                    ServiceMilestone.is_deleted.is_(False),
                    ServiceMilestone.due_date <= as_of_date,
                    ServiceMilestone.status != "completed",
                )
            )
        )

        # By supplier
        supplier_outstanding = defaultdict(
            lambda: {"count": 0, "value": Decimal("0"), "overdue_days": []}
        )
        for m in milestones:
            if m.supplier_entity_id:
                supplier_outstanding[m.supplier_entity_id]["count"] += 1
                supplier_outstanding[m.supplier_entity_id]["value"] += m.amount
                supplier_outstanding[m.supplier_entity_id]["overdue_days"].append(
                    (as_of_date - m.due_date).days
                )

        total_outstanding_value = sum(m.amount for m in milestones)

        return {
            "as_of": as_of_date.isoformat(),
            "currency": currency,
            "total_outstanding": len(milestones),
            "total_outstanding_value": str(total_outstanding_value),
            "by_supplier": [
                {
                    "supplier_entity_id": str(sid),
                    "outstanding_count": v["count"],
                    "outstanding_value": str(v["value"]),
                    "avg_overdue_days": sum(v["overdue_days"]) / len(v["overdue_days"])
                    if v["overdue_days"]
                    else 0,
                }
                for sid, v in supplier_outstanding.items()
            ],
        }

    # =========================================================================
    # P15-021 — OPERATIONAL BOTTLENECK & PROCESS EFFICIENCY ANALYTICS
    # =========================================================================

    def get_process_bottlenecks(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Identify operational bottlenecks across InvoiceTruth workflows."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.operations.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access bottleneck analytics",
            )

        bottlenecks = []

        # DocumentHub processing time
        doc_processing = self._get_document_processing_times(
            organization_id, period_start, period_end
        )
        if doc_processing["avg_hours"] > 24:
            bottlenecks.append(
                {
                    "process": "document_processing",
                    "severity": "high" if doc_processing["avg_hours"] > 48 else "medium",
                    "avg_hours": doc_processing["avg_hours"],
                    "description": (
                        f"Document processing averaging {doc_processing['avg_hours']:.1f} hours"
                    ),
                }
            )

        # OCR review time
        ocr_review = self._get_ocr_review_times(organization_id, period_start, period_end)
        if ocr_review["avg_hours"] > 12:
            bottlenecks.append(
                {
                    "process": "ocr_review",
                    "severity": "high" if ocr_review["avg_hours"] > 24 else "medium",
                    "avg_hours": ocr_review["avg_hours"],
                    "description": f"OCR review averaging {ocr_review['avg_hours']:.1f} hours",
                }
            )

        # Procurement approval time
        proc_approval = self._get_procurement_approval_times(
            organization_id, period_start, period_end
        )
        if proc_approval["avg_days"] > 3:
            bottlenecks.append(
                {
                    "process": "procurement_approval",
                    "severity": "high" if proc_approval["avg_days"] > 7 else "medium",
                    "avg_days": proc_approval["avg_days"],
                    "description": (
                        f"Procurement approval averaging {proc_approval['avg_days']:.1f} days"
                    ),
                }
            )

        # Delivery verification time
        delivery_verification = self._get_delivery_verification_times(
            organization_id, period_start, period_end
        )
        if delivery_verification["avg_days"] > 2:
            bottlenecks.append(
                {
                    "process": "delivery_verification",
                    "severity": "high" if delivery_verification["avg_days"] > 5 else "medium",
                    "avg_days": delivery_verification["avg_days"],
                    "description": (
                        f"Delivery verification averaging "
                        f"{delivery_verification['avg_days']:.1f} days"
                    ),
                }
            )

        # Payment reconciliation time
        payment_recon = self._get_payment_reconciliation_times(
            organization_id, period_start, period_end
        )
        if payment_recon["avg_days"] > 3:
            bottlenecks.append(
                {
                    "process": "payment_reconciliation",
                    "severity": "high" if payment_recon["avg_days"] > 7 else "medium",
                    "avg_days": payment_recon["avg_days"],
                    "description": (
                        f"Payment reconciliation averaging {payment_recon['avg_days']:.1f} days"
                    ),
                }
            )

        # Discrepancy investigation time
        discrepancy_inv = self._get_discrepancy_investigation_times(
            organization_id, period_start, period_end
        )
        if discrepancy_inv["avg_days"] > 5:
            bottlenecks.append(
                {
                    "process": "discrepancy_investigation",
                    "severity": "high" if discrepancy_inv["avg_days"] > 14 else "medium",
                    "avg_days": discrepancy_inv["avg_days"],
                    "description": (
                        f"Discrepancy investigation averaging "
                        f"{discrepancy_inv['avg_days']:.1f} days"
                    ),
                }
            )

        bottlenecks.sort(
            key=lambda x: (
                0 if x["severity"] == "high" else 1,
                -x.get("avg_hours", 0) or -x.get("avg_days", 0),
            )
        )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "bottlenecks": bottlenecks,
            "bottleneck_count": len(bottlenecks),
            "high_severity_count": len([b for b in bottlenecks if b["severity"] == "high"]),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_process_efficiency_metrics(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get process efficiency metrics across workflows."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.operations.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access efficiency metrics",
            )

        return {
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "currency": currency,
            "document_processing": self._get_document_processing_times(
                organization_id, period_start, period_end
            ),
            "ocr_review": self._get_ocr_review_times(organization_id, period_start, period_end),
            "entity_resolution": self._get_entity_resolution_times(
                organization_id, period_start, period_end
            ),
            "procurement_approval": self._get_procurement_approval_times(
                organization_id, period_start, period_end
            ),
            "delivery_verification": self._get_delivery_verification_times(
                organization_id, period_start, period_end
            ),
            "payment_reconciliation": self._get_payment_reconciliation_times(
                organization_id, period_start, period_end
            ),
            "discrepancy_investigation": self._get_discrepancy_investigation_times(
                organization_id, period_start, period_end
            ),
            "final_resolution": self._get_final_resolution_times(
                organization_id, period_start, period_end
            ),
            "as_of": datetime.now(UTC).isoformat(),
        }

    def get_workflow_performance_by_type(
        self,
        organization_id: UUID,
        user_id: UUID,
        period_start: date,
        period_end: date,
        workflow_type: str,
        currency: str = "USD",
    ) -> dict[str, Any]:
        """Get performance metrics for a specific workflow type."""
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="analytics.operations.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot access workflow performance",
            )

        workflow_times = {
            "document_processing": self._get_document_processing_times,
            "ocr_review": self._get_ocr_review_times,
            "entity_resolution": self._get_entity_resolution_times,
            "procurement_approval": self._get_procurement_approval_times,
            "delivery_verification": self._get_delivery_verification_times,
            "payment_reconciliation": self._get_payment_reconciliation_times,
            "discrepancy_investigation": self._get_discrepancy_investigation_times,
            "final_resolution": self._get_final_resolution_times,
        }

        if workflow_type not in workflow_times:
            raise AppError(
                status=400,
                code="invalid_workflow_type",
                title="Invalid workflow type",
                detail=f"Unknown workflow type: {workflow_type}",
            )

        return workflow_times[workflow_type](organization_id, period_start, period_end)

    # =========================================================================
    # HELPER METHODS
    # =========================================================================

    def _get_document_processing_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get document processing time metrics."""
        from invoicetruth.db.models import Document

        docs = list(
            self._session.scalars(
                select(Document).where(
                    Document.organization_id == organization_id,
                    Document.is_deleted.is_(False),
                    Document.created_at >= period_start,
                    Document.created_at <= period_end,
                )
            )
        )

        processing_times = []
        for doc in docs:
            if doc.processing_completed_at and doc.created_at:
                hours = (doc.processing_completed_at - doc.created_at).total_seconds() / 3600
                processing_times.append(hours)

        return {
            "count": len(processing_times),
            "avg_hours": sum(processing_times) / len(processing_times) if processing_times else 0,
            "median_hours": sorted(processing_times)[len(processing_times) // 2]
            if processing_times
            else 0,
            "max_hours": max(processing_times) if processing_times else 0,
        }

    def _get_ocr_review_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get OCR review time metrics."""
        from invoicetruth.truthocr.domain.models import OCRJob

        jobs = list(
            self._session.scalars(
                select(OCRJob).where(
                    OCRJob.organization_id == organization_id,
                    OCRJob.is_deleted.is_(False),
                    OCRJob.started_at is not None,
                    OCRJob.completed_at is not None,
                    OCRJob.started_at >= period_start,
                    OCRJob.completed_at <= period_end,
                )
            )
        )

        review_times = []
        for job in jobs:
            if job.started_at and job.completed_at:
                hours = (job.completed_at - job.started_at).total_seconds() / 3600
                review_times.append(hours)

        return {
            "count": len(review_times),
            "avg_hours": sum(review_times) / len(review_times) if review_times else 0,
            "median_hours": sorted(review_times)[len(review_times) // 2] if review_times else 0,
            "max_hours": max(review_times) if review_times else 0,
        }

    def _get_entity_resolution_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get entity resolution time metrics."""
        from invoicetruth.entitylink.domain.models import EntityLinkJob

        jobs = list(
            self._session.scalars(
                select(EntityLinkJob).where(
                    EntityLinkJob.organization_id == organization_id,
                    EntityLinkJob.is_deleted.is_(False),
                    EntityLinkJob.started_at is not None,
                    EntityLinkJob.completed_at is not None,
                    EntityLinkJob.started_at >= period_start,
                    EntityLinkJob.completed_at <= period_end,
                )
            )
        )

        times = []
        for job in jobs:
            if job.started_at and job.completed_at:
                hours = (job.completed_at - job.started_at).total_seconds() / 3600
                times.append(hours)

        return {
            "count": len(times),
            "avg_hours": sum(times) / len(times) if times else 0,
            "median_hours": sorted(times)[len(times) // 2] if times else 0,
        }

    def _get_procurement_approval_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get procurement approval time metrics."""
        from invoicetruth.purchaseverify.domain.models import PurchaseOrder

        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.approved_at is not None,
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        approval_days = []
        for po in pos:
            if po.approved_at and po.order_date:
                days = (po.approved_at.date() - po.order_date).days
                approval_days.append(days)

        return {
            "count": len(approval_days),
            "avg_days": sum(approval_days) / len(approval_days) if approval_days else 0,
            "median_days": sorted(approval_days)[len(approval_days) // 2] if approval_days else 0,
            "max_days": max(approval_days) if approval_days else 0,
        }

    def _get_delivery_verification_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get delivery verification time metrics."""

        jobs = list(
            self._session.scalars(
                select(DeliveryVerificationJob).where(
                    DeliveryVerificationJob.organization_id == organization_id,
                    DeliveryVerificationJob.is_deleted.is_(False),
                    DeliveryVerificationJob.started_at is not None,
                    DeliveryVerificationJob.completed_at is not None,
                    DeliveryVerificationJob.started_at >= period_start,
                    DeliveryVerificationJob.completed_at <= period_end,
                )
            )
        )

        times = []
        for job in jobs:
            if job.started_at and job.completed_at:
                days = (job.completed_at - job.started_at).total_seconds() / 86400
                times.append(days)

        return {
            "count": len(times),
            "avg_days": sum(times) / len(times) if times else 0,
            "median_days": sorted(times)[len(times) // 2] if times else 0,
            "max_days": max(times) if times else 0,
        }

    def _get_payment_reconciliation_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get payment reconciliation time metrics."""
        from invoicetruth.paymatch.domain.models import ReconciliationSession

        sessions = list(
            self._session.scalars(
                select(ReconciliationSession).where(
                    ReconciliationSession.organization_id == organization_id,
                    ReconciliationSession.is_deleted.is_(False),
                    ReconciliationSession.started_at is not None,
                    ReconciliationSession.completed_at is not None,
                    ReconciliationSession.started_at >= period_start,
                    ReconciliationSession.completed_at <= period_end,
                )
            )
        )

        times = []
        for s in sessions:
            if s.started_at and s.completed_at:
                days = (s.completed_at - s.started_at).total_seconds() / 86400
                times.append(days)

        return {
            "count": len(times),
            "avg_days": sum(times) / len(times) if times else 0,
            "median_days": sorted(times)[len(times) // 2] if times else 0,
            "max_days": max(times) if times else 0,
        }

    def _get_discrepancy_investigation_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get discrepancy investigation time metrics."""
        from invoicetruth.discrepancyiq.domain.models import InvestigationCase

        cases = list(
            self._session.scalars(
                select(InvestigationCase).where(
                    InvestigationCase.organization_id == organization_id,
                    InvestigationCase.is_deleted.is_(False),
                    InvestigationCase.opened_at is not None,
                    InvestigationCase.closed_at is not None,
                    InvestigationCase.opened_at >= period_start,
                    InvestigationCase.opened_at <= period_end,
                )
            )
        )

        times = []
        for case in cases:
            if case.opened_at and case.closed_at:
                days = (case.closed_at - case.opened_at).days
                times.append(days)

        return {
            "count": len(times),
            "avg_days": sum(times) / len(times) if times else 0,
            "median_days": sorted(times)[len(times) // 2] if times else 0,
            "max_days": max(times) if times else 0,
        }

    def _get_final_resolution_times(
        self, organization_id: UUID, period_start: date, period_end: date
    ) -> dict[str, Any]:
        """Get final resolution time metrics (end-to-end)."""
        from invoicetruth.purchaseverify.domain.models import PurchaseOrder

        # PO to final settlement
        pos = list(
            self._session.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                    PurchaseOrder.status == "completed",
                    PurchaseOrder.order_date >= period_start,
                    PurchaseOrder.order_date <= period_end,
                )
            )
        )

        # This would need a way to track end-to-end - simplified for now
        return {
            "count": len(pos),
            "avg_days": 0,
            "median_days": 0,
            "note": "End-to-end resolution tracking requires correlation across modules",
        }
