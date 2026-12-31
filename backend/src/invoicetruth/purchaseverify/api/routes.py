"""Tenant scoped PurchaseVerify procurement and invoice review API."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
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
from invoicetruth.db.models import BrowserSession, Document
from invoicetruth.db.session import get_session
from invoicetruth.entitylink.domain.models import Entity
from invoicetruth.purchaseverify.domain.models import (
    PurchaseInvoice,
    PurchaseOrder,
    PurchaseOrderItem,
    VerificationDecision,
    VerificationFinding,
)

router = APIRouter(prefix="/api/v1/procurement", tags=["purchaseverify"])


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


class PurchaseOrderItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1, max_length=512)
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(ge=0)
    unit_of_measure: str | None = Field(default=None, max_length=32)
    product_code: str | None = Field(default=None, max_length=64)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100)


class PurchaseOrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    po_number: str = Field(min_length=1, max_length=64)
    supplier_id: UUID
    currency: str = Field(default="USD", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    delivery_date: datetime | None = None
    payment_terms: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    items: list[PurchaseOrderItemInput] = Field(min_length=1, max_length=200)


class FindingDecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(pattern="^(accepted|corrected|waived|escalated|deferred)$")
    corrected_value: str | None = None
    justification: str = Field(min_length=1, max_length=4000)


class PurchaseInvoiceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_id: UUID
    supplier_id: UUID
    invoice_number: str = Field(min_length=1, max_length=64)
    invoice_date: datetime
    due_date: datetime | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    subtotal: Decimal = Field(ge=0)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0)
    discount_amount: Decimal = Field(default=Decimal("0"), ge=0)
    total_amount: Decimal = Field(ge=0)
    po_reference: str | None = Field(default=None, max_length=64)


class PurchaseOrderBulkItemsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[PurchaseOrderItemInput] = Field(min_length=1, max_length=200)


def _csv_safe(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _order_json(order: PurchaseOrder, supplier_name: str, items_count: int = 0) -> dict[str, Any]:
    return {
        "id": str(order.id),
        "po_number": order.po_number,
        "supplier_id": str(order.supplier_id),
        "supplier_name": supplier_name,
        "status": order.status,
        "currency": order.currency,
        "total_amount": str(order.total_amount),
        "issue_date": order.issue_date.isoformat(),
        "delivery_date": order.delivery_date.isoformat() if order.delivery_date else None,
        "payment_terms": order.payment_terms,
        "items_count": items_count,
    }


@router.get("/purchase-orders")
async def list_purchase_orders(
    request: Request,
    db: Session = Depends(get_session),
    status: str | None = Query(None),
    purchase_order_id: UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    statement = (
        select(PurchaseOrder, Entity.legal_name)
        .join(Entity, Entity.id == PurchaseOrder.supplier_id)
        .where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
        )
    )
    if purchase_order_id:
        statement = statement.where(PurchaseOrder.id == purchase_order_id)
    if status:
        statement = statement.where(PurchaseOrder.status == status)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.execute(
        statement.order_by(PurchaseOrder.created_at.desc()).limit(limit).offset(offset)
    ).all()
    items: list[dict[str, Any]] = []
    for order, supplier_name in rows:
        count = (
            db.scalar(
                select(func.count()).where(
                    PurchaseOrderItem.purchase_order_id == order.id,
                    PurchaseOrderItem.is_deleted.is_(False),
                )
            )
            or 0
        )
        items.append(_order_json(order, supplier_name, count))
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/purchase-orders", status_code=201)
async def create_purchase_order(
    payload: PurchaseOrderCreate, request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    organization_id, user_id, _ = _context(request, db, "procurement.manage")
    supplier = db.get(Entity, payload.supplier_id)
    if supplier is None or supplier.organization_id != organization_id or supplier.is_deleted:
        raise HTTPException(status_code=404, detail="Supplier entity not found")
    normalized_po_number = payload.po_number.strip()
    if db.scalar(
        select(PurchaseOrder.id).where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.po_number == normalized_po_number,
            PurchaseOrder.is_deleted.is_(False),
        )
    ):
        raise HTTPException(
            status_code=409, detail="A purchase order with this number already exists"
        )
    order = PurchaseOrder(
        organization_id=organization_id,
        buyer_organization_id=organization_id,
        supplier_id=supplier.id,
        issued_by_user_id=user_id,
        created_by_user_id=user_id,
        po_number=normalized_po_number,
        currency=payload.currency.upper(),
        currency_code=payload.currency.upper(),
        delivery_date=payload.delivery_date,
        payment_terms=payload.payment_terms,
        notes=payload.notes,
        status="draft",
        subtotal=Decimal("0"),
        discount_amount=Decimal("0"),
        tax_amount=Decimal("0"),
        total_amount=Decimal("0"),
    )
    db.add(order)
    db.flush()
    subtotal = Decimal("0")
    tax_total = Decimal("0")
    for number, item in enumerate(payload.items, start=1):
        base = (item.quantity * item.unit_price).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        tax = (base * item.tax_rate / Decimal("100")).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        subtotal += base
        tax_total += tax
        db.add(
            PurchaseOrderItem(
                purchase_order_id=order.id,
                line_number=number,
                description=item.description.strip(),
                quantity=item.quantity,
                unit_price=item.unit_price,
                unit_of_measure=item.unit_of_measure,
                product_code=item.product_code,
                tax_rate=item.tax_rate,
                tax_amount=tax,
                line_total=base + tax,
            )
        )
    order.subtotal = subtotal
    order.tax_amount = tax_total
    order.total_amount = subtotal + tax_total
    db.commit()
    db.refresh(order)
    return _order_json(order, supplier.legal_name, len(payload.items))


@router.post("/purchase-orders/{order_id}/submit")
async def submit_purchase_order(
    order_id: UUID, request: Request, db: Session = Depends(get_session)
) -> dict[str, str]:
    organization_id, _, _ = _context(request, db, "procurement.manage")
    order = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if order.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft purchase orders can be submitted")
    order.status = "submitted"
    db.commit()
    return {"id": str(order.id), "status": order.status}


@router.get("/invoices")
async def list_purchase_invoices(
    request: Request,
    db: Session = Depends(get_session),
    status: str | None = Query(None),
    invoice_id: UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    statement = select(PurchaseInvoice).where(
        PurchaseInvoice.organization_id == organization_id, PurchaseInvoice.is_deleted.is_(False)
    )
    if invoice_id:
        statement = statement.where(PurchaseInvoice.id == invoice_id)
    if status:
        statement = statement.where(PurchaseInvoice.status == status)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    invoices = (
        db.execute(
            statement.order_by(PurchaseInvoice.invoice_date.desc()).limit(limit).offset(offset)
        )
        .scalars()
        .all()
    )
    items = [
        {
            "id": str(invoice.id),
            "document_id": str(invoice.document_id),
            "invoice_number": invoice.invoice_number,
            "supplier_id": str(invoice.supplier_id),
            "supplier_name": invoice.supplier_name,
            "invoice_date": invoice.invoice_date.isoformat(),
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "currency": invoice.currency,
            "total_amount": str(invoice.total_amount),
            "status": invoice.status,
            "verification_status": invoice.verification_status,
            "matched_po_id": str(invoice.matched_po_id) if invoice.matched_po_id else None,
            "match_status": invoice.match_status,
        }
        for invoice in invoices
    ]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/invoice-documents")
async def list_invoice_documents(
    request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    """List clean, active supplier invoice documents that have not been registered."""
    organization_id, _, _ = _context(request, db, "document.read")
    registered = select(PurchaseInvoice.document_id).where(
        PurchaseInvoice.organization_id == organization_id,
        PurchaseInvoice.is_deleted.is_(False),
    )
    documents = (
        db.execute(
            select(Document)
            .where(
                Document.organization_id == organization_id,
                Document.is_deleted.is_(False),
                Document.lifecycle_status != "deleted",
                Document.security_scan_status == "clean",
                Document.category == "supplier_invoice",
                Document.id.not_in(registered),
            )
            .order_by(Document.created_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
    )
    return {
        "items": [
            {
                "id": str(document.id),
                "filename": document.original_filename,
                "created_at": document.created_at.isoformat(),
            }
            for document in documents
        ]
    }


@router.post("/invoices", status_code=201)
async def create_purchase_invoice(
    payload: PurchaseInvoiceCreate, request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    """Register reviewed invoice header data against a clean uploaded document."""
    organization_id, _, _ = _context(request, db, "procurement.manage")
    supplier = db.get(Entity, payload.supplier_id)
    if supplier is None or supplier.organization_id != organization_id or supplier.is_deleted:
        raise HTTPException(status_code=404, detail="Supplier entity not found")
    document = db.get(Document, payload.document_id)
    if document is None or document.organization_id != organization_id or document.is_deleted:
        raise HTTPException(status_code=404, detail="Invoice document not found")
    if document.category != "supplier_invoice" or document.security_scan_status != "clean":
        raise HTTPException(
            status_code=409, detail="Only clean supplier invoice documents can be registered"
        )
    if payload.total_amount != (
        payload.subtotal + payload.tax_amount - payload.discount_amount
    ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP):
        raise HTTPException(
            status_code=422, detail="Total must equal subtotal plus tax minus discount"
        )
    if payload.due_date is not None and payload.due_date < payload.invoice_date:
        raise HTTPException(
            status_code=422, detail="Due date cannot be earlier than the invoice date"
        )
    normalized_invoice_number = payload.invoice_number.strip()
    duplicate = db.scalar(
        select(PurchaseInvoice.id).where(
            PurchaseInvoice.organization_id == organization_id,
            PurchaseInvoice.supplier_id == supplier.id,
            PurchaseInvoice.invoice_number == normalized_invoice_number,
            PurchaseInvoice.is_deleted.is_(False),
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409, detail="This supplier invoice number is already registered"
        )
    invoice = PurchaseInvoice(
        organization_id=organization_id,
        document_id=document.id,
        supplier_id=supplier.id,
        supplier_name=supplier.legal_name,
        invoice_number=normalized_invoice_number,
        invoice_number_raw=payload.invoice_number,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        currency=payload.currency.upper(),
        currency_raw=payload.currency.upper(),
        subtotal=payload.subtotal,
        tax_amount=payload.tax_amount,
        discount_amount=payload.discount_amount,
        total_amount=payload.total_amount,
        amount_paid=Decimal("0"),
        balance_due=payload.total_amount,
        po_reference_raw=payload.po_reference,
        po_reference_normalized=payload.po_reference.strip().upper()
        if payload.po_reference
        else None,
        extraction_method="manual",
        extraction_revision=1,
        status="extracted",
        verification_status="pending",
        match_status="unmatched",
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return {
        "id": str(invoice.id),
        "document_id": str(invoice.document_id),
        "invoice_number": invoice.invoice_number,
        "supplier_id": str(invoice.supplier_id),
        "supplier_name": invoice.supplier_name,
        "invoice_date": invoice.invoice_date.isoformat(),
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "currency": invoice.currency,
        "total_amount": str(invoice.total_amount),
        "status": invoice.status,
        "verification_status": invoice.verification_status,
        "matched_po_id": None,
        "match_status": invoice.match_status,
    }


@router.get("/invoices/{invoice_id}/findings")
async def list_invoice_findings(
    invoice_id: UUID, request: Request, db: Session = Depends(get_session)
) -> dict[str, Any]:
    organization_id, _, _ = _context(request, db, "document.read")
    invoice = db.get(PurchaseInvoice, invoice_id)
    if invoice is None or invoice.organization_id != organization_id or invoice.is_deleted:
        raise HTTPException(status_code=404, detail="Purchase invoice not found")
    findings = (
        db.execute(
            select(VerificationFinding)
            .where(
                VerificationFinding.organization_id == organization_id,
                VerificationFinding.invoice_id == invoice_id,
                VerificationFinding.is_deleted.is_(False),
            )
            .order_by(VerificationFinding.detected_at.desc())
        )
        .scalars()
        .all()
    )
    return {
        "items": [
            {
                "id": str(finding.id),
                "purchase_order_id": str(finding.purchase_order_id),
                "finding_type": finding.finding_type,
                "severity": finding.severity,
                "title": finding.title,
                "description": finding.description,
                "expected_value": finding.expected_value,
                "actual_value": finding.actual_value,
                "resolved_at": finding.resolved_at.isoformat() if finding.resolved_at else None,
                "resolution_type": finding.resolution_type,
                "resolution_note": finding.resolution_note,
            }
            for finding in findings
        ]
    }


@router.post("/findings/{finding_id}/decisions", status_code=201)
async def decide_finding(
    finding_id: UUID,
    payload: FindingDecisionInput,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    organization_id, user_id, _ = _context(request, db, "procurement.manage")
    finding = db.scalar(
        select(VerificationFinding)
        .where(
            VerificationFinding.id == finding_id,
            VerificationFinding.organization_id == organization_id,
            VerificationFinding.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if finding is None:
        raise HTTPException(status_code=404, detail="Verification finding not found")
    if finding.resolved_at is not None:
        raise HTTPException(status_code=409, detail="This finding has already been resolved")
    decision = VerificationDecision(
        organization_id=organization_id,
        verification_finding_id=finding.id,
        decision=payload.decision,
        corrected_value=payload.corrected_value,
        justification=payload.justification,
        reviewer_user_id=user_id,
        correlation_id=uuid4().hex,
    )
    db.add(decision)
    if payload.decision in {"accepted", "corrected", "waived"}:
        finding.resolved_at = datetime.now(UTC)
        finding.resolved_by_user_id = user_id
        finding.resolution_type = payload.decision
        finding.resolution_note = payload.justification
        db.flush()
        invoice = db.get(PurchaseInvoice, finding.invoice_id)
        if invoice:
            remaining = (
                db.scalar(
                    select(func.count()).where(
                        VerificationFinding.invoice_id == invoice.id,
                        VerificationFinding.organization_id == organization_id,
                        VerificationFinding.is_deleted.is_(False),
                        VerificationFinding.resolved_at.is_(None),
                    )
                )
                or 0
            )
            if remaining == 0:
                invoice.verification_status = "verified"
                if invoice.status != "cancelled":
                    invoice.status = "verified"
    elif payload.decision == "escalated":
        invoice = db.get(PurchaseInvoice, finding.invoice_id)
        if invoice:
            invoice.verification_status = "disputed"
            invoice.status = "disputed"
    db.commit()
    db.refresh(decision)
    return {
        "id": str(decision.id),
        "finding_id": str(finding.id),
        "decision": decision.decision,
        "created_at": decision.created_at.isoformat(),
    }


@router.post("/purchase-orders/{order_id}/items/bulk", status_code=201)
async def bulk_add_purchase_order_items(
    order_id: UUID,
    payload: PurchaseOrderBulkItemsInput,
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Add multiple line items to a draft purchase order atomically."""
    organization_id, _, _ = _context(request, db, "procurement.manage")
    order = db.scalar(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if order.status != "draft":
        raise HTTPException(status_code=409, detail="Items can only be added to draft orders")
    current_max = (
        db.scalar(
            select(func.coalesce(func.max(PurchaseOrderItem.line_number), 0)).where(
                PurchaseOrderItem.purchase_order_id == order.id,
                PurchaseOrderItem.is_deleted.is_(False),
            )
        )
        or 0
    )
    added_subtotal = Decimal("0")
    added_tax = Decimal("0")
    for offset, item in enumerate(payload.items, start=1):
        base = (item.quantity * item.unit_price).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        tax = (base * item.tax_rate / Decimal("100")).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        added_subtotal += base
        added_tax += tax
        db.add(
            PurchaseOrderItem(
                purchase_order_id=order.id,
                line_number=current_max + offset,
                description=item.description.strip(),
                quantity=item.quantity,
                unit_price=item.unit_price,
                unit_of_measure=item.unit_of_measure,
                product_code=item.product_code,
                tax_rate=item.tax_rate,
                tax_amount=tax,
                line_total=base + tax,
            )
        )
    order.subtotal = (order.subtotal or Decimal("0")) + added_subtotal
    order.tax_amount = (order.tax_amount or Decimal("0")) + added_tax
    order.total_amount = order.subtotal + order.tax_amount - (order.discount_amount or Decimal("0"))
    db.commit()
    db.refresh(order)
    return {
        "id": str(order.id),
        "added_items": len(payload.items),
        "subtotal": str(order.subtotal),
        "tax_amount": str(order.tax_amount),
        "total_amount": str(order.total_amount),
    }


@router.get("/purchase-orders/export")
async def export_purchase_orders_csv(
    request: Request,
    db: Session = Depends(get_session),
    status: str | None = Query(None),
) -> StreamingResponse:
    """Export tenant-scoped purchase orders to a formula-safe CSV file."""
    organization_id, _, _ = _context(request, db, "document.read")
    statement = (
        select(PurchaseOrder, Entity.legal_name)
        .join(Entity, Entity.id == PurchaseOrder.supplier_id)
        .where(
            PurchaseOrder.organization_id == organization_id,
            PurchaseOrder.is_deleted.is_(False),
        )
    )
    if status:
        statement = statement.where(PurchaseOrder.status == status)
    rows = db.execute(statement.order_by(PurchaseOrder.created_at.desc()).limit(5000)).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["po_number", "supplier_name", "status", "currency", "total_amount", "issue_date"]
    )
    for order, supplier_name in rows:
        writer.writerow(
            [
                _csv_safe(order.po_number),
                _csv_safe(supplier_name),
                _csv_safe(order.status),
                _csv_safe(order.currency),
                _csv_safe(order.total_amount),
                _csv_safe(order.issue_date.isoformat() if order.issue_date else ""),
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="purchase-orders.csv"'},
    )


@router.get("/discrepancies/aging")
async def get_discrepancy_aging_report(
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, Any]:
    """Return aging buckets for unresolved verification findings in the active tenant."""
    organization_id, _, _ = _context(request, db, "document.read")
    findings = (
        db.execute(
            select(VerificationFinding).where(
                VerificationFinding.organization_id == organization_id,
                VerificationFinding.is_deleted.is_(False),
                VerificationFinding.resolved_at.is_(None),
            )
        )
        .scalars()
        .all()
    )
    now = datetime.now(UTC)
    buckets = {"0_7_days": 0, "8_30_days": 0, "31_60_days": 0, "over_60_days": 0}
    for finding in findings:
        detected = finding.detected_at
        if detected.tzinfo is None:
            detected = detected.replace(tzinfo=UTC)
        age_days = max(0, (now - detected).days)
        if age_days <= 7:
            buckets["0_7_days"] += 1
        elif age_days <= 30:
            buckets["8_30_days"] += 1
        elif age_days <= 60:
            buckets["31_60_days"] += 1
        else:
            buckets["over_60_days"] += 1
    return {
        "as_of": now.isoformat(),
        "total_open": len(findings),
        "buckets": buckets,
    }
