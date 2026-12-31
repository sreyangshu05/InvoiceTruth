"""Billing Payments API Routes.

P19-031 — Payment Provider Adapter Architecture.
P19-032 — Customer Checkout & Payment Collection.
P19-033 — Recurring Payment & Renewal Engine.
P19-034 — Payment Webhook & Transaction Processing.
P19-035 — Refund, Credit Note & Billing Adjustment Engine.
P19-036 — Billing Ledger & Financial Reconciliation.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.api.routes.organizations import _tenant_context
from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.billing.domain.models import PaymentAttempt, PaymentMethod
from invoicetruth.billing.service.payment_service import PaymentService
from invoicetruth.core.errors import AppError
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/billing", tags=["billing-payments"])


# =============================================================================
# SCHEMAS
# =============================================================================


class PaymentMethodCreateRequest(BaseModel):
    provider: str = Field(pattern="^(razorpay|cashfree|stripe|paypal|sslcommerz)$")
    provider_payment_method_id: str = Field(min_length=1, max_length=255)
    type: str = Field(pattern="^(card|upi|bank_transfer|wallet|netbanking)$")
    brand: str | None = None
    last4: str | None = Field(default=None, max_length=4)
    expiry_month: int | None = Field(default=None, ge=1, le=12)
    expiry_year: int | None = Field(default=None, ge=2020)
    bank_name: str | None = None
    is_default: bool = False


class PaymentMethodResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    provider: str
    type: str
    brand: str | None
    last4: str | None
    expiry_month: int | None
    expiry_year: int | None
    bank_name: str | None
    is_default: bool
    status: str
    created_at: str
    updated_at: str


class PaymentMethodUpdateRequest(BaseModel):
    is_default: bool | None = None
    status: str | None = Field(default=None, pattern="^(active|expired|cancelled|failed)$")


class PaymentIntentCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    currency: str = Field(pattern="^[A-Z]{3}$")
    invoice_id: UUID | None = None
    subscription_id: UUID | None = None
    payment_method_id: UUID | None = None
    idempotency_key: str | None = None
    description: str | None = None
    metadata: dict[str, Any] | None = None


class PaymentAttemptResponse(BaseModel):
    id: UUID
    billing_account_id: UUID
    subscription_id: UUID | None
    invoice_id: UUID | None
    amount: str
    currency: str
    provider: str
    provider_payment_id: str | None
    provider_transaction_id: str | None
    provider_payment_method_id: str | None
    status: str
    failure_code: str | None
    failure_message: str | None
    failure_reason: str | None
    idempotency_key: str
    initiated_at: str
    authorized_at: str | None
    captured_at: str | None
    settled_at: str | None
    failed_at: str | None
    completed_at: str | None
    is_retry: bool
    parent_attempt_id: UUID | None
    retry_number: int
    created_at: str
    updated_at: str


class PaymentIntentResponse(BaseModel):
    attempt_id: UUID
    client_secret: str | None
    status: str


class RefundCreateRequest(BaseModel):
    payment_attempt_id: UUID
    amount: Decimal = Field(gt=0)
    reason: str = Field(
        pattern="^(customer_request|duplicate_charge|fraudulent|service_not_delivered|billing_error|goodwill)$"
    )
    description: str | None = None


class RefundResponse(BaseModel):
    id: UUID
    payment_attempt_id: UUID
    invoice_id: UUID | None
    credit_note_id: UUID | None
    amount: str
    currency: str
    reason: str
    description: str | None
    provider_refund_id: str | None
    status: str
    failure_reason: str | None
    initiated_at: str
    processed_at: str | None
    completed_at: str | None


class LedgerEntryResponse(BaseModel):
    id: UUID
    organization_id: UUID
    entry_type: str
    amount: str
    currency: str
    direction: str
    reference_id: UUID
    reference_type: str
    description: str | None
    balance_after: str
    created_at: str


class ReconciliationReportResponse(BaseModel):
    total_debits: str
    total_credits: str
    by_type: dict[str, dict[str, str]]
    net: str


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_payment_service(
    db: Session = Depends(get_session),
) -> PaymentService:
    return PaymentService(db)


def get_auth_service(
    db: Session = Depends(get_session),
) -> AuthorizationService:
    return AuthorizationService(db)


# =============================================================================
# PAYMENT METHODS
# =============================================================================

router = APIRouter(prefix="/api/v1/billing", tags=["billing-payments"])


@router.post("/payment-methods", response_model=PaymentMethodResponse, status_code=201)
def add_payment_method(
    request: Request,
    method_data: PaymentMethodCreateRequest,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentMethodResponse:
    """Add a payment method to a billing account."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot add payment methods",
        )

    # Get billing account for organization
    # In production, would get from org context
    billing_account_id = (
        method_data.billing_account_id
        if hasattr(method_data, "billing_account_id")
        else tenant.organization_id
    )

    # For now, use org as billing account
    billing_account_id = tenant.organization_id

    payment_method = payment_service.add_payment_method(
        billing_account_id=billing_account_id,
        provider=method_data.provider,
        provider_payment_method_id=method_data.provider_payment_method_id,
        type=method_data.type,
        brand=method_data.brand,
        last4=method_data.last4,
        expiry_month=method_data.expiry_month,
        expiry_year=method_data.expiry_year,
        bank_name=method_data.bank_name,
        is_default=method_data.is_default,
        provider_metadata=method_data.provider_metadata,
    )

    return PaymentMethodResponse(
        id=payment_method.id,
        billing_account_id=payment_method.billing_account_id,
        provider=payment_method.provider,
        type=payment_method.type,
        brand=payment_method.brand,
        last4=payment_method.last4,
        expiry_month=payment_method.expiry_month,
        expiry_year=payment_method.expiry_year,
        bank_name=payment_method.bank_name,
        is_default=payment_method.is_default,
        status=payment_method.status,
        created_at=payment_method.created_at.isoformat(),
        updated_at=payment_method.updated_at.isoformat(),
    )


@router.get("/payment-methods", response_model=list[PaymentMethodResponse])
def list_payment_methods(
    request: Request,
    billing_account_id: UUID | None = Query(None),
    status: str | None = Query(None, pattern="^(active|expired|cancelled|failed)$"),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PaymentMethodResponse]:
    """List payment methods for a billing account."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read payment methods",
        )

    billing_account_id = billing_account_id or tenant.organization_id

    methods = payment_service.list_payment_methods(
        billing_account_id=billing_account_id,
        status=status,
    )

    return [
        PaymentMethodResponse(
            id=m.id,
            billing_account_id=m.billing_account_id,
            provider=m.provider,
            type=m.type,
            brand=m.brand,
            last4=m.last4,
            expiry_month=m.expiry_month,
            expiry_year=m.expiry_year,
            bank_name=m.bank_name,
            is_default=m.is_default,
            status=m.status,
            created_at=m.created_at.isoformat(),
            updated_at=m.updated_at.isoformat(),
        )
        for m in methods
    ]


@router.get("/payment-methods/{payment_method_id}", response_model=PaymentMethodResponse)
def get_payment_method(
    payment_method_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentMethodResponse:
    """Get a payment method by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read payment method",
        )

    payment_method = payment_service.get_payment_method(payment_method_id)
    if not payment_method:
        raise AppError(
            status=404,
            code="payment_method_not_found",
            title="Payment method not found",
            detail="Payment method not found",
        )

    return PaymentMethodResponse(
        id=payment_method.id,
        billing_account_id=payment_method.billing_account_id,
        provider=payment_method.provider,
        type=payment_method.type,
        brand=payment_method.brand,
        last4=payment_method.last4,
        expiry_month=payment_method.expiry_month,
        expiry_year=payment_method.expiry_year,
        bank_name=payment_method.bank_name,
        is_default=payment_method.is_default,
        status=payment_method.status,
        created_at=payment_method.created_at.isoformat(),
        updated_at=payment_method.updated_at.isoformat(),
    )


@router.patch("/payment-methods/{payment_method_id}", response_model=PaymentMethodResponse)
def update_payment_method(
    payment_method_id: UUID,
    request: Request,
    method_data: PaymentMethodUpdateRequest,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentMethodResponse:
    """Update a payment method."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot update payment methods",
        )

    payment_method = payment_service._session.get(PaymentMethod, payment_method_id)
    if not payment_method:
        raise AppError(
            status=404,
            code="payment_method_not_found",
            title="Payment method not found",
            detail="Payment method not found",
        )

    if method_data.is_default is not None:
        if method_data.is_default:
            # Unset other defaults
            payment_service._session.execute(
                sa.update(PaymentMethod)
                .where(
                    PaymentMethod.billing_account_id == payment_method.billing_account_id,
                    PaymentMethod.is_default.is_(True),
                )
                .values(is_default=False)
            )
        payment_method.is_default = method_data.is_default

    if method_data.status is not None:
        payment_method.status = method_data.status

    payment_method.updated_at = datetime.now(UTC)
    payment_service._session.flush()

    return PaymentMethodResponse(
        id=payment_method.id,
        billing_account_id=payment_method.billing_account_id,
        provider=payment_method.provider,
        type=payment_method.type,
        brand=payment_method.brand,
        last4=payment_method.last4,
        expiry_month=payment_method.expiry_month,
        expiry_year=payment_method.expiry_year,
        bank_name=payment_method.bank_name,
        is_default=payment_method.is_default,
        status=payment_method.status,
        created_at=payment_method.created_at.isoformat(),
        updated_at=payment_method.updated_at.isoformat(),
    )


@router.delete("/payment-methods/{payment_method_id}", response_model=dict[str, bool])
def remove_payment_method(
    payment_method_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, bool]:
    """Remove a payment method."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.delete",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot remove payment methods",
        )

    success = payment_service.remove_payment_method(
        billing_account_id=tenant.organization_id,
        payment_method_id=payment_method_id,
    )

    return {"removed": success}


@router.post(
    "/payment-methods/{payment_method_id}/set-default", response_model=PaymentMethodResponse
)
def set_default_payment_method(
    payment_method_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentMethodResponse:
    """Set a payment method as default."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment_method.update",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot set default payment method",
        )

    payment_method = payment_service.set_default_payment_method(
        billing_account_id=tenant.organization_id,
        payment_method_id=payment_method_id,
    )

    return PaymentMethodResponse(
        id=payment_method.id,
        billing_account_id=payment_method.billing_account_id,
        provider=payment_method.provider,
        type=payment_method.type,
        brand=payment_method.brand,
        last4=payment_method.last4,
        expiry_month=payment_method.expiry_month,
        expiry_year=payment_method.expiry_year,
        bank_name=payment_method.bank_name,
        is_default=payment_method.is_default,
        status=payment_method.status,
        created_at=payment_method.created_at.isoformat(),
        updated_at=payment_method.updated_at.isoformat(),
    )


# =========================================================================
# PAYMENT INTENTS & PROCESSING
# =========================================================================


@router.post("/payments/intent", response_model=PaymentAttemptResponse, status_code=201)
def create_payment_intent(
    request: Request,
    intent_data: PaymentIntentCreateRequest,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentAttemptResponse:
    """Create a payment intent."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create payment intents",
        )

    # Get billing account for organization

    attempt = payment_service.create_payment_intent(
        billing_account_id=tenant.organization_id,
        amount=intent_data.amount,
        currency=intent_data.currency,
        invoice_id=intent_data.invoice_id,
        subscription_id=intent_data.subscription_id,
        payment_method_id=intent_data.payment_method_id,
        idempotency_key=intent_data.idempotency_key,
        description=intent_data.description,
        metadata=intent_data.metadata,
    )

    return PaymentAttemptResponse(
        id=attempt.id,
        billing_account_id=attempt.billing_account_id,
        subscription_id=attempt.subscription_id,
        invoice_id=attempt.invoice_id,
        amount=str(attempt.amount),
        currency=attempt.currency,
        provider=attempt.provider,
        provider_payment_id=attempt.provider_payment_id,
        provider_transaction_id=attempt.provider_transaction_id,
        provider_payment_method_id=attempt.provider_payment_method_id,
        status=attempt.status,
        failure_code=attempt.failure_code,
        failure_message=attempt.failure_message,
        failure_reason=attempt.failure_reason,
        idempotency_key=attempt.idempotency_key,
        initiated_at=attempt.initiated_at.isoformat(),
        authorized_at=attempt.authorized_at.isoformat() if attempt.authorized_at else None,
        captured_at=attempt.captured_at.isoformat() if attempt.captured_at else None,
        settled_at=attempt.settled_at.isoformat() if attempt.settled_at else None,
        failed_at=attempt.failed_at.isoformat() if attempt.failed_at else None,
        completed_at=attempt.completed_at.isoformat() if attempt.completed_at else None,
        is_retry=attempt.is_retry,
        parent_attempt_id=attempt.parent_attempt_id,
        retry_number=attempt.retry_number,
        created_at=attempt.created_at.isoformat(),
        updated_at=attempt.updated_at.isoformat(),
    )


@router.post("/payments/{attempt_id}/process", response_model=PaymentAttemptResponse)
def process_payment(
    attempt_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentAttemptResponse:
    """Process a payment attempt."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment.process",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot process payments",
        )

    attempt = payment_service.process_payment(attempt_id)

    return PaymentAttemptResponse(
        id=attempt.id,
        billing_account_id=attempt.billing_account_id,
        subscription_id=attempt.subscription_id,
        invoice_id=attempt.invoice_id,
        amount=str(attempt.amount),
        currency=attempt.currency,
        provider=attempt.provider,
        provider_payment_id=attempt.provider_payment_id,
        provider_transaction_id=attempt.provider_transaction_id,
        provider_payment_method_id=attempt.provider_payment_method_id,
        status=attempt.status,
        failure_code=attempt.failure_code,
        failure_message=attempt.failure_message,
        failure_reason=attempt.failure_reason,
        idempotency_key=attempt.idempotency_key,
        initiated_at=attempt.initiated_at.isoformat(),
        authorized_at=attempt.authorized_at.isoformat() if attempt.authorized_at else None,
        captured_at=attempt.captured_at.isoformat() if attempt.captured_at else None,
        settled_at=attempt.settled_at.isoformat() if attempt.settled_at else None,
        failed_at=attempt.failed_at.isoformat() if attempt.failed_at else None,
        completed_at=attempt.completed_at.isoformat() if attempt.completed_at else None,
        is_retry=attempt.is_retry,
        parent_attempt_id=attempt.parent_attempt_id,
        retry_number=attempt.retry_number,
        created_at=attempt.created_at.isoformat(),
        updated_at=attempt.updated_at.isoformat(),
    )


@router.get("/payments/{attempt_id}", response_model=PaymentAttemptResponse)
def get_payment_attempt(
    attempt_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> PaymentAttemptResponse:
    """Get a payment attempt by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read payment attempts",
        )

    attempt = payment_service._session.get(PaymentAttempt, attempt_id)
    if not attempt:
        raise AppError(
            status=404,
            code="payment_attempt_not_found",
            title="Payment attempt not found",
            detail="Payment attempt not found",
        )

    return PaymentAttemptResponse(
        id=attempt.id,
        billing_account_id=attempt.billing_account_id,
        subscription_id=attempt.subscription_id,
        invoice_id=attempt.invoice_id,
        amount=str(attempt.amount),
        currency=attempt.currency,
        provider=attempt.provider,
        provider_payment_id=attempt.provider_payment_id,
        provider_transaction_id=attempt.provider_transaction_id,
        provider_payment_method_id=attempt.provider_payment_method_id,
        status=attempt.status,
        failure_code=attempt.failure_code,
        failure_message=attempt.failure_message,
        failure_reason=attempt.failure_reason,
        idempotency_key=attempt.idempotency_key,
        initiated_at=attempt.initiated_at.isoformat(),
        authorized_at=attempt.authorized_at.isoformat() if attempt.authorized_at else None,
        captured_at=attempt.captured_at.isoformat() if attempt.captured_at else None,
        settled_at=attempt.settled_at.isoformat() if attempt.settled_at else None,
        failed_at=attempt.failed_at.isoformat() if attempt.failed_at else None,
        completed_at=attempt.completed_at.isoformat() if attempt.completed_at else None,
        is_retry=attempt.is_retry,
        parent_attempt_id=attempt.parent_attempt_id,
        retry_number=attempt.retry_number,
        created_at=attempt.created_at.isoformat(),
        updated_at=attempt.updated_at.isoformat(),
    )


@router.get(
    "/billing-accounts/{billing_account_id}/payments", response_model=list[PaymentAttemptResponse]
)
def list_payments(
    billing_account_id: UUID,
    request: Request,
    status: str | None = Query(
        None,
        pattern="^(initiated|pending|authorized|captured|processing|settled|failed|refunded|cancelled|disputed)$",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[PaymentAttemptResponse]:
    """List payment attempts for a billing account."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.payment.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read payment attempts",
        )

    # Filter by billing account
    attempts = payment_service._session.scalars(
        select(PaymentAttempt)
        .where(
            PaymentAttempt.billing_account_id == billing_account_id,
        )
        .order_by(PaymentAttempt.initiated_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    if status:
        attempts = [a for a in attempts if a.status == status]

    return [
        PaymentAttemptResponse(
            id=a.id,
            billing_account_id=a.billing_account_id,
            subscription_id=a.subscription_id,
            invoice_id=a.invoice_id,
            amount=str(a.amount),
            currency=a.currency,
            provider=a.provider,
            provider_payment_id=a.provider_payment_id,
            provider_transaction_id=a.provider_transaction_id,
            provider_payment_method_id=a.provider_payment_method_id,
            status=a.status,
            failure_code=a.failure_code,
            failure_message=a.failure_message,
            failure_reason=a.failure_reason,
            idempotency_key=a.idempotency_key,
            initiated_at=a.initiated_at.isoformat(),
            authorized_at=a.authorized_at.isoformat() if a.authorized_at else None,
            captured_at=a.captured_at.isoformat() if a.captured_at else None,
            settled_at=a.settled_at.isoformat() if a.settled_at else None,
            failed_at=a.failed_at.isoformat() if a.failed_at else None,
            completed_at=a.completed_at.isoformat() if a.completed_at else None,
            is_retry=a.is_retry,
            parent_attempt_id=a.parent_attempt_id,
            retry_number=a.retry_number,
            created_at=a.created_at.isoformat(),
            updated_at=a.updated_at.isoformat(),
        )
        for a in attempts
    ]


# =========================================================================
# REFUNDS
# =========================================================================


@router.post("/refunds", response_model=RefundResponse, status_code=201)
def create_refund(
    request: Request,
    refund_data: RefundCreateRequest,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> RefundResponse:
    """Create a refund for a payment."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.refund.create",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot create refunds",
        )

    refund = payment_service.create_refund(
        payment_attempt_id=refund_data.payment_attempt_id,
        amount=refund_data.amount,
        reason=refund_data.reason,
        description=refund_data.description,
    )

    return RefundResponse(
        id=refund.id,
        payment_attempt_id=refund.payment_attempt_id,
        invoice_id=refund.invoice_id,
        credit_note_id=refund.credit_note_id,
        amount=str(refund.amount),
        currency=refund.currency,
        reason=refund.reason,
        description=refund.description,
        provider_refund_id=refund.provider_refund_id,
        status=refund.status,
        failure_reason=refund.failure_reason,
        initiated_at=refund.initiated_at.isoformat(),
        processed_at=refund.processed_at.isoformat() if refund.processed_at else None,
        completed_at=refund.completed_at.isoformat() if refund.completed_at else None,
    )


@router.get("/refunds", response_model=list[RefundResponse])
def list_refunds(
    request: Request,
    payment_attempt_id: UUID | None = Query(None),
    invoice_id: UUID | None = Query(None),
    status: str | None = Query(None, pattern="^(pending|processing|succeeded|failed|cancelled)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[RefundResponse]:
    """List refunds."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.refund.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read refunds",
        )

    refunds = payment_service.list_refunds(
        payment_attempt_id=payment_attempt_id,
        invoice_id=invoice_id,
        status=status,
        limit=limit,
        offset=offset,
    )

    return [
        RefundResponse(
            id=r.id,
            payment_attempt_id=r.payment_attempt_id,
            invoice_id=r.invoice_id,
            credit_note_id=r.credit_note_id,
            amount=str(r.amount),
            currency=r.currency,
            reason=r.reason,
            description=r.description,
            provider_refund_id=r.provider_refund_id,
            status=r.status,
            failure_reason=r.failure_reason,
            initiated_at=r.initiated_at.isoformat(),
            processed_at=r.processed_at.isoformat() if r.processed_at else None,
            completed_at=r.completed_at.isoformat() if r.completed_at else None,
        )
        for r in refunds
    ]


@router.get("/refunds/{refund_id}", response_model=RefundResponse)
def get_refund(
    refund_id: UUID,
    request: Request,
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> RefundResponse:
    """Get a refund by ID."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.refund.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read refunds",
        )

    refund = payment_service.get_refund(refund_id)
    if not refund:
        raise AppError(
            status=404,
            code="refund_not_found",
            title="Refund not found",
            detail="Refund not found",
        )

    return RefundResponse(
        id=refund.id,
        payment_attempt_id=refund.payment_attempt_id,
        invoice_id=refund.invoice_id,
        credit_note_id=refund.credit_note_id,
        amount=str(refund.amount),
        currency=refund.currency,
        reason=refund.reason,
        description=refund.description,
        provider_refund_id=refund.provider_refund_id,
        status=refund.status,
        failure_reason=refund.failure_reason,
        initiated_at=refund.initiated_at.isoformat(),
        processed_at=refund.processed_at.isoformat() if refund.processed_at else None,
        completed_at=refund.completed_at.isoformat() if refund.completed_at else None,
    )


# =========================================================================
# BILLING LEDGER
# =========================================================================


@router.get("/admin/ledger", response_model=list[LedgerEntryResponse])
def get_ledger_entries(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    entry_type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> list[LedgerEntryResponse]:
    """Get billing ledger entries."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.ledger.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read billing ledger",
        )

    org_id = organization_id or tenant.organization_id

    entries = payment_service.get_ledger_entries(
        organization_id=org_id,
        start_date=start_date,
        end_date=end_date,
        entry_type=entry_type,
        limit=limit,
        offset=offset,
    )

    return [
        LedgerEntryResponse(
            id=e.id,
            organization_id=e.organization_id,
            entry_type=e.entry_type,
            amount=str(e.amount),
            currency=e.currency,
            direction=e.direction,
            reference_id=e.reference_id,
            reference_type=e.reference_type,
            description=e.description,
            balance_after=str(e.balance_after),
            created_at=e.created_at.isoformat(),
        )
        for e in entries
    ]


@router.get("/admin/balance", response_model=dict[str, str])
def get_account_balance(
    request: Request,
    organization_id: UUID | None = Query(None),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> dict[str, str]:
    """Get account balance for organization."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.ledger.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot read account balance",
        )

    org_id = organization_id or tenant.organization_id
    balance = payment_service.get_account_balance(org_id)

    return {"balance": str(balance), "currency": "INR"}


@router.get("/admin/reconciliation", response_model=ReconciliationReportResponse)
def get_reconciliation_report(
    request: Request,
    organization_id: UUID | None = Query(None),
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_session),
    payment_service: PaymentService = Depends(get_payment_service),
    auth_service: AuthorizationService = Depends(get_auth_service),
) -> ReconciliationReportResponse:
    """Get reconciliation report for organization."""
    tenant = _tenant_context(request, db)

    if not auth_service.has_capability(
        user_id=tenant.user_id,
        organization_id=tenant.organization_id,
        capability="billing.reconciliation.read",
    ):
        raise AppError(
            status=403,
            code="permission_denied",
            title="Permission denied",
            detail="Cannot access reconciliation report",
        )

    org_id = organization_id or tenant.organization_id
    report = payment_service.get_reconciliation_report(org_id, start_date, end_date)

    return ReconciliationReportResponse(
        total_debits=str(report["total_debits"]),
        total_credits=str(report["total_credits"]),
        by_type={
            k: {"debits": str(v["debits"]), "credits": str(v["credits"])}
            for k, v in report["by_type"].items()
        },
        net=str(report["net"]),
    )


def get_payment_service(
    db: Session = Depends(get_session),
) -> PaymentService:
    return PaymentService(db)
