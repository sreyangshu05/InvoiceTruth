"""Persistent SQL-backed webhook idempotency and distributed rate limiting for IntegrationHub.

Works identically on PostgreSQL (distributed across replicas) and SQLite (tests/local)
with zero paid third-party dependencies.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Column, Float, Integer, MetaData, String, Table, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

PROVIDER_SYNC_LIMITS: dict[str, dict[str, object]] = {
    "plaid": {"max_history_days": 730, "cursor_ttl_days": 30, "category": "banking"},
    "quickbooks": {"max_history_days": 1095, "category": "accounting"},
    "xero": {"max_history_days": 1095, "category": "accounting"},
    "stripe": {"max_history_days": 1825, "category": "payment"},
    "razorpay": {"max_history_days": 1095, "category": "payment"},
    "local_demo": {"max_history_days": 365, "category": "demo"},
}

_metadata = MetaData()

_webhook_idempotency = Table(
    "integration_webhook_idempotency_keys",
    _metadata,
    Column("tenant_id", String(64), primary_key=True),
    Column("provider", String(64), primary_key=True),
    Column("idempotency_key", String(255), primary_key=True),
    Column("expires_at_epoch", Float, nullable=False),
)

_rate_limit_buckets = Table(
    "integration_rate_limit_buckets",
    _metadata,
    Column("bucket_key", String(255), primary_key=True),
    Column("window_start_epoch", Integer, primary_key=True),
    Column("request_count", Integer, nullable=False),
)


class PersistentWebhookIdempotencyStore:
    """Atomic, tenant-scoped SQL store preventing duplicate webhook processing."""

    def __init__(self, engine: Engine, *, default_ttl_seconds: int = 86_400) -> None:
        self._engine = engine
        self._default_ttl_seconds = max(60, default_ttl_seconds)
        _metadata.create_all(engine, tables=[_webhook_idempotency], checkfirst=True)

    def claim(
        self,
        *,
        organization_id: UUID | str,
        provider: str,
        idempotency_key: str,
        ttl_seconds: int | None = None,
    ) -> bool:
        """Return True on first claim, False if already claimed and unexpired."""
        now = time.time()
        expires_at = now + (ttl_seconds or self._default_ttl_seconds)
        tenant = str(organization_id)
        norm_provider = provider.strip().lower()
        key = idempotency_key.strip()
        if not key:
            raise ValueError("idempotency_key must not be empty")

        try:
            with self._engine.begin() as conn:
                conn.execute(
                    _webhook_idempotency.insert().values(
                        tenant_id=tenant,
                        provider=norm_provider,
                        idempotency_key=key,
                        expires_at_epoch=expires_at,
                    )
                )
            return True
        except IntegrityError:
            with self._engine.begin() as conn:
                existing = conn.execute(
                    select(_webhook_idempotency.c.expires_at_epoch).where(
                        _webhook_idempotency.c.tenant_id == tenant,
                        _webhook_idempotency.c.provider == norm_provider,
                        _webhook_idempotency.c.idempotency_key == key,
                    )
                ).scalar_one_or_none()
                if existing is not None and existing <= now:
                    conn.execute(
                        update(_webhook_idempotency)
                        .where(
                            _webhook_idempotency.c.tenant_id == tenant,
                            _webhook_idempotency.c.provider == norm_provider,
                            _webhook_idempotency.c.idempotency_key == key,
                        )
                        .values(expires_at_epoch=expires_at)
                    )
                    return True
            return False


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


class PersistentRateLimiter:
    """SQL-backed fixed-window rate limiter shared across API worker instances."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        _metadata.create_all(engine, tables=[_rate_limit_buckets], checkfirst=True)

    def check(
        self,
        bucket_key: str,
        *,
        limit: int,
        window_seconds: int,
        now_epoch: int | None = None,
    ) -> RateLimitDecision:
        if limit <= 0 or window_seconds <= 0:
            raise ValueError("limit and window_seconds must be positive")
        current = int(time.time()) if now_epoch is None else int(now_epoch)
        window_start = current - (current % window_seconds)
        retry_after = max(1, (window_start + window_seconds) - current)

        with self._engine.begin() as conn:
            row = conn.execute(
                select(_rate_limit_buckets.c.request_count).where(
                    _rate_limit_buckets.c.bucket_key == bucket_key,
                    _rate_limit_buckets.c.window_start_epoch == window_start,
                )
            ).scalar_one_or_none()
            if row is None:
                try:
                    conn.execute(
                        _rate_limit_buckets.insert().values(
                            bucket_key=bucket_key,
                            window_start_epoch=window_start,
                            request_count=1,
                        )
                    )
                    return RateLimitDecision(
                        allowed=True,
                        count=1,
                        limit=limit,
                        retry_after_seconds=retry_after,
                    )
                except IntegrityError:
                    row = conn.execute(
                        select(_rate_limit_buckets.c.request_count).where(
                            _rate_limit_buckets.c.bucket_key == bucket_key,
                            _rate_limit_buckets.c.window_start_epoch == window_start,
                        )
                    ).scalar_one()

            new_count = int(row) + 1
            conn.execute(
                update(_rate_limit_buckets)
                .where(
                    _rate_limit_buckets.c.bucket_key == bucket_key,
                    _rate_limit_buckets.c.window_start_epoch == window_start,
                )
                .values(request_count=new_count)
            )
            return RateLimitDecision(
                allowed=new_count <= limit,
                count=new_count,
                limit=limit,
                retry_after_seconds=retry_after,
            )
