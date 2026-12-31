"""Deterministic multi-tenant shard routing and read-replica selection helpers."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class ShardConfig:
    name: str
    writer_url: str
    reader_url: str | None = None

    def url_for(self, *, read_only: bool = False) -> str:
        if read_only and self.reader_url:
            return self.reader_url
        return self.writer_url


class TenantShardRouter:
    """Deterministically maps each organization_id to a database shard."""

    def __init__(self, shards: list[ShardConfig]) -> None:
        if not shards:
            raise ValueError("At least one shard configuration is required")
        self._shards = list(shards)

    def shard_for_tenant(self, organization_id: UUID | str) -> ShardConfig:
        digest = hashlib.sha256(str(organization_id).encode("utf-8")).digest()
        index = int.from_bytes(digest[:8], "big") % len(self._shards)
        return self._shards[index]

    def database_url(self, organization_id: UUID | str, *, read_only: bool = False) -> str:
        return self.shard_for_tenant(organization_id).url_for(read_only=read_only)
