"""Database-shared fixed-window limits for sensitive authentication routes."""

from __future__ import annotations

import hashlib
import hmac
import threading
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine


class RateLimitUnavailableError(RuntimeError):
    """The shared rate-limit store could not enforce a request budget."""


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    first_denial_in_window: bool = False


class AuthenticationRateLimiter:
    """Atomic PostgreSQL buckets with a bounded local fallback for development."""

    def __init__(self, engine: Engine, *, secret: str, allow_local_fallback: bool) -> None:
        self._engine = engine
        self._secret = secret.encode("utf-8")
        self._allow_local_fallback = allow_local_fallback
        self._local: dict[str, tuple[int, int]] = {}
        self._lock = threading.Lock()
        self._requests = 0

    def allow(self, raw_key: str, *, limit: int, window_seconds: int) -> bool:
        return self.check(raw_key, limit=limit, window_seconds=window_seconds).allowed

    def check(self, raw_key: str, *, limit: int, window_seconds: int) -> RateLimitDecision:
        """Check a shared budget and flag only the first denial in its window."""
        now_epoch = int(datetime.now(UTC).timestamp())
        window_epoch = now_epoch // window_seconds * window_seconds
        window_start = datetime.fromtimestamp(window_epoch, UTC)
        now = datetime.now(UTC)
        key = hmac.new(self._secret, raw_key.encode("utf-8"), hashlib.sha256).hexdigest()
        if self._engine.dialect.name != "postgresql":
            return self._local_check(key, limit, window_seconds, window_epoch)
        try:
            with self._engine.begin() as connection:
                count = connection.execute(
                    text(
                        "INSERT INTO api_rate_limit_buckets "
                        "(bucket_key, window_start, request_count, updated_at) "
                        "VALUES (:key, :window_start, 1, :now) "
                        "ON CONFLICT (bucket_key) DO UPDATE SET "
                        "window_start=CASE WHEN api_rate_limit_buckets.window_start "
                        "< EXCLUDED.window_start THEN EXCLUDED.window_start "
                        "ELSE api_rate_limit_buckets.window_start END, "
                        "request_count=CASE WHEN api_rate_limit_buckets.window_start "
                        "< EXCLUDED.window_start THEN 1 "
                        "ELSE api_rate_limit_buckets.request_count + 1 END, "
                        "updated_at=EXCLUDED.updated_at "
                        "RETURNING request_count"
                    ),
                    {"key": key, "window_start": window_start, "now": now},
                ).scalar_one()
                first_denial = False
                if count > limit:
                    inserted = connection.execute(
                        text(
                            "INSERT INTO api_rate_limit_events (bucket_digest, window_start) "
                            "VALUES (:key, :window_start) "
                            "ON CONFLICT (bucket_digest, window_start) DO NOTHING "
                            "RETURNING id"
                        ),
                        {"key": key, "window_start": window_start},
                    ).scalar_one_or_none()
                    first_denial = inserted is not None
                self._requests += 1
                if self._requests % 1024 == 0:
                    connection.execute(
                        text("DELETE FROM api_rate_limit_buckets WHERE updated_at < :cutoff"),
                        {"cutoff": now.replace(hour=0, minute=0, second=0, microsecond=0)},
                    )
            return RateLimitDecision(count <= limit, first_denial)
        except Exception as exc:
            if self._allow_local_fallback:
                return self._local_check(key, limit, window_seconds, window_epoch)
            raise RateLimitUnavailableError from exc

    def _local_allow(
        self,
        key: str,
        limit: int,
        window_seconds: int,
        window_epoch: int,
    ) -> bool:
        return self._local_check(key, limit, window_seconds, window_epoch).allowed

    def _local_check(
        self,
        key: str,
        limit: int,
        window_seconds: int,
        window_epoch: int,
    ) -> RateLimitDecision:
        with self._lock:
            existing = self._local.get(key)
            if existing is None or existing[0] != window_epoch:
                count = 1
            else:
                count = existing[1] + 1
            self._local[key] = (window_epoch, count)
            if len(self._local) > 20_000:
                self._local = {
                    stored_key: value
                    for stored_key, value in self._local.items()
                    if value[0] >= window_epoch - window_seconds
                }
            return RateLimitDecision(count <= limit, count == limit + 1)
