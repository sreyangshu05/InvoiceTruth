"""Billing Invoices API Routes.

P19-026 — SaaS Invoice Generation Engine.
P19-027 — Invoice Line Item & Financial Calculation Engine.
P19-028 — Tax Calculation & Jurisdiction Configuration.
P19-029 — Invoice PDF Generation & Customer Download.
P19-030 — Invoice Delivery, Reminders & Customer History.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.service.invoice_service import InvoiceService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-invoices"])


# =============================================================================
# SCHEMAS
# =============================================================================


class InvoiceResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    organization_id: UUID
    subscription_id: UUID | None
    invoice_number: str
    sequence_number: int
    status: str
    issue_date: str
    due_date: str
    period_start: str | None
    period_end: str | None
    paid_at: str | None
    currency: str
    subtotal: str
    discount_amount: str
    tax_amount: str
    total_amount: str
    amount_paid: str
    amount_due: str
    tax_inclusive: bool
    tax_rates: list[dict[str, Any]] | None
    billing_address_snapshot: dict[str, Any] | None
    notes: str | None
    metadata: dict[str, Any] | None
    pdf_generated_at: str | None
    pdf_url: str | None
    pdf_version: int
    created_at: str
    updated_at: str


class InvoiceCreateRequest(BaseModel):
    subscription_id: UUID
    period_start: date | None = None
    period_end: date | None = None
    issue_date: date | None = None
    due_date: date | None = None


class CreditNoteCreateRequest(BaseModel):
    invoice_id: UUID
    reason: str = Field(
        pattern="^(refund|cancellation|proration|dispute|goodwill|billing_error|price_adjustment)$"
    )
    amount: Decimal = Field(gt=0)
    tax_amount: Decimal = Field(default=0, ge=0)
    reason_detail: str | None = None


class CreditNoteResponse(BaseModel):
    id: UUID
    invoice_id: UUID
    organization_id: UUID
    billing_account_id: UUID
    credit_number: str
    reason: str
    amount: str
    tax_amount: str
    total_amount: str
    status: str
    applied_amount: str
    remaining_amount: str
    issue_date: str
    applied_at: str | None
    voided_at: str | None
    void_reason: str | None
    created_at: str
    updated_at: str


class CreditNoteApplicationResponse(BaseModel):
    id: UUID
    credit_note_id: UUID
    invoice_id: UUID
    amount_applied: str
    applied_at: str


class InvoiceListResponse(BaseModel):
    invoices: list[InvoiceResponse]
    total: int
    page: int
    page_size: int


class InvoiceDetailResponse(BaseModel):
    invoice: InvoiceResponse
    lines: list[dict[str, Any]]
    taxes: list[dict[str, Any]]
    credit_notes: list[dict[str, Any]]


class MarkPaidRequest(BaseModel):
    payment_amount: Decimal = Field(gt=0)
    payment_date: datetime | None = None


class VoidInvoiceRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_invoice_service(
    db: Session = Depends(get_session),
) -> InvoiceService:
    return InvoiceService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# INVOICE ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-invoices"])


@router.post("/invoices", response_model=InvoiceResponse, status_code=201)
def create_invoice(
    request: Request,
    invoice_data: InvoiceCreateRequest,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> InvoiceResponse:
    """Generate an invoice for a subscription."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create invoices",
        )

    invoice = invoice_service.generate_subscription_invoice(
        subscription_id=invoice_data.subscription_id,
        period_start=invoice_data.period_start,
        period_end=invoice_data.period_end,
        issue_date=invoice_data.issue_date,
        due_date=invoice_data.due_date,
    )

    return InvoiceResponse(
        id=invoice.id,
        billing_account_id=invoice.billing_account_id,
        organization_id=invoice.organization_id,
        subscription_id=invoice.subscription_id,
        invoice_number=invoice.invoice_number,
        sequence_number=invoice.sequence_number,
        status=invoice.status,
        issue_date=invoice.issue_date.isoformat(),
        due_date=invoice.due_date.isoformat(),
        period_start=invoice.period_start.isoformat() if invoice.period_start else None,
        period_end=invoice.period_end.isoformat() if invoice.period_end else None,
        paid_at=invoice.paid_at.isoformat() if invoice.paid_at else None,
        currency=invoice.currency,
        subtotal=str(invoice.subtotal),
        discount_amount=str(invoice.discount_amount),
        tax_amount=str(invoice.tax_amount),
        total_amount=str(invoice.total_amount),
        amount_paid=str(invoice.amount_paid),
        amount_due=str(invoice.amount_due),
        tax_inclusive=invoice.tax_inclusive,
        tax_rates=invoice.tax_rates,
        billing_address_snapshot=invoice.billing_address_snapshot,
        notes=invoice.notes,
        metadata=invoice.metadata,
        pdf_generated_at=invoice.pdf_generated_at.isoformat() if invoice.pdf_generated_at else None,
        pdf_url=invoice.pdf_url,
        pdf_version=invoice.pdf_version,
        created_at=invoice.created_at.isoformat(),
        updated_at=invoice.updated_at.isoformat(),
    )


@router.get("/invoices", response_model=InvoiceListResponse)
def list_invoices(
    request: Request,
    organization_id: UUID | None = Query(None),
    billing_account_id: UUID | None = Query(None),
    status: str | None = Query(
        None, pattern="^(draft|open|paid|partially_paid|void|uncollectible|credit_note)$"
    ),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> InvoiceListResponse:
    """List invoices with filters."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read invoices",
        )

    org_id = organization_id or tenant.organization_id

    invoices = invoice_service.list_invoices(
        organization_id=org_id,
        billing_account_id=billing_account_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )

    # Get total count
    total = len(invoices) + offset  # Simplified

    return InvoiceListResponse(
        invoices=[
            InvoiceResponse(
                id=inv.id,
                billing_account_id=inv.billing_account_id,
                organization_id=inv.organization_id,
                subscription_id=inv.subscription_id,
                invoice_number=inv.invoice_number,
                sequence_number=inv.sequence_number,
                status=inv.status,
                issue_date=inv.issue_date.isoformat(),
                due_date=inv.due_date.isoformat(),
                period_start=inv.period_start.isoformat() if inv.period_start else None,
                period_end=inv.period_end.isoformat() if inv.period_end else None,
                paid_at=inv.paid_at.isoformat() if inv.paid_at else None,
                currency=inv.currency,
                subtotal=str(inv.subtotal),
                discount_amount=str(inv.discount_amount),
                tax_amount=str(inv.tax_amount),
                total_amount=str(inv.total_amount),
                amount_paid=str(inv.amount_paid),
                amount_due=str(inv.amount_due),
                tax_inclusive=inv.tax_inclusive,
                tax_rates=inv.tax_rates,
                billing_address_snapshot=inv.billing_address_snapshot,
                notes=inv.notes,
                metadata=inv.metadata,
                pdf_generated_at=inv.pdf_generated_at.isoformat() if inv.pdf_generated_at else None,
                pdf_url=inv.pdf_url,
                pdf_version=inv.pdf_version,
                created_at=inv.created_at.isoformat(),
                updated_at=inv.updated_at.isoformat(),
            )
            for inv in invoices
        ],
        total=total,
        page=offset // 50 + 1,
        page_size=limit,
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse)
def get_invoice(
    invoice_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> InvoiceDetailResponse:
    """Get invoice with all line items and taxes."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read invoices",
        )

    detail = invoice_service.get_invoice_detail(invoice_id)
    if not detail:
        raise AppError(
            status=404,
            code="invoice_not_found",
            title="Invoice not found",
            detail="Invoice not found",
        )

    return InvoiceDetailResponse(
        invoice=InvoiceResponse(
            id=detail["invoice"].id,
            billing_account_id=detail["invoice"].billing_account_id,
            organization_id=detail["invoice"].organization_id,
            subscription_id=detail["invoice"].subscription_id,
            invoice_number=detail["invoice"].invoice_number,
            sequence_number=detail["invoice"].sequence_number,
            status=detail["invoice"].status,
            issue_date=detail["invoice"].issue_date.isoformat(),
            due_date=detail["invoice"].due_date.isoformat(),
            period_start=detail["invoice"].period_start.isoformat()
            if detail["invoice"].period_start
            else None,
            period_end=detail["invoice"].period_end.isoformat()
            if detail["invoice"].period_end
            else None,
            paid_at=detail["invoice"].paid_at.isoformat() if detail["invoice"].paid_at else None,
            currency=detail["invoice"].currency,
            subtotal=str(detail["invoice"].subtotal),
            discount_amount=str(detail["invoice"].discount_amount),
            tax_amount=str(detail["invoice"].tax_amount),
            total_amount=str(detail["invoice"].total_amount),
            amount_paid=str(detail["invoice"].amount_paid),
            amount_due=str(detail["invoice"].amount_due),
            tax_inclusive=detail["invoice"].tax_inclusive,
            tax_rates=detail["invoice"].tax_rates,
            billing_address_snapshot=detail["invoice"].billing_address_snapshot,
            notes=detail["invoice"].notes,
            metadata=detail["invoice"].metadata,
            pdf_generated_at=detail["invoice"].pdf_generated_at.isoformat()
            if detail["invoice"].pdf_generated_at
            else None,
            pdf_url=detail["invoice"].pdf_url,
            pdf_version=detail["invoice"].pdf_version,
            created_at=detail["invoice"].created_at.isoformat(),
            updated_at=detail["invoice"].updated_at.isoformat(),
        ),
        lines=detail["lines"],
        taxes=detail["taxes"],
        credit_notes=detail["credit_notes"],
    )


@router.post("/invoices/{invoice_id}/mark-paid", response_model=InvoiceResponse)
def mark_invoice_paid(
    invoice_id: UUID,
    request: Request,
    mark_data: MarkPaidRequest,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> InvoiceResponse:
    """Mark an invoice as paid."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot mark invoice as paid",
        )

    invoice = invoice_service.mark_invoice_paid(
        invoice_id=invoice_id,
        payment_amount=mark_data.payment_amount,
        payment_date=mark_data.payment_date,
    )

    return InvoiceResponse(
        id=invoice.id,
        billing_account_id=invoice.billing_account_id,
        organization_id=invoice.organization_id,
        subscription_id=invoice.subscription_id,
        invoice_number=invoice.invoice_number,
        sequence_number=invoice.sequence_number,
        status=invoice.status,
        issue_date=invoice.issue_date.isoformat(),
        due_date=invoice.due_date.isoformat(),
        period_start=invoice.period_start.isoformat() if invoice.period_start else None,
        period_end=invoice.period_end.isoformat() if invoice.period_end else None,
        paid_at=invoice.paid_at.isoformat() if invoice.paid_at else None,
        currency=invoice.currency,
        subtotal=str(invoice.subtotal),
        discount_amount=str(invoice.discount_amount),
        tax_amount=str(invoice.tax_amount),
        total_amount=str(invoice.total_amount),
        amount_paid=str(invoice.amount_paid),
        amount_due=str(invoice.amount_due),
        tax_inclusive=invoice.tax_inclusive,
        tax_rates=invoice.tax_rates,
        billing_address_snapshot=invoice.billing_address_snapshot,
        notes=invoice.notes,
        metadata=invoice.metadata,
        pdf_generated_at=invoice.pdf_generated_at.isoformat() if invoice.pdf_generated_at else None,
        pdf_url=invoice.pdf_url,
        pdf_version=invoice.pdf_version,
        created_at=invoice.created_at.isoformat(),
        updated_at=invoice.updated_at.isoformat(),
    )


@router.post("/invoices/{invoice_id}/void", response_model=InvoiceResponse)
def void_invoice(
    invoice_id: UUID,
    request: Request,
    void_data: VoidInvoiceRequest,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> InvoiceResponse:
    """Void an invoice."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot void invoices",
        )

    invoice = invoice_service.void_invoice(invoice_id, void_data.reason)

    return InvoiceResponse(
        id=invoice.id,
        billing_account_id=invoice.billing_account_id,
        organization_id=invoice.organization_id,
        subscription_id=invoice.subscription_id,
        invoice_number=invoice.invoice_number,
        sequence_number=invoice.sequence_number,
        status=invoice.status,
        issue_date=invoice.issue_date.isoformat(),
        due_date=invoice.due_date.isoformat(),
        period_start=invoice.period_start.isoformat() if invoice.period_start else None,
        period_end=invoice.period_end.isoformat() if invoice.period_end else None,
        paid_at=invoice.paid_at.isoformat() if invoice.paid_at else None,
        currency=invoice.currency,
        subtotal=str(invoice.subtotal),
        discount_amount=str(invoice.discount_amount),
        tax_amount=str(invoice.tax_amount),
        total_amount=str(invoice.total_amount),
        amount_paid=str(invoice.amount_paid),
        amount_due=str(invoice.amount_due),
        tax_inclusive=invoice.tax_inclusive,
        tax_rates=invoice.tax_rates,
        billing_address_snapshot=invoice.billing_address_snapshot,
        notes=invoice.notes,
        metadata=invoice.metadata,
        pdf_generated_at=invoice.pdf_generated_at.isoformat() if invoice.pdf_generated_at else None,
        pdf_url=invoice.pdf_url,
        pdf_version=invoice.pdf_version,
        created_at=invoice.created_at.isoformat(),
        updated_at=invoice.updated_at.isoformat(),
    )


@router.get("/invoices/{invoice_id}/pdf", response_model=dict[str, str])
def get_invoice_pdf(
    invoice_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, str]:
    """Get invoice PDF download URL."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access invoice PDF",
        )

    pdf_url = invoice_service.get_invoice_pdf_url(invoice_id)
    return {"pdf_url": pdf_url}


@router.post("/invoices/{invoice_id}/send", response_model=dict[str, bool])
def send_invoice(
    invoice_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Send invoice to customer via email."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.send",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot send invoices",
        )

    success = invoice_service.send_invoice(invoice_id)
    return {"sent": success}


@router.post("/invoices/{invoice_id}/remind", response_model=dict[str, bool])
def send_payment_reminder(
    invoice_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Send payment reminder for overdue invoice."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.invoice.remind",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot send payment reminders",
        )

    success = invoice_service.send_payment_reminder(invoice_id)
    return {"sent": success}


# =========================================================================
# CREDIT NOTES
# =========================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-credit-notes"])


@router.post("/credit-notes", response_model=CreditNoteResponse, status_code=201)
def create_credit_note(
    request: Request,
    credit_data: CreditNoteCreateRequest,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CreditNoteResponse:
    """Create a credit note for an invoice."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.credit_note.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create credit notes",
        )

    credit_note = invoice_service.create_credit_note(
        invoice_id=credit_data.invoice_id,
        reason=credit_data.reason,
        amount=credit_data.amount,
        tax_amount=credit_data.tax_amount,
        reason_detail=credit_data.reason_detail,
    )

    return CreditNoteResponse(
        id=credit_note.id,
        invoice_id=credit_note.invoice_id,
        organization_id=credit_note.organization_id,
        billing_account_id=credit_note.billing_account_id,
        credit_number=credit_note.credit_number,
        reason=credit_note.reason,
        amount=str(credit_note.amount),
        tax_amount=str(credit_note.tax_amount),
        total_amount=str(credit_note.total_amount),
        status=credit_note.status,
        applied_amount=str(credit_note.applied_amount),
        remaining_amount=str(credit_note.remaining_amount),
        issue_date=credit_note.issue_date.isoformat(),
        applied_at=credit_note.applied_at.isoformat() if credit_note.applied_at else None,
        voided_at=credit_note.voided_at.isoformat() if credit_note.voided_at else None,
        void_reason=credit_note.void_reason,
        created_at=credit_note.created_at.isoformat(),
        updated_at=credit_note.updated_at.isoformat(),
    )


@router.get("/credit-notes", response_model=list[CreditNoteResponse])
def list_credit_notes(
    request: Request,
    organization_id: UUID | None = Query(None),
    invoice_id: UUID | None = Query(None),
    status: str | None = Query(None, pattern="^(draft|issued|applied|voided)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[CreditNoteResponse]:
    """List credit notes."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.credit_note.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read credit notes",
        )

    org_id = organization_id or tenant.organization_id

    credit_notes = invoice_service.list_credit_notes(
        organization_id=org_id,
        invoice_id=invoice_id,
        status=status,
        limit=limit,
        offset=offset,
    )

    return [
        CreditNoteResponse(
            id=cn.id,
            invoice_id=cn.invoice_id,
            organization_id=cn.organization_id,
            billing_account_id=cn.billing_account_id,
            credit_number=cn.credit_number,
            reason=cn.reason,
            amount=str(cn.amount),
            tax_amount=str(cn.tax_amount),
            total_amount=str(cn.total_amount),
            status=cn.status,
            applied_amount=str(cn.applied_amount),
            remaining_amount=str(cn.remaining_amount),
            issue_date=cn.issue_date.isoformat(),
            applied_at=cn.applied_at.isoformat() if cn.applied_at else None,
            voided_at=cn.voided_at.isoformat() if cn.voided_at else None,
            void_reason=cn.void_reason,
            created_at=cn.created_at.isoformat(),
            updated_at=cn.updated_at.isoformat(),
        )
        for cn in credit_notes
    ]


@router.get("/credit-notes/{credit_note_id}", response_model=CreditNoteResponse)
def get_credit_note(
    credit_note_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CreditNoteResponse:
    """Get a credit note by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.credit_note.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read credit notes",
        )

    credit_note = invoice_service.get_credit_note(credit_note_id)
    if not credit_note:
        raise AppError(
            status=404,
            code="credit_note_not_found",
            title="Credit note not found",
            detail="Credit note not found",
        )

    return CreditNoteResponse(
        id=credit_note.id,
        invoice_id=credit_note.invoice_id,
        organization_id=credit_note.organization_id,
        billing_account_id=credit_note.billing_account_id,
        credit_number=credit_note.credit_number,
        reason=credit_note.reason,
        amount=str(credit_note.amount),
        tax_amount=str(credit_note.tax_amount),
        total_amount=str(credit_note.total_amount),
        status=credit_note.status,
        applied_amount=str(credit_note.applied_amount),
        remaining_amount=str(credit_note.remaining_amount),
        issue_date=credit_note.issue_date.isoformat(),
        applied_at=credit_note.applied_at.isoformat() if credit_note.applied_at else None,
        voided_at=credit_note.voided_at.isoformat() if credit_note.voided_at else None,
        void_reason=credit_note.void_reason,
        created_at=credit_note.created_at.isoformat(),
        updated_at=credit_note.updated_at.isoformat(),
    )


@router.post("/credit-notes/{credit_note_id}/void", response_model=CreditNoteResponse)
def void_credit_note(
    credit_note_id: UUID,
    request: Request,
    void_reason: str = Query(..., min_length=1, max_length=500),
    db: Session = Depends(get_session),
    invoice_service: InvoiceService = Depends(get_invoice_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> CreditNoteResponse:
    """Void a credit note."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.credit_note.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot void credit notes",
        )

    credit_note = invoice_service.void_credit_note(credit_note_id, void_reason)

    return CreditNoteResponse(
        id=credit_note.id,
        invoice_id=credit_note.invoice_id,
        organization_id=credit_note.organization_id,
        billing_account_id=credit_note.billing_account_id,
        credit_number=credit_note.credit_number,
        reason=credit_note.reason,
        amount=str(credit_note.amount),
        tax_amount=str(credit_note.tax_amount),
        total_amount=str(credit_note.total_amount),
        status=credit_note.status,
        applied_amount=str(credit_note.applied_amount),
        remaining_amount=str(credit_note.remaining_amount),
        issue_date=credit_note.issue_date.isoformat(),
        applied_at=credit_note.applied_at.isoformat() if credit_note.applied_at else None,
        voided_at=credit_note.voided_at.isoformat() if credit_note.voided_at else None,
        void_reason=credit_note.void_reason,
        created_at=credit_note.created_at.isoformat(),
        updated_at=credit_note.updated_at.isoformat(),
    )


def get_invoice_service(
    db: Session = Depends(get_session),
) -> InvoiceService:
    return InvoiceService(db)
