"""Tenant-namespaced cache abstraction supporting in-memory and optional Redis backends."""

from __future__ import annotations

import json
import time
from typing import Any, Protocol
from uuid import UUID


class CacheBackend(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None: ...
    def delete(self, key: str) -> None: ...


def tenant_cache_key(organization_id: UUID | str, namespace: str, key: str) -> str:
    """Build a tenant-isolated cache key preventing cross-tenant collisions."""
    return f"it:{organization_id}:{namespace}:{key}"


class InMemoryCache:
    """Thread-simple TTL cache for local dev, tests, and single-worker deployments."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at <= time.monotonic():
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        self._store[key] = (time.monotonic() + max(1, ttl_seconds), value)

    def delete(self, key: str) -> None:
        self._store.pop(key, None)


class RedisCache:
    """Optional Redis-backed cache using JSON serialization and per-key TTL."""

    def __init__(self, client: Any) -> None:
        self._client = client

    @classmethod
    def from_url(cls, redis_url: str) -> RedisCache:
        import redis  # type: ignore[import-not-found]

        return cls(redis.from_url(redis_url, decode_responses=True))

    def get(self, key: str) -> Any | None:
        raw = self._client.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        self._client.setex(key, max(1, ttl_seconds), json.dumps(value, default=str))

    def delete(self, key: str) -> None:
        self._client.delete(key)
