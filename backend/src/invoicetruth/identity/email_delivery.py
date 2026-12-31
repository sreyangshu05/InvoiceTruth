from __future__ import annotations

import smtplib
from email.message import EmailMessage

import httpx

from invoicetruth.core.config import Environment, Settings


def _deliver_message(*, settings: Settings, message: EmailMessage) -> bool:
    if settings.email_provider in {"smtp2go_api", "resend_api"}:
        if not settings.email_api_key:
            return False
        if settings.email_provider == "resend_api":
            response = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.email_api_key}"},
                json={
                    "from": str(message["From"]),
                    "to": [str(message["To"])],
                    "subject": str(message["Subject"]),
                    "text": message.get_content(),
                },
                timeout=10,
            )
            response.raise_for_status()
            if not response.json().get("id"):
                raise RuntimeError("Email provider did not accept the message")
            return True
        response = httpx.post(
            "https://api.smtp2go.com/v3/email/send",
            headers={"X-Smtp2go-Api-Key": settings.email_api_key},
            json={
                "sender": str(message["From"]),
                "to": [str(message["To"])],
                "subject": str(message["Subject"]),
                "text_body": message.get_content(),
            },
            timeout=10,
        )
        response.raise_for_status()
        result = response.json().get("data", {})
        if result.get("failed", 0) or not result.get("succeeded", 0):
            raise RuntimeError("Email provider rejected the message")
        return True

    if not settings.email_smtp_host:
        return False
    with smtplib.SMTP(settings.email_smtp_host, settings.email_smtp_port, timeout=10) as smtp:
        if settings.email_smtp_starttls:
            smtp.starttls()
        if settings.email_smtp_username:
            smtp.login(settings.email_smtp_username, settings.email_smtp_password)
        smtp.send_message(message)
    return True


def deliver_verification_email(
    *, settings: Settings, recipient: str, verification_url: str
) -> bool:
    """Send a verification email through the configured provider."""
    if not settings.email_from_address:
        return False
    message = EmailMessage()
    message["Subject"] = "Verify your InvoiceTruth email address"
    message["From"] = settings.email_from_address
    message["To"] = recipient
    message.set_content(
        "Use this one-time link to verify your InvoiceTruth email address. "
        "It expires in 30 minutes.\n\n" + verification_url
    )
    return _deliver_message(settings=settings, message=message)


def deliver_security_alert(
    *, settings: Settings, recipient: str, route: str, trace_id: str, retry_after: int
) -> bool:
    """Deliver a rate-limit alert without including credentials or client addresses."""
    if not settings.email_from_address or not recipient:
        return False
    message = EmailMessage()
    message["Subject"] = "InvoiceTruth security alert: authentication requests limited"
    message["From"] = settings.email_from_address
    message["To"] = recipient
    message.set_content(
        "InvoiceTruth blocked an authentication endpoint after its configured request budget "
        "was exceeded.\n\n"
        f"Route: {route}\n"
        f"Trace ID: {trace_id}\n"
        f"Retry window: about {retry_after} seconds\n\n"
        "The alert contains no credentials, tokens, or client IP address."
    )
    return _deliver_message(settings=settings, message=message)


def local_verification_link_allowed(settings: Settings) -> bool:
    return settings.environment is Environment.DEVELOPMENT
