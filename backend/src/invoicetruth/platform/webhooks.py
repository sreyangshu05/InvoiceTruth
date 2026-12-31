"""SSRF-safe, HMAC-SHA256-signed webhook helpers for DocumentHub status updates."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
from typing import Any
from urllib.parse import urlparse


def sign_webhook_payload(payload: bytes, secret: str) -> str:
    """Return hex HMAC-SHA256 signature for X-InvoiceTruth-Signature header."""
    if not secret:
        raise ValueError("Webhook signing secret is required")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_webhook_signature(payload: bytes, secret: str, signature: str) -> bool:
    expected = sign_webhook_payload(payload, secret)
    return hmac.compare_digest(expected, signature.strip().lower())


def validate_webhook_url(url: str) -> str:
    """Require HTTPS URLs and reject loopback/private/link-local literal IPs (SSRF guard)."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Webhook URL must use https:// with a valid host")
    if parsed.hostname.lower() in {"localhost", "metadata.google.internal"}:
        raise ValueError("Webhook host is not allowed")
    try:
        ip = ipaddress.ip_address(parsed.hostname)
    except ValueError:
        return cleaned
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
        raise ValueError("Webhook URL must not target internal IP ranges")
    return cleaned


def build_document_status_webhook(
    *,
    organization_id: str,
    document_id: str,
    status: str,
    secret: str,
    event_id: str,
    extra: dict[str, Any] | None = None,
) -> tuple[bytes, dict[str, str]]:
    body = {
        "event_id": event_id,
        "event_type": "document.status.updated",
        "organization_id": organization_id,
        "document_id": document_id,
        "status": status,
        "data": extra or {},
    }
    raw = json.dumps(body, separators=(",", ":"), sort_keys=True).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "X-InvoiceTruth-Signature": sign_webhook_payload(raw, secret),
        "X-InvoiceTruth-Event": "document.status.updated",
    }
    return raw, headers
