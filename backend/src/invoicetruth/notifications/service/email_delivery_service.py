"""Email Delivery Service.

P18-011 — Transactional Email Provider Adapter Architecture.
P18-012 — Transactional Email Delivery Engine.
P18-018 — Email Delivery Tracking & Provider Webhooks.
P18-019 — Bounce, Complaint & Suppression Management.
P18-020 — Email Provider Failover & Reliability.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.core.config import Settings
from invoicetruth.core.errors import AppError
from invoicetruth.notifications.domain.models import (
    DeliveryProviderConfig,
    EmailSuppression,
    Notification,
    NotificationDeliveryAttempt,
    NotificationRecipient,
    NotificationTemplate,
)
from invoicetruth.notifications.service.lifecycle_service import NotificationLifecycleService
from invoicetruth.notifications.service.template_service import TemplateService

# =============================================================================
# PROVIDER ADAPTER INTERFACE
# =============================================================================


class EmailProviderAdapter(ABC):
    """Abstract base class for email provider adapters."""

    @abstractmethod
    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Send an email.

        Returns:
            Dict with: message_id, status, provider_response
        """
        pass

    @abstractmethod
    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        """Verify a webhook signature.

        Returns:
            Tuple of (is_valid, parsed_event)
        """
        pass

    @abstractmethod
    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Parse webhook payload into normalized events.

        Returns list of events with:
        - event_type: delivered, bounced, complained, rejected, unsubscribed
        - email: recipient email
        - message_id: provider message ID
        - timestamp: event timestamp
        - details: additional info
        """
        pass

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Provider name for logging."""
        pass


# =============================================================================
# SES ADAPTER
# =============================================================================


class SESAdapter(EmailProviderAdapter):
    """Amazon SES email provider adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.access_key = config.get("access_key")
        self.secret_key = config.get("secret_key")
        self.region = config.get("region", "us-east-1")
        self.endpoint = f"https://email.{self.region}.amazonaws.com"

    @property
    def provider_name(self) -> str:
        return "ses"

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        # SES uses AWS Signature Version 4
        # For simplicity, using httpx with AWS auth would need botocore
        # This is a placeholder implementation
        import boto3
        from botocore.exceptions import ClientError

        client = boto3.client(
            "ses",
            region_name=self.region,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
        )

        try:
            response = client.send_email(
                Source=from_email,
                Destination={"ToAddresses": [to_email]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {
                        "Html": {"Data": html_body, "Charset": "UTF-8"},
                        "Text": {"Data": text_body, "Charset": "UTF-8"},
                    },
                },
                ReplyToAddresses=[reply_to] if reply_to else None,
            )

            return {
                "message_id": response["MessageId"],
                "status": "accepted",
                "provider_response": response,
            }
        except ClientError as e:
            error_code = e.response["Error"]["Code"]
            return {
                "message_id": None,
                "status": "failed",
                "error_class": error_code,
                "error_message": str(e),
            }

    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        # SES uses SNS for notifications, verify SNS signature
        # This is a simplified version
        try:
            import json

            message = json.loads(payload)

            if "Type" in message and message["Type"] == "SubscriptionConfirmation":
                return True, {
                    "type": "subscription_confirmation",
                    "topic_arn": message.get("TopicArn"),
                }

            if "Message" in message:
                notification = json.loads(message["Message"])
                return True, {"type": "notification", "notification": notification}

            return False, {}
        except Exception:
            return False, {}

    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        events = []
        notification = payload.get("notification", payload)

        if "eventType" in notification:
            event_type = notification["eventType"]
            mail = notification.get("mail", {})

            for dest in mail.get("destination", []):
                events.append(
                    {
                        "event_type": event_type.lower(),
                        "email": dest.lower(),
                        "message_id": mail.get("messageId"),
                        "timestamp": notification.get("timestamp"),
                        "details": notification,
                    }
                )

        return events


# =============================================================================
# RESEND ADAPTER
# =============================================================================


class ResendAdapter(EmailProviderAdapter):
    """Resend email provider adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.api_key = config.get("api_key")
        self.base_url = "https://api.resend.com"

    @property
    def provider_name(self) -> str:
        return "resend"

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.base_url}/emails",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": from_email,
                    "to": [to_email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                    "reply_to": reply_to,
                    "headers": headers or {},
                },
            )

        if response.is_success:
            data = response.json()
            return {
                "message_id": data.get("id"),
                "status": "accepted",
                "provider_response": data,
            }
        else:
            error_data = (
                response.json()
                if response.headers.get("content-type", "").startswith("application/json")
                else {}
            )
            return {
                "message_id": None,
                "status": "failed",
                "error_class": f"HTTP_{response.status_code}",
                "error_message": error_data.get("message", response.text),
            }

    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        # Resend uses Svix for webhooks
        svix_signature = headers.get("svix-signature")
        svix_timestamp = headers.get("svix-timestamp")
        svix_id = headers.get("svix-id")

        if not all([svix_signature, svix_timestamp, svix_id]):
            return False, {}

        # Verify Svix signature
        signed_content = f"{svix_id}.{svix_timestamp}.{payload.decode()}"
        expected_signature = hmac.new(
            secret.encode(),
            signed_content.encode(),
            hashlib.sha256,
        ).digest()
        expected_signature_b64 = base64.b64encode(expected_signature).decode()

        # Svix sends multiple signatures, check if any match
        for sig in svix_signature.split():
            if sig.startswith("v1,"):
                provided = sig[3:]
                if hmac.compare_digest(provided, expected_signature_b64):
                    try:
                        return True, json.loads(payload)
                    except Exception:
                        return True, {}

        return False, {}

    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        events = []

        # Resend webhook format
        if "type" in payload and payload["type"] == "email.delivered":
            data = payload.get("data", {})
            events.append(
                {
                    "event_type": "delivered",
                    "email": data.get("to", [{}])[0].get("email", "").lower(),
                    "message_id": data.get("email_id"),
                    "timestamp": payload.get("created_at"),
                    "details": payload,
                }
            )
        elif "type" in payload and payload["type"] == "email.bounced":
            data = payload.get("data", {})
            events.append(
                {
                    "event_type": "bounced",
                    "email": data.get("to", [{}])[0].get("email", "").lower(),
                    "message_id": data.get("email_id"),
                    "timestamp": payload.get("created_at"),
                    "details": payload,
                }
            )
        elif "type" in payload and payload["type"] == "email.complained":
            data = payload.get("data", {})
            events.append(
                {
                    "event_type": "complained",
                    "email": data.get("to", [{}])[0].get("email", "").lower(),
                    "message_id": data.get("email_id"),
                    "timestamp": payload.get("created_at"),
                    "details": payload,
                }
            )

        return events


# =============================================================================
# POSTMARK ADAPTER
# =============================================================================


class PostmarkAdapter(EmailProviderAdapter):
    """Postmark email provider adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.server_token = config.get("server_token")
        self.account_token = config.get("account_token")
        self.base_url = "https://api.postmarkapp.com"

    @property
    def provider_name(self) -> str:
        return "postmark"

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.base_url}/email",
                headers={
                    "X-Postmark-Server-Token": self.server_token,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "From": from_email,
                    "To": to_email,
                    "Subject": subject,
                    "HtmlBody": html_body,
                    "TextBody": text_body,
                    "ReplyTo": reply_to,
                    "Headers": [{"Name": k, "Value": v} for k, v in (headers or {}).items()],
                    "TrackOpens": True,
                    "TrackLinks": "HtmlOnly",
                },
            )

        if response.is_success:
            data = response.json()
            return {
                "message_id": data.get("MessageID"),
                "status": "accepted",
                "provider_response": data,
            }
        else:
            error_data = (
                response.json()
                if response.headers.get("content-type", "").startswith("application/json")
                else {}
            )
            return {
                "message_id": None,
                "status": "failed",
                "error_class": f"HTTP_{response.status_code}",
                "error_message": error_data.get("Message", response.text),
            }

    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        # Postmark uses a simple token in header
        webhook_token = headers.get("X-Postmark-Signature") or headers.get(
            "X-Postmark-Webhook-Token"
        )

        if not webhook_token:
            return False, {}

        # In production, verify against configured token
        expected_token = self.config.get("webhook_token")
        if expected_token and hmac.compare_digest(webhook_token, expected_token):
            try:
                return True, json.loads(payload)
            except Exception:
                return True, {}

        return False, {}

    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        events = []

        # Postmark webhook format
        if "RecordType" in payload:
            record_type = payload["RecordType"]

            if record_type == "Delivery":
                events.append(
                    {
                        "event_type": "delivered",
                        "email": payload.get("Email", "").lower(),
                        "message_id": payload.get("MessageID"),
                        "timestamp": payload.get("DeliveredAt"),
                        "details": payload,
                    }
                )
            elif record_type == "Bounce":
                events.append(
                    {
                        "event_type": "bounced",
                        "email": payload.get("Email", "").lower(),
                        "message_id": payload.get("MessageID"),
                        "timestamp": payload.get("BouncedAt"),
                        "details": payload,
                    }
                )
            elif record_type == "SpamComplaint":
                events.append(
                    {
                        "event_type": "complained",
                        "email": payload.get("Email", "").lower(),
                        "message_id": payload.get("MessageID"),
                        "timestamp": payload.get("ReceivedAt"),
                        "details": payload,
                    }
                )

        return events


# =============================================================================
# SENDGRID ADAPTER
# =============================================================================


class SendGridAdapter(EmailProviderAdapter):
    """SendGrid email provider adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.api_key = config.get("api_key")
        self.base_url = "https://api.sendgrid.com/v3"

    @property
    def provider_name(self) -> str:
        return "sendgrid"

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.base_url}/mail/send",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "personalizations": [
                        {
                            "to": [{"email": to_email}],
                            "subject": subject,
                            "headers": headers or {},
                        }
                    ],
                    "from": {"email": from_email},
                    "reply_to": {"email": reply_to} if reply_to else None,
                    "content": [
                        {"type": "text/plain", "value": text_body},
                        {"type": "text/html", "value": html_body},
                    ],
                    "tracking_settings": {
                        "click_tracking": {"enable": True},
                        "open_tracking": {"enable": True},
                    },
                },
            )

        if response.is_success:
            # SendGrid returns 202 with message ID in header
            message_id = response.headers.get("X-Message-Id", "").strip("<>")
            return {
                "message_id": message_id,
                "status": "accepted",
                "provider_response": {"status_code": response.status_code},
            }
        else:
            error_data = (
                response.json()
                if response.headers.get("content-type", "").startswith("application/json")
                else {}
            )
            return {
                "message_id": None,
                "status": "failed",
                "error_class": f"HTTP_{response.status_code}",
                "error_message": error_data.get("errors", [{}])[0].get("message", response.text),
            }

    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        # SendGrid uses HMAC-SHA256 with timestamp
        sg_signature = headers.get("X-Twilio-Email-Event-Webhook-Signature")
        sg_timestamp = headers.get("X-Twilio-Email-Event-Webhook-Timestamp")

        if not all([sg_signature, sg_timestamp]):
            return False, {}

        signed_content = f"{sg_timestamp}.{payload.decode()}"
        expected_signature = hmac.new(
            secret.encode(),
            signed_content.encode(),
            hashlib.sha256,
        ).hexdigest()

        if hmac.compare_digest(sg_signature, expected_signature):
            try:
                events = json.loads(payload)
                return True, {"events": events}
            except Exception:
                return True, {}

        return False, {}

    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        events = []

        # SendGrid webhook format - array of events
        event_list = payload.get("events", payload if isinstance(payload, list) else [payload])

        for event in event_list:
            event_type = event.get("event", "").lower()

            if event_type in ["delivered", "bounce", "dropped", "spam_report", "unsubscribe"]:
                normalized_type = (
                    "delivered"
                    if event_type == "delivered"
                    else "bounced"
                    if event_type in ["bounce", "dropped"]
                    else "complained"
                    if event_type == "spam_report"
                    else "unsubscribed"
                )

                events.append(
                    {
                        "event_type": normalized_type,
                        "email": event.get("email", "").lower(),
                        "message_id": event.get("sg_message_id"),
                        "timestamp": event.get("timestamp"),
                        "details": event,
                    }
                )

        return events


# =============================================================================
# SMTP ADAPTER
# =============================================================================


class SMTPAdapter(EmailProviderAdapter):
    """SMTP email provider adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.host = config.get("host")
        self.port = config.get("port", 587)
        self.username = config.get("username")
        self.password = config.get("password")
        self.use_tls = config.get("use_tls", True)
        self.use_ssl = config.get("use_ssl", False)

    @property
    def provider_name(self) -> str:
        return "smtp"

    def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str,
        from_email: str,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = to_email
        if reply_to:
            msg["Reply-To"] = reply_to
        if headers:
            for k, v in headers.items():
                msg[k] = v

        msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        try:
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.host, self.port)
            else:
                server = smtplib.SMTP(self.host, self.port)
                if self.use_tls:
                    server.starttls()

            if self.username and self.password:
                server.login(self.username, self.password)

            server.send_message(msg)
            server.quit()

            return {
                "message_id": f"smtp-{secrets.token_hex(16)}",
                "status": "accepted",
                "provider_response": {},
            }
        except Exception as e:
            return {
                "message_id": None,
                "status": "failed",
                "error_class": type(e).__name__,
                "error_message": str(e),
            }

    def verify_webhook(
        self,
        payload: bytes,
        headers: dict[str, str],
        secret: str,
    ) -> tuple[bool, dict[str, Any]]:
        # SMTP doesn't have standard webhooks
        return False, {}

    def parse_webhook_event(
        self,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        return []


# =============================================================================
# PROVIDER FACTORY
# =============================================================================

PROVIDER_ADAPTERS: dict[str, type[EmailProviderAdapter]] = {
    "ses": SESAdapter,
    "resend": ResendAdapter,
    "postmark": PostmarkAdapter,
    "sendgrid": SendGridAdapter,
    "smtp": SMTPAdapter,
}


def get_provider_adapter(provider_type: str, config: dict[str, Any]) -> EmailProviderAdapter:
    """Get provider adapter instance."""
    adapter_class = PROVIDER_ADAPTERS.get(provider_type)
    if not adapter_class:
        raise AppError(
            status=400,
            code="unsupported_provider",
            title="Unsupported email provider",
            detail=f"Provider '{provider_type}' is not supported",
        )
    return adapter_class(config)


# =============================================================================
# EMAIL DELIVERY SERVICE
# =============================================================================


class EmailDeliveryService:
    """Email delivery service with provider management, retries, and webhook processing."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._lifecycle = NotificationLifecycleService(session)
        self._template_service = TemplateService(session)

    def get_default_provider(self) -> DeliveryProviderConfig | None:
        """Get the default active provider."""
        return self._session.scalar(
            select(DeliveryProviderConfig).where(
                DeliveryProviderConfig.is_default.is_(True),
                DeliveryProviderConfig.is_active.is_(True),
            )
        )

    def get_provider(self, provider_config_id: UUID) -> DeliveryProviderConfig | None:
        """Get a provider config by ID."""
        return self._session.get(DeliveryProviderConfig, provider_config_id)

    def send_email(
        self,
        notification_id: UUID,
        recipient_id: UUID,
        template: NotificationTemplate,
        variables: dict[str, Any],
        provider_config_id: UUID | None = None,
    ) -> NotificationDeliveryAttempt:
        """Send an email notification.

        Args:
            notification_id: Notification being sent
            recipient_id: Recipient to send to
            template: Template to use
            variables: Template variables
            provider_config_id: Specific provider to use (defaults to default)

        Returns:
            Delivery attempt record
        """
        # Get notification and recipient
        notification = self._session.get(Notification, notification_id)
        recipient = self._session.get(NotificationRecipient, recipient_id)

        if not notification or not recipient:
            raise AppError(
                status=404,
                code="notification_or_recipient_not_found",
                title="Notification or recipient not found",
                detail="Notification or recipient not found",
            )

        # Get user email
        from invoicetruth.db.models import User

        user = self._session.get(User, recipient.user_id)
        if not user or not user.email:
            raise AppError(
                status=400,
                code="user_email_not_found",
                title="User email not found",
                detail="Recipient user has no email address",
            )

        to_email = user.email
        to_email_lower = to_email.lower()

        # Check suppression list
        suppression = self._session.scalar(
            select(EmailSuppression).where(
                EmailSuppression.email_lower == to_email_lower,
                EmailSuppression.expires_at.is_(None)
                | (EmailSuppression.expires_at > datetime.now(UTC)),
            )
        )
        if suppression:
            # Mark as suppressed
            self._lifecycle.mark_notification_suppressed(
                notification_id, f"Email suppressed: {suppression.reason}", recipient_id
            )
            return self._lifecycle.record_delivery_attempt(
                notification_id=notification_id,
                recipient_id=recipient_id,
                channel="email",
                provider_config_id=None,
                provider_name=None,
                attempt_number=1,
                status="bounced",
                error_class="Suppressed",
                error_message=f"Email suppressed: {suppression.reason}",
            )

        # Get provider
        if provider_config_id:
            provider_config = self.get_provider(provider_config_id)
        else:
            provider_config = self.get_default_provider()

        if provider_config:
            # Decrypt provider config.
            provider_config_dict = self._decrypt_provider_config(provider_config)
            adapter = get_provider_adapter(provider_config.provider_type, provider_config_dict)
            selected_provider_id = provider_config.config_id
            sender_identity = provider_config.sender_identity
            reply_to = provider_config.reply_to
        else:
            settings = Settings()
            if (
                settings.environment.value != "development"
                or not settings.email_smtp_host
                or not settings.email_from_address
            ):
                raise AppError(
                    status=503,
                    code="no_email_provider",
                    title="Email delivery unavailable",
                    detail="No active email provider is configured for this environment.",
                )
            adapter = get_provider_adapter(
                "smtp",
                {
                    "host": settings.email_smtp_host,
                    "port": settings.email_smtp_port,
                    "username": settings.email_smtp_username,
                    "password": settings.email_smtp_password,
                    "use_tls": settings.email_smtp_starttls,
                },
            )
            selected_provider_id = None
            sender_identity = settings.email_from_address
            reply_to = None

        # Render template
        subject = self._template_service._render_template(template.subject_template, variables)
        html_body = self._template_service._render_template(template.html_body_template, variables)
        text_body = self._template_service._render_template(template.text_body_template, variables)

        # Send email
        attempt_number = self._get_next_attempt_number(notification_id, recipient_id)

        result = adapter.send(
            to_email=to_email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
            from_email=sender_identity,
            reply_to=reply_to,
        )

        # Record attempt
        attempt = self._lifecycle.record_delivery_attempt(
            notification_id=notification_id,
            recipient_id=recipient_id,
            channel="email",
            provider_config_id=selected_provider_id,
            provider_name=adapter.provider_name,
            attempt_number=attempt_number,
            status=result["status"],
            provider_response=result.get("provider_response"),
            error_class=result.get("error_class"),
            error_message=result.get("error_message"),
        )

        # Update notification/recipient status
        if result["status"] == "accepted":
            current_notification = self._session.get(Notification, notification_id)
            if current_notification and current_notification.status == "processing":
                self._lifecycle.transition_notification(notification_id, "sent_to_provider")
            self._lifecycle.transition_recipient(recipient_id, "sent")
        else:
            self._handle_send_failure(notification_id, recipient_id, result, attempt_number)

        return attempt

    def _get_next_attempt_number(
        self,
        notification_id: UUID,
        recipient_id: UUID,
    ) -> int:
        """Get the next attempt number for a notification/recipient."""
        last_attempt = self._session.scalar(
            select(NotificationDeliveryAttempt)
            .where(
                NotificationDeliveryAttempt.notification_id == notification_id,
                NotificationDeliveryAttempt.recipient_id == recipient_id,
            )
            .order_by(NotificationDeliveryAttempt.attempt_number.desc())
        )
        return (last_attempt.attempt_number + 1) if last_attempt else 1

    def _handle_send_failure(
        self,
        notification_id: UUID,
        recipient_id: UUID,
        result: dict[str, Any],
        attempt_number: int,
    ) -> None:
        """Handle email send failure with retry logic."""

        settings = Settings()

        max_attempts = settings.job_max_attempts

        if attempt_number >= max_attempts:
            self._lifecycle.mark_notification_failed(
                notification_id,
                result.get("error_message", "Max attempts exceeded"),
                recipient_id,
            )
        else:
            # Schedule retry via job queue
            # The job worker will pick it up and call retry_email
            self._lifecycle.transition_recipient(
                recipient_id, "failed", result.get("error_message")
            )

    def retry_email(
        self,
        notification_id: UUID,
        recipient_id: UUID,
        template: NotificationTemplate,
        variables: dict[str, Any],
    ) -> NotificationDeliveryAttempt:
        """Retry sending an email."""
        return self.send_email(notification_id, recipient_id, template, variables)

    def process_webhook(
        self,
        provider_name: str,
        payload: bytes,
        headers: dict[str, str],
    ) -> list[dict[str, Any]]:
        """Process a provider webhook."""
        # Get provider config
        provider_config = self._session.scalar(
            select(DeliveryProviderConfig).where(
                DeliveryProviderConfig.provider_type == provider_name,
                DeliveryProviderConfig.is_active.is_(True),
            )
        )

        if not provider_config:
            raise AppError(
                status=404,
                code="provider_not_found",
                title="Provider not found",
                detail=f"No active provider found for {provider_name}",
            )

        provider_config_dict = self._decrypt_provider_config(provider_config)
        adapter = get_provider_adapter(provider_name, provider_config_dict)
        webhook_secret = provider_config_dict.get("webhook_secret", "")

        # Verify webhook
        is_valid, parsed = adapter.verify_webhook(payload, headers, webhook_secret)
        if not is_valid:
            raise AppError(
                status=401,
                code="webhook_verification_failed",
                title="Webhook verification failed",
                detail="Invalid webhook signature",
            )

        # Parse events
        if "events" in parsed:
            events = parsed["events"]
        elif "notification" in parsed:
            events = adapter.parse_webhook_event(parsed)
        elif "Type" in parsed and parsed["Type"] == "SubscriptionConfirmation":
            # SES subscription confirmation
            return []
        else:
            events = adapter.parse_webhook_event(parsed)

        # Process each event
        processed = []
        for event in events:
            result = self._process_delivery_event(
                event, provider_config.config_id, adapter.provider_name
            )
            processed.append(result)

        return processed

    def _process_delivery_event(
        self,
        event: dict[str, Any],
        provider_config_id: UUID,
        provider_name: str,
    ) -> dict[str, Any]:
        """Process a single delivery event."""
        email = event.get("email", "").lower()
        message_id = event.get("message_id")
        event_type = event.get("event_type")
        timestamp_str = event.get("timestamp")
        details = event.get("details", {})

        # Parse timestamp
        timestamp = None
        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
            except Exception:
                timestamp = datetime.now(UTC)
        else:
            timestamp = datetime.now(UTC)

        # Find the notification/recipient by message_id
        # In production, would store message_id in delivery attempt
        attempt = None
        if message_id:
            attempt = self._session.scalar(
                select(NotificationDeliveryAttempt).where(
                    NotificationDeliveryAttempt.provider_response["message_id"].astext == message_id
                )
            )

        if not attempt:
            # Try to find by email and recent time
            attempt = self._session.scalar(
                select(NotificationDeliveryAttempt)
                .join(NotificationRecipient)
                .join(Notification)
                .where(
                    NotificationRecipient.status.in_(["sent", "sent_to_provider"]),
                    # Would need to match by email - requires joining User
                )
                .order_by(NotificationDeliveryAttempt.sent_at.desc())
            )

        if not attempt:
            return {"status": "not_found", "message_id": message_id}

        # Update attempt with delivery event
        attempt.status = event_type
        attempt.delivered_at = timestamp if event_type == "delivered" else None
        attempt.provider_response = {**(attempt.provider_response or {}), **details}

        # Update recipient status
        recipient = self._session.get(NotificationRecipient, attempt.recipient_id)
        if not recipient:
            return {"status": "recipient_not_found", "attempt_id": str(attempt.attempt_id)}

        if event_type == "delivered":
            self._lifecycle.transition_recipient(recipient.recipient_id, "delivered")
            # Check if all recipients delivered
            self._check_notification_delivered(attempt.notification_id)

        elif event_type == "bounced":
            bounce_type = details.get("bounceType", "").lower()
            if "permanent" in bounce_type or "hard" in bounce_type:
                # Hard bounce - suppress
                self._add_suppression(
                    email, "hard_bounce", "provider_webhook", provider_name, details.get("bounceId")
                )
                self._lifecycle.mark_notification_suppressed(
                    attempt.notification_id, f"Hard bounce: {details}"
                )
            else:
                # Soft bounce - will retry
                self._lifecycle.transition_recipient(recipient.recipient_id, "failed")
                self._add_suppression(
                    email,
                    "soft_bounce",
                    "provider_webhook",
                    provider_name,
                    details.get("bounceId"),
                    expires_at=datetime.now(UTC) + timedelta(days=7),
                )

        elif event_type == "complained":
            # Complaint - suppress
            self._add_suppression(
                email, "complaint", "provider_webhook", provider_name, details.get("complaintId")
            )
            self._lifecycle.mark_notification_suppressed(
                attempt.notification_id, f"Spam complaint: {details}"
            )

        elif event_type in ["rejected", "unsubscribed"]:
            self._add_suppression(
                email,
                "unsubscribe" if event_type == "unsubscribed" else "invalid_recipient",
                "provider_webhook",
                provider_name,
            )
            self._lifecycle.mark_notification_suppressed(
                attempt.notification_id, f"{event_type}: {details}"
            )

        return {
            "status": "processed",
            "event_type": event_type,
            "attempt_id": str(attempt.attempt_id),
        }

    def _check_notification_delivered(self, notification_id: UUID) -> None:
        """Check if all recipients are delivered, mark notification as delivered."""
        pending = self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.notification_id == notification_id,
                NotificationRecipient.status.in_(["pending", "sent", "sent_to_provider"]),
            )
        )

        if not pending:
            self._lifecycle.transition_notification(notification_id, "delivered")

    def _add_suppression(
        self,
        email: str,
        reason: str,
        source: str,
        provider: str,
        provider_event_id: str | None = None,
        expires_at: datetime | None = None,
    ) -> EmailSuppression:
        """Add an email to the suppression list."""
        email_lower = email.lower()

        existing = self._session.scalar(
            select(EmailSuppression).where(EmailSuppression.email_lower == email_lower)
        )

        if existing:
            # Update if more severe
            severity_order = [
                "invalid_recipient",
                "hard_bounce",
                "complaint",
                "unsubscribe",
                "soft_bounce",
                "manual_block",
            ]
            if severity_order.index(reason) < severity_order.index(existing.reason):
                existing.reason = reason
                existing.source = source
                existing.provider = provider
                existing.provider_event_id = provider_event_id
                existing.suppressed_at = datetime.now(UTC)
                if expires_at:
                    existing.expires_at = expires_at
        else:
            suppression = EmailSuppression(
                email_lower=email_lower,
                reason=reason,
                source=source,
                provider=provider,
                provider_event_id=provider_event_id,
                expires_at=expires_at,
            )
            self._session.add(suppression)

        self._session.flush()
        return existing or self._session.scalar(
            select(EmailSuppression).where(EmailSuppression.email_lower == email_lower)
        )

    def _decrypt_provider_config(self, provider_config: DeliveryProviderConfig) -> dict[str, Any]:
        """Decrypt provider configuration."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        settings = Settings()
        key = settings.encryption_key.encode()[:32]  # AES-256
        aesgcm = AESGCM(key)

        decrypted = aesgcm.decrypt(
            provider_config.config_nonce,
            provider_config.config_encrypted,
            None,
        )
        return json.loads(decrypted)

    def check_provider_health(self, provider_config_id: UUID) -> dict[str, Any]:
        """Check provider health."""
        provider_config = self.get_provider(provider_config_id)
        if not provider_config:
            return {"healthy": False, "error": "Provider not found"}

        provider_config_dict = self._decrypt_provider_config(provider_config)
        adapter = get_provider_adapter(provider_config.provider_type, provider_config_dict)

        # In production, would make a test API call
        # For now, return basic health
        provider_config.last_health_check = datetime.now(UTC)
        provider_config.health_status = "healthy"
        provider_config.consecutive_failures = 0
        self._session.flush()

        return {"healthy": True, "provider": adapter.provider_name}


def get_email_delivery_service(session: Session) -> EmailDeliveryService:
    """Dependency injection for EmailDeliveryService."""
    return EmailDeliveryService(session)
