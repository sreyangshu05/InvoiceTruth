"""Tenant scoped shipment tracking and delivery claim capture API."""

from __future__ import annotations

import csv
import io
from datetime import datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.auth.session import (
    read_session_id,
    require_authenticated_session,
    verify_csrf_request,
)
from invoicetruth.core.config import Settings, get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import BrowserSession
from invoicetruth.db.session import get_session
from invoicetruth.deliveryproof.domain.models import DeliveryEvent, Shipment
from invoicetruth.purchaseverify.domain.models import PurchaseOrder

router = APIRouter(prefix="/api/v1/deliveryproof", tags=["deliveryproof"])


def _context(request: Request, db: Session, capability: str) -> tuple[UUID, UUID, Settings]:
    settings = getattr(request.app.state, "settings", None) or get_settings()
    session_id = read_session_id(request, settings)
    context = require_authenticated_session(session_id, db=db, settings=settings)
    if not context.organization_id or not context.user_id:
        raise AppError(
            status=403,
            code="organization_context_required",
            title="Organization context required",
            detail="An active organization membership is required.",
        )
    organization_id, user_id = UUID(context.organization_id), UUID(context.user_id)
    if capability != "document.read":
        browser_session = db.get(BrowserSession, UUID(context.session_id))
        if browser_session is None:
            raise AppError(
                status=401,
                code="authentication_required",
                title="Authentication required",
                detail="A valid session is required.",
            )
        verify_csrf_request(request, session=browser_session, settings=settings)
    if not AuthorizationService(db).has_capability(
        user_id=user_id, organization_id=organization_id, capability=capability
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="The current principal cannot perform this action.",
        )
    return organization_id, user_id, settings


def _csv_safe(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


class ShipmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purchase_order_id: UUID
    shipment_number: str = Field(min_length=1, max_length=64)
    dispatch_date: datetime
    expected_delivery_date: datetime | None = None
    tracking_number: str | None = Field(default=None, max_length=128)
    tracking_url: str | None = Field(default=None, max_length=512)
    shipment_method: str | None = Field(default=None, max_length=64)
    incoterms: str | None = Field(default=None, max_length=32)
    total_shipped_quantity: Decimal = Field(default=Decimal("0"), ge=0)
    notes: str | None = None

    @field_validator("tracking_url")
    @classmethod
    def validate_tracking_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("tracking_url must be a valid http(s) URL")
        return cleaned


class ShipmentStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(dispatched|in_transit|delivery_attempted|exception|cancelled)$")


class CarrierEventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_type: str = Field(
        pattern="^(delivered|delivery_attempted|refused|returned|partial_delivery|exception)$"
    )
    reported_delivery_timestamp: datetime
    delivery_location: str | None = Field(default=None, max_length=255)
    recipient_name: str | None = Field(default=None, max_length=255)
    recipient_role: str | None = Field(default=None, max_length=64)
    signature_present: bool = False
    electronic_acknowledgment: str | None = Field(default=None, max_length=128)
    carrier_notes: str | None = None
    source_reference: str = Field(min_length=1, max_length=128)
    confidence: str = Field(default="high", pattern="^(high|medium|low)$")


@router.get("/purchase-orders")
async def list_orders(
    request: Request, db: Session = Depends(get_session), limit: int = Query(100, ge=1, le=100)
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    orders = (
        db.execute(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.organization_id == organization_id,
                PurchaseOrder.is_deleted.is_(False),
                PurchaseOrder.status.not_in(("draft", "cancelled", "closed")),
            )
            .order_by(PurchaseOrder.created_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return {
        "items": [
            {
                "id": str(order.id),
                "po_number": order.po_number,
                "supplier_id": str(order.supplier_id),
                "status": order.status,
            }
            for order in orders
        ]
    }


@router.get("/shipments")
async def list_shipments(
    request: Request,
    db: Session = Depends(get_session),
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    statement = (
        select(Shipment, PurchaseOrder.po_number)
        .join(PurchaseOrder, PurchaseOrder.id == Shipment.purchase_order_id)
        .where(
            Shipment.organization_id == organization_id,
            Shipment.is_deleted.is_(False),
        )
    )
    if status:
        statement = statement.where(Shipment.status == status)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.execute(
        statement.order_by(Shipment.created_at.desc()).limit(limit).offset(offset)
    ).all()
    shipment_ids = [shipment.id for shipment, _ in rows]
    counts_by_shipment: dict[UUID, int] = {}
    if shipment_ids:
        event_counts = db.execute(
            select(DeliveryEvent.shipment_id, func.count())
            .where(
                DeliveryEvent.organization_id == organization_id,
                DeliveryEvent.shipment_id.in_(shipment_ids),
            )
            .group_by(DeliveryEvent.shipment_id)
        ).all()
        counts_by_shipment = {sid: int(cnt) for sid, cnt in event_counts}
    items: list[dict[str, Any]] = []
    for shipment, po_number in rows:
        events_count = counts_by_shipment.get(shipment.id, 0)
        items.append(
            {
                "id": str(shipment.id),
                "purchase_order_id": str(shipment.purchase_order_id),
                "po_number": po_number,
                "supplier_entity_id": str(shipment.supplier_entity_id),
                "shipment_number": shipment.shipment_number,
                "status": shipment.status,
                "dispatch_date": shipment.dispatch_date.isoformat(),
                "expected_delivery_date": shipment.expected_delivery_date.isoformat()
                if shipment.expected_delivery_date
                else None,
                "tracking_number": shipment.tracking_number,
                "tracking_url": shipment.tracking_url,
                "shipment_method": shipment.shipment_method,
                "total_shipped_quantity": str(shipment.total_shipped_quantity),
                "events_count": events_count,
            }
        )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/shipments", status_code=201)
async def create_shipment(
    payload: ShipmentCreate, request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    organization_id, user_id, _ = _context(request, db, "delivery.manage")
    order = db.get(PurchaseOrder, payload.purchase_order_id)
    if (
        order is None
        or order.organization_id != organization_id
        or order.is_deleted
        or order.status in {"draft", "cancelled", "closed"}
    ):
        raise HTTPException(status_code=404, detail="Active purchase order not found")
    if (
        payload.expected_delivery_date is not None
        and payload.expected_delivery_date < payload.dispatch_date
    ):
        raise HTTPException(
            status_code=422, detail="Expected delivery date cannot be earlier than dispatch date"
        )
    normalized = payload.shipment_number.strip().upper()
    duplicate = db.scalar(
        select(Shipment.id).where(
            Shipment.organization_id == organization_id,
            Shipment.shipment_number_normalized == normalized,
            Shipment.is_deleted.is_(False),
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="This shipment reference already exists")
    shipment = Shipment(
        organization_id=organization_id,
        purchase_order_id=order.id,
        supplier_entity_id=order.supplier_id,
        shipment_number=payload.shipment_number.strip(),
        shipment_number_normalized=normalized,
        dispatch_date=payload.dispatch_date,
        expected_delivery_date=payload.expected_delivery_date,
        tracking_number=payload.tracking_number,
        tracking_url=payload.tracking_url,
        shipment_method=payload.shipment_method,
        incoterms=payload.incoterms,
        total_shipped_quantity=payload.total_shipped_quantity,
        notes=payload.notes,
        status="planned",
        created_by_user_id=user_id,
    )
    db.add(shipment)
    db.commit()
    db.refresh(shipment)
    return {
        "id": str(shipment.id),
        "purchase_order_id": str(order.id),
        "po_number": order.po_number,
        "shipment_number": shipment.shipment_number,
        "status": shipment.status,
    }


@router.post("/shipments/{shipment_id}/status")
async def update_shipment_status(
    shipment_id: UUID,
    payload: ShipmentStatusInput,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, str]:
    organization_id, _, _ = _context(request, db, "delivery.manage")
    shipment = db.scalar(
        select(Shipment)
        .where(
            Shipment.id == shipment_id,
            Shipment.organization_id == organization_id,
            Shipment.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    allowed = {
        "planned": {"dispatched", "cancelled"},
        "dispatched": {"in_transit", "delivery_attempted", "exception", "cancelled"},
        "in_transit": {"delivery_attempted", "exception", "cancelled"},
        "delivery_attempted": {"in_transit", "delivered_carrier", "exception", "cancelled"},
        "exception": {"in_transit", "cancelled"},
        "delivered_carrier": set(),
        "cancelled": set(),
    }
    if payload.status == "delivered_carrier":
        raise HTTPException(
            status_code=422, detail="Capture a carrier delivery event to mark delivery claimed"
        )
    if payload.status not in allowed.get(shipment.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot move shipment from {shipment.status} to {payload.status}",
        )
    shipment.status = payload.status
    db.commit()
    return {"id": str(shipment.id), "status": shipment.status}


@router.get("/shipments/{shipment_id}/events")
async def list_carrier_events(
    shipment_id: UUID, request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    shipment = db.get(Shipment, shipment_id)
    if shipment is None or shipment.organization_id != organization_id or shipment.is_deleted:
        raise HTTPException(status_code=404, detail="Shipment not found")
    events = (
        db.execute(
            select(DeliveryEvent)
            .where(
                DeliveryEvent.organization_id == organization_id,
                DeliveryEvent.shipment_id == shipment.id,
            )
            .order_by(DeliveryEvent.reported_delivery_timestamp.desc())
        )
        .scalars()
        .all()
    )
    return {
        "items": [
            {
                "id": str(event.id),
                "event_type": event.event_type,
                "reported_delivery_timestamp": event.reported_delivery_timestamp.isoformat(),
                "delivery_location": event.delivery_location,
                "recipient_name": event.recipient_name,
                "recipient_role": event.recipient_role,
                "signature_present": event.signature_present,
                "electronic_acknowledgment": event.electronic_acknowledgment,
                "carrier_notes": event.carrier_notes,
                "source_reference": event.source_reference,
                "confidence": event.confidence,
            }
            for event in events
        ]
    }


@router.post("/shipments/{shipment_id}/events", status_code=201)
async def capture_carrier_event(
    shipment_id: UUID,
    payload: CarrierEventInput,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "delivery.capture")
    shipment = db.scalar(
        select(Shipment)
        .where(
            Shipment.id == shipment_id,
            Shipment.organization_id == organization_id,
            Shipment.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if shipment.status in {"planned", "cancelled"}:
        raise HTTPException(
            status_code=409, detail="Carrier events require an active dispatched shipment"
        )
    normalized_source_ref = payload.source_reference.strip()
    duplicate = db.scalar(
        select(DeliveryEvent.id).where(
            DeliveryEvent.organization_id == organization_id,
            DeliveryEvent.source_reference == normalized_source_ref,
            DeliveryEvent.shipment_id == shipment.id,
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409, detail="This carrier event reference has already been recorded"
        )
    event = DeliveryEvent(
        organization_id=organization_id,
        shipment_id=shipment.id,
        purchase_order_id=shipment.purchase_order_id,
        event_type=payload.event_type,
        reported_delivery_timestamp=payload.reported_delivery_timestamp,
        delivery_location=payload.delivery_location,
        recipient_name=payload.recipient_name,
        recipient_role=payload.recipient_role,
        signature_present=payload.signature_present,
        electronic_acknowledgment=payload.electronic_acknowledgment,
        carrier_notes=payload.carrier_notes,
        source_system="manual_entry",
        source_reference=normalized_source_ref,
        confidence=payload.confidence,
    )
    db.add(event)
    if payload.event_type == "delivered":
        shipment.status = "delivered_carrier"
    elif payload.event_type == "delivery_attempted":
        shipment.status = "delivery_attempted"
    elif payload.event_type == "exception":
        shipment.status = "exception"
    elif payload.event_type == "returned":
        shipment.status = "exception"
    db.commit()
    db.refresh(event)
    return {
        "id": str(event.id),
        "shipment_id": str(shipment.id),
        "event_type": event.event_type,
        "status": shipment.status,
        "created_at": event.created_at.isoformat(),
    }


@router.get("/shipments/export")
async def export_shipments_csv(
    request: Request,
    db: Session = Depends(get_session),
    status: str | None = Query(None),
) -> StreamingResponse:
    """Export tenant-scoped shipments to a formula-safe CSV file."""
    organization_id, _, _ = _context(request, db, "document.read")
    statement = (
        select(Shipment, PurchaseOrder.po_number)
        .join(PurchaseOrder, PurchaseOrder.id == Shipment.purchase_order_id)
        .where(
            Shipment.organization_id == organization_id,
            Shipment.is_deleted.is_(False),
        )
    )
    if status:
        statement = statement.where(Shipment.status == status)
    rows = db.execute(statement.order_by(Shipment.created_at.desc()).limit(5000)).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "shipment_number",
            "po_number",
            "status",
            "tracking_number",
            "total_shipped_quantity",
            "dispatch_date",
        ]
    )
    for shipment, po_number in rows:
        writer.writerow(
            [
                _csv_safe(shipment.shipment_number),
                _csv_safe(po_number),
                _csv_safe(shipment.status),
                _csv_safe(shipment.tracking_number),
                _csv_safe(shipment.total_shipped_quantity),
                _csv_safe(shipment.dispatch_date.isoformat() if shipment.dispatch_date else ""),
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="shipments.csv"'},
    )


@router.get("/purchase-orders/{purchase_order_id}/timeline")
async def get_purchase_order_delivery_timeline(
    purchase_order_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    limit: int = Query(100, ge=1, le=500),
) -> dict[str, Any]:
    """Return a bounded, tenant-scoped delivery timeline for a purchase order."""
    organization_id, _, _ = _context(request, db, "document.read")
    order = db.get(PurchaseOrder, purchase_order_id)
    if order is None or order.organization_id != organization_id or order.is_deleted:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    events = (
        db.execute(
            select(DeliveryEvent, Shipment.shipment_number)
            .join(Shipment, Shipment.id == DeliveryEvent.shipment_id)
            .where(
                DeliveryEvent.organization_id == organization_id,
                DeliveryEvent.purchase_order_id == purchase_order_id,
                Shipment.is_deleted.is_(False),
            )
            .order_by(DeliveryEvent.reported_delivery_timestamp.desc())
            .limit(limit)
        )
        .all()
    )
    return {
        "purchase_order_id": str(purchase_order_id),
        "po_number": order.po_number,
        "count": len(events),
        "items": [
            {
                "event_id": str(event.id),
                "shipment_id": str(event.shipment_id),
                "shipment_number": shipment_number,
                "event_type": event.event_type,
                "reported_delivery_timestamp": event.reported_delivery_timestamp.isoformat(),
                "delivery_location": event.delivery_location,
                "source_reference": event.source_reference,
                "confidence": event.confidence,
            }
            for event, shipment_number in events
        ],
    }
