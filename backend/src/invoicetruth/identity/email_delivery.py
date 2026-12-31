from __future__ import annotations

import smtplib
from email.message import EmailMessage

from invoicetruth.core.config import Environment, Settings


def deliver_verification_email(
    *, settings: Settings, recipient: str, verification_url: str
) -> bool:
    """Send a verification message through configured SMTP; return False if absent."""
    if not settings.email_smtp_host or not settings.email_from_address:
        return False
    message = EmailMessage()
    message["Subject"] = "Verify your InvoiceTruth email address"
    message["From"] = settings.email_from_address
    message["To"] = recipient
    message.set_content(
        "Use this one-time link to verify your InvoiceTruth email address. "
        "It expires in 30 minutes.\n\n" + verification_url
    )
    with smtplib.SMTP(settings.email_smtp_host, settings.email_smtp_port, timeout=10) as smtp:
        if settings.email_smtp_starttls:
            smtp.starttls()
        if settings.email_smtp_username:
            smtp.login(settings.email_smtp_username, settings.email_smtp_password)
        smtp.send_message(message)
    return True


def deliver_security_alert(
    *, settings: Settings, recipient: str, route: str, trace_id: str, retry_after: int
) -> bool:
    """Deliver a rate-limit alert without including credentials or client addresses."""
    if not settings.email_smtp_host or not settings.email_from_address or not recipient:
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
    with smtplib.SMTP(settings.email_smtp_host, settings.email_smtp_port, timeout=10) as smtp:
        if settings.email_smtp_starttls:
            smtp.starttls()
        if settings.email_smtp_username:
            smtp.login(settings.email_smtp_username, settings.email_smtp_password)
        smtp.send_message(message)
    return True


def local_verification_link_allowed(settings: Settings) -> bool:
    return settings.environment is Environment.DEVELOPMENT
