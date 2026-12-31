"""Email Provider Webhook Endpoints.

P18-018 — Email Delivery Tracking & Provider Webhooks.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from invoicetruth.db.session import get_session
from invoicetruth.notifications.service.email_delivery_service import EmailDeliveryService

router = APIRouter(prefix="/api/v1/webhooks/email", tags=["email-webhooks"])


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


def get_email_delivery_service(
    db: Session = Depends(get_session),
) -> EmailDeliveryService:
    return EmailDeliveryService(db)


# =============================================================================
# PROVIDER WEBHOOK ENDPOINTS
# =============================================================================


@router.post("/ses", response_model=WebhookResponse)
async def ses_webhook(
    request: Request,
    x_amz_sns_message_type: str | None = Header(None, alias="x-amz-sns-message-type"),
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Handle Amazon SES/SNS webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = email_delivery_service.process_webhook(
            provider_name="ses",
            payload=payload,
            headers=headers,
        )

        return WebhookResponse(
            status="ok",
            processed=len(result),
            errors=0,
        )
    except Exception:
        # Log error but return 200 to prevent retries for non-retryable errors
        return WebhookResponse(
            status="error",
            processed=0,
            errors=1,
        )


@router.post("/resend", response_model=WebhookResponse)
async def resend_webhook(
    request: Request,
    svix_signature: str | None = Header(None, alias="svix-signature"),
    svix_timestamp: str | None = Header(None, alias="svix-timestamp"),
    svix_id: str | None = Header(None, alias="svix-id"),
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Handle Resend webhook (via Svix)."""
    payload = await request.body()
    headers = {
        "svix-signature": svix_signature or "",
        "svix-timestamp": svix_timestamp or "",
        "svix-id": svix_id or "",
    }

    try:
        result = email_delivery_service.process_webhook(
            provider_name="resend",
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


@router.post("/postmark", response_model=WebhookResponse)
async def postmark_webhook(
    request: Request,
    x_postmark_signature: str | None = Header(None, alias="x-postmark-signature"),
    x_postmark_webhook_token: str | None = Header(None, alias="x-postmark-webhook-token"),
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Handle Postmark webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = email_delivery_service.process_webhook(
            provider_name="postmark",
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


@router.post("/sendgrid", response_model=WebhookResponse)
async def sendgrid_webhook(
    request: Request,
    x_twilio_email_event_webhook_signature: str | None = Header(
        None, alias="x-twilio-email-event-webhook-signature"
    ),
    x_twilio_email_event_webhook_timestamp: str | None = Header(
        None, alias="x-twilio-email-event-webhook-timestamp"
    ),
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Handle SendGrid webhook."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = email_delivery_service.process_webhook(
            provider_name="sendgrid",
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


@router.post("/smtp", response_model=WebhookResponse)
async def smtp_webhook(
    request: Request,
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Handle generic SMTP webhook (if supported by provider)."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = email_delivery_service.process_webhook(
            provider_name="smtp",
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


# Generic webhook endpoint for providers not explicitly handled
@router.post("/{provider}", response_model=WebhookResponse)
async def generic_provider_webhook(
    provider: str,
    request: Request,
    email_delivery_service: EmailDeliveryService = Depends(get_email_delivery_service),
) -> WebhookResponse:
    """Generic webhook endpoint for any provider."""
    payload = await request.body()
    headers = dict(request.headers)

    try:
        result = email_delivery_service.process_webhook(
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
