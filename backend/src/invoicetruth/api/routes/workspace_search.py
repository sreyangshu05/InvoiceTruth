from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _authenticated_context, _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.db.models import Document
from invoicetruth.db.session import get_session
from invoicetruth.entitylink.domain.models import Entity
from invoicetruth.paymatch.domain.models import PaymentObligation, PaymentRecord
from invoicetruth.purchaseverify.domain.models import PurchaseInvoice, PurchaseOrder
from invoicetruth.workflowflow.domain.models import WorkflowTask

router = APIRouter(prefix="/api/v1/search", tags=["workspace search"])


class WorkspaceSearchItem(BaseModel):
    kind: str
    id: UUID
    title: str
    description: str


class WorkspaceSearchResponse(BaseModel):
    items: list[WorkspaceSearchItem]


@router.get("", response_model=WorkspaceSearchResponse)
def search_workspace(
    request: Request,
    query: str = Query(min_length=2, max_length=128),
    limit: int = Query(default=5, ge=1, le=8),
    db: Session = Depends(get_session),
) -> WorkspaceSearchResponse:
    session = _authenticated_context(request, db)
    if not session.organization_id:
        return WorkspaceSearchResponse(items=[])
    tenant = _tenant_context(request, db, UUID(session.organization_id))
    authorization = AuthorizationService(db)
    normalized_query = query.strip()
    if len(normalized_query) < 2:
        raise AppError(
            status=422,
            code="search_query_too_short",
            title="Search query too short",
            detail="Enter at least two non-space characters to search workspace records.",
        )
    escaped = (
        normalized_query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    pattern = f"%{escaped}%"
    items: list[WorkspaceSearchItem] = []

    if authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="document.read",
    ):
        documents = db.scalars(
            select(Document)
            .where(
                Document.organization_id == tenant.organization_id,
                Document.is_deleted.is_(False),
                Document.original_filename.ilike(pattern, escape="\\"),
            )
            .order_by(Document.created_at.desc(), Document.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="document",
                id=document.id,
                title=document.original_filename,
                description=f"{document.category or 'Document'} · {document.lifecycle_status}",
            )
            for document in documents
        )
        entities = db.scalars(
            select(Entity)
            .where(
                Entity.organization_id == tenant.organization_id,
                Entity.is_deleted.is_(False),
                Entity.legal_name.ilike(pattern, escape="\\"),
            )
            .order_by(Entity.legal_name, Entity.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="entity",
                id=entity.id,
                title=entity.legal_name,
                description=f"Business entity · {entity.status.replace('_', ' ')}",
            )
            for entity in entities
        )
        purchase_orders = db.scalars(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.organization_id == tenant.organization_id,
                PurchaseOrder.is_deleted.is_(False),
                PurchaseOrder.po_number.ilike(pattern, escape="\\"),
            )
            .order_by(PurchaseOrder.issue_date.desc(), PurchaseOrder.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="purchase_order",
                id=order.id,
                title=order.po_number,
                description=f"Purchase order · {order.status.replace('_', ' ')}",
            )
            for order in purchase_orders
        )
        invoices = db.scalars(
            select(PurchaseInvoice)
            .where(
                PurchaseInvoice.organization_id == tenant.organization_id,
                PurchaseInvoice.is_deleted.is_(False),
                or_(
                    PurchaseInvoice.invoice_number.ilike(pattern, escape="\\"),
                    PurchaseInvoice.supplier_name.ilike(pattern, escape="\\"),
                ),
            )
            .order_by(PurchaseInvoice.invoice_date.desc(), PurchaseInvoice.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="invoice",
                id=invoice.id,
                title=invoice.invoice_number,
                description=f"{invoice.supplier_name} · {invoice.status}",
            )
            for invoice in invoices
        )

    if authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="payments.dashboard.view",
    ):
        obligations = db.scalars(
            select(PaymentObligation)
            .where(
                PaymentObligation.organization_id == tenant.organization_id,
                PaymentObligation.is_deleted.is_(False),
                or_(
                    PaymentObligation.obligation_number.ilike(pattern, escape="\\"),
                    PaymentObligation.counterparty_name.ilike(pattern, escape="\\"),
                ),
            )
            .order_by(PaymentObligation.created_at.desc(), PaymentObligation.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="obligation",
                id=obligation.id,
                title=obligation.obligation_number,
                description=(
                    f"{obligation.counterparty_name or 'Payment obligation'} · {obligation.status}"
                ),
            )
            for obligation in obligations
        )
        payment_filters = [PaymentRecord.payment_number.ilike(pattern, escape="\\")]
        if authorization.has_capability(
            user_id=tenant.user_id,
            organization_id=tenant.organization_id,
            capability="payment.read_sensitive",
        ):
            payment_filters.append(PaymentRecord.external_reference.ilike(pattern, escape="\\"))
        payments = db.scalars(
            select(PaymentRecord)
            .where(
                PaymentRecord.organization_id == tenant.organization_id,
                PaymentRecord.is_deleted.is_(False),
                or_(*payment_filters),
            )
            .order_by(PaymentRecord.created_at.desc(), PaymentRecord.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="payment",
                id=payment.id,
                title=payment.payment_number,
                description=f"Payment · {payment.status.replace('_', ' ')}",
            )
            for payment in payments
        )

    if authorization.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="workflow.read",
    ):
        tasks = db.scalars(
            select(WorkflowTask)
            .where(
                WorkflowTask.organization_id == tenant.organization_id,
                WorkflowTask.is_deleted.is_(False),
                WorkflowTask.assignee_user_id == tenant.user_id,
                WorkflowTask.title.ilike(pattern, escape="\\"),
            )
            .order_by(WorkflowTask.updated_at.desc(), WorkflowTask.id)
            .limit(limit)
        ).all()
        items.extend(
            WorkspaceSearchItem(
                kind="task",
                id=task.id,
                title=task.title,
                description=f"{task.priority} · {task.status}",
            )
            for task in tasks
        )

    query_key = normalized_query.casefold()
    items.sort(
        key=lambda item: (
            item.title.casefold() != query_key,
            not item.title.casefold().startswith(query_key),
            item.kind,
            item.title.casefold(),
        )
    )
    return WorkspaceSearchResponse(items=items[:limit])
