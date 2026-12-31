"""Billing Webhooks API Routes.

P19-034 — Payment Webhook & Transaction Processing.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.billing.service.payment_service import PaymentService
from invoicetruth.db.session import get_session

router = APIRouter(prefix="/api/v1/webhooks/billing", tags=["billing-webhooks"])


# =============================================================================
# SCHEMAS
# =============================================================================


class WebhookResponse(BaseModel):
    status: str
    processed: int
    errors: int


# =============================================================================
# DEPENDENCIES
# =============================================================================


def get_payment_service(
    db: Session = Depends(get_session),
) -> PaymentService:
    return PaymentService(db)


# =============================================================================
# PROVIDER WEBHOOK ENDPOINTS
# =============================================================================

router = APIRouter(prefix="/api/v1/webhooks/billing", tags=["billing-webhooks"])


@router.post("/razorpay", response_model=WebhookResponse)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(None, alias="x-razorpay-signature"),
    payment_service: PaymentService = Depends(lambda db=Depends(get_session): PaymentService(db)),
) -> WebhookResponse:
    """Handle Razorpay webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = payment_service.process_webhook(
            provider_name="razorpay",
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=result.get("processed", 0),
            errors=result.get("errors", 0),
        )
    except Exception:
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )


@router.post("/cashfree", response_model=WebhookResponse)
async def cashfree_webhook(
    request: Request,
    payment_service: PaymentService = Depends(lambda db=Depends(get_session): PaymentService(db)),
) -> WebhookResponse:
    """Handle Cashfree webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = payment_service.process_webhook(
            provider_name="cashfree",
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=len(result),
            errors=0,
        )
    except Exception:
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )


@router.post("/stripe", response_model=WebhookResponse)
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(None, alias="stripe-signature"),
    payment_service: PaymentService = Depends(lambda db=Depends(get_session): PaymentService(db)),
) -> WebhookResponse:
    """Handle Stripe webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = payment_service.process_webhook(
            provider_name="stripe",
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=len(result),
            errors=0,
        )
    except Exception:
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )


@router.post("/paypal", response_model=WebhookResponse)
async def paypal_webhook(
    request: Request,
    payment_service: PaymentService = Depends(lambda db=Depends(get_session): PaymentService(db)),
) -> WebhookResponse:
    """Handle PayPal webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = payment_service.process_webhook(
            provider_name="paypal",
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=len(result),
            errors=0,
        )
    except Exception:
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )


# Generic webhook endpoint for any provider
@router.post("/{provider}", response_model=WebhookResponse)
async def generic_provider_webhook(
    provider: str,
    request: Request,
    payment_service: PaymentService = Depends(lambda db=Depends(get_session): PaymentService(db)),
) -> WebhookResponse:
    """Generic webhook endpoint for any provider."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = payment_service.process_webhook(
            provider_name=provider,
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=len(result),
            errors=0,
        )
    except Exception:
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )
