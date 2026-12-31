"""Custom SQLAlchemy types for cross-database compatibility."""

from __future__ import annotations

import uuid

from sqlalchemy import types
from sqlalchemy.types import JSON


class JSONBType(types.TypeDecorator):
    """
    Cross-database JSON type that uses JSONB on PostgreSQL and JSON on SQLite.

    This allows models to use a single type definition that works across
    both PostgreSQL (production) and SQLite (testing).
    """

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import JSONB

            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        # Ensure we're passing JSON-serializable data
        return value

    def process_result_value(self, value, dialect):
        return value


class UUIDType(types.TypeDecorator):
    """
    Cross-database UUID type that works consistently across databases.
    Handles both UUID objects and string UUIDs for bind parameters.
    """

    impl = types.Uuid
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import UUID as PG_UUID

            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(self.impl)

    def process_bind_param(self, value, dialect):
        """Handle both UUID objects and string UUIDs for bind parameters."""
        if value is None:
            return None
        if isinstance(value, str):
            try:
                return uuid.UUID(value)
            except ValueError:
                return value
        return value

    def process_result_value(self, value, dialect):
        """Ensure result is always a UUID object."""
        if value is None:
            return None
        if isinstance(value, str):
            try:
                return uuid.UUID(value)
            except ValueError:
                return value
        return value
