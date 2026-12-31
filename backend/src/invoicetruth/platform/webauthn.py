"""WebAuthn hardware-key challenge management (FIDO2 foundation)."""

from __future__ import annotations

import base64
import hmac
import secrets
import time
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class WebAuthnChallenge:
    user_id: UUID
    purpose: str  # "registration" | "authentication"
    challenge_b64url: str
    expires_at_monotonic: float


class WebAuthnChallengeStore:
    """Short-lived, single-use challenge store for WebAuthn ceremonies."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl_seconds = max(30, ttl_seconds)
        self._challenges: dict[tuple[UUID, str], WebAuthnChallenge] = {}

    def issue(self, user_id: UUID, purpose: str) -> WebAuthnChallenge:
        if purpose not in {"registration", "authentication"}:
            raise ValueError("purpose must be 'registration' or 'authentication'")
        raw = secrets.token_bytes(32)
        challenge_b64url = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
        record = WebAuthnChallenge(
            user_id=user_id,
            purpose=purpose,
            challenge_b64url=challenge_b64url,
            expires_at_monotonic=time.monotonic() + self._ttl_seconds,
        )
        self._challenges[(user_id, purpose)] = record
        return record

    def consume(self, user_id: UUID, purpose: str, presented_challenge: str) -> bool:
        record = self._challenges.pop((user_id, purpose), None)
        if record is None or record.expires_at_monotonic <= time.monotonic():
            return False
        return hmac.compare_digest(record.challenge_b64url, presented_challenge)
