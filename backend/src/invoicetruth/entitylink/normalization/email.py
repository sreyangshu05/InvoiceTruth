"""Email address normalization.

P08-007 — Identity Data Normalization Engine

Deterministic normalization for email addresses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class EmailNormalizationResult:
    """Result of email normalization."""

    original: str
    normalized: str  # lowercase, trimmed
    local_part: str
    domain: str
    domain_tld: str
    is_valid: bool
    confidence: float
    warning: str | None = None


# Email regex (RFC 5322 simplified)
EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$"
)

# Common free email domains (for business context)
FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "hotmail.com",
    "outlook.com",
    "aol.com",
    "icloud.com",
    "me.com",
    "msn.com",
    "live.com",
    "ymail.com",
    "googlemail.com",
    "protonmail.com",
    "proton.me",
    "tutanota.com",
    "zoho.com",
    "yandex.com",
    "mail.ru",
    "gmx.com",
    "gmx.de",
}

# Known business email patterns
BUSINESS_EMAIL_PATTERNS = {
    "info@",
    "sales@",
    "support@",
    "admin@",
    "contact@",
    "billing@",
    "accounting@",
    "finance@",
    "hr@",
    "legal@",
    "marketing@",
    "press@",
    "security@",
    "abuse@",
    "postmaster@",
    "webmaster@",
    "hostmaster@",
    "noreply@",
    "no-reply@",
    "donotreply@",
}


def normalize_email(email: str) -> EmailNormalizationResult:
    """Normalize an email address.

    Args:
        email: Email address string

    Returns:
        EmailNormalizationResult with normalized email and validation
    """
    if not email or not email.strip():
        return EmailNormalizationResult(
            original=email or "",
            normalized="",
            local_part="",
            domain="",
            domain_tld="",
            is_valid=False,
            confidence=0.0,
            warning="Empty email address",
        )

    original = email.strip()

    # Basic format validation
    if not EMAIL_REGEX.match(original):
        return EmailNormalizationResult(
            original=original,
            normalized=original.lower(),
            local_part="",
            domain="",
            domain_tld="",
            is_valid=False,
            confidence=0.1,
            warning="Invalid email format",
        )

    # Normalize: lowercase and trim
    normalized = original.lower().strip()

    # Split local part and domain
    try:
        local_part, domain = normalized.rsplit("@", 1)
    except ValueError:
        return EmailNormalizationResult(
            original=original,
            normalized=normalized,
            local_part="",
            domain="",
            domain_tld="",
            is_valid=False,
            confidence=0.1,
            warning="Invalid email format (no @)",
        )

    # Extract TLD
    domain_parts = domain.split(".")
    domain_tld = domain_parts[-1].lower() if domain_parts else ""

    # Validation checks
    is_valid = True
    confidence = 1.0
    warnings = []

    # Check for suspicious patterns
    if len(local_part) > 64:
        warnings.append("Local part exceeds 64 characters")
        confidence -= 0.2

    if len(domain) > 255:
        warnings.append("Domain exceeds 255 characters")
        confidence -= 0.2

    # Check for consecutive dots in local part
    if ".." in local_part:
        warnings.append("Consecutive dots in local part")
        confidence -= 0.1

    # Check for leading/trailing dots in local part
    if local_part.startswith(".") or local_part.endswith("."):
        warnings.append("Local part starts or ends with dot")
        confidence -= 0.1

    # Check domain format
    if domain.startswith(".") or domain.endswith("."):
        warnings.append("Domain starts or ends with dot")
        confidence -= 0.2

    # Check for valid TLD
    if len(domain_tld) < 2:
        warnings.append("Invalid TLD")
        confidence -= 0.3

    # Business context warnings
    if domain in FREE_EMAIL_DOMAINS:
        warnings.append("Free email domain (may indicate personal address)")
        confidence -= 0.1

    # Check for business role addresses
    for pattern in BUSINESS_EMAIL_PATTERNS:
        if local_part.startswith(pattern.rstrip("@")):
            # This is likely a role address, not a personal one
            pass  # Not a warning, just context

    # Calculate final confidence
    confidence = max(0.0, min(1.0, confidence))

    # Determine overall validity
    is_valid = len(warnings) == 0 or confidence > 0.5

    "; ".join(warnings) if warnings else None

    return EmailNormalizationResult(
        original=email.strip(),
        normalized=normalized,
        local_part=local_part,
        domain=domain,
        domain_tld=domain_tld,
        is_valid=is_valid,
        confidence=confidence,
        warning="; ".join(warnings) if warnings else None,
    )
