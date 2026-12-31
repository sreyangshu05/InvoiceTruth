"""Global test configuration for InvoiceTruth tests.

This file is automatically loaded by pytest before any tests run.
"""

import sys
import uuid

import pytest
import sqlalchemy.dialects.postgresql as pg_dialect

# MONKEY-PATCH: Replace PostgreSQL UUID with cross-database compatible UUID for SQLite tests
# This must be done BEFORE importing any models that use PG_UUID
from sqlalchemy import types
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


class SQLiteCompatibleUUID(types.TypeDecorator):
    """UUID type that works with both PostgreSQL and SQLite."""

    impl = types.Uuid
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        # For SQLite and other dialects, use the base Uuid implementation directly
        # to avoid recursion
        return dialect.type_descriptor(types.Uuid())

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


class SQLiteCompatibleJSONB(types.TypeDecorator):
    """JSONB type that works with both PostgreSQL and SQLite."""

    impl = types.JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB)
        # For SQLite and other dialects, use JSON
        return dialect.type_descriptor(types.JSON())


class SQLiteCompatibleBYTEA(types.TypeDecorator):
    """BYTEA type that works with both PostgreSQL and SQLite."""

    impl = types.LargeBinary
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(BYTEA)
        # For SQLite and other dialects, use LargeBinary
        return dialect.type_descriptor(types.LargeBinary())


# Replace PG_UUID in the postgresql dialect module
pg_dialect.UUID = SQLiteCompatibleUUID
pg_dialect.JSONB = SQLiteCompatibleJSONB
pg_dialect.BYTEA = SQLiteCompatibleBYTEA

# Also replace in the PG_UUID reference used by models
# The models use: from sqlalchemy.dialects.postgresql import UUID as PG_UUID
# So we need to patch the module where it's imported
if "invoicetruth.evidencevault.domain.models" in sys.modules:
    del sys.modules["invoicetruth.evidencevault.domain.models"]


# Pytest configuration
@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Setup test environment before any tests run."""
    # This fixture runs automatically before all tests
    yield
    # Cleanup after all tests (if needed)


# Register custom markers
def pytest_configure(config):
    config.addinivalue_line("markers", "slow: marks tests as slow")
    config.addinivalue_line("markers", "integration: marks tests as integration tests")
    config.addinivalue_line("markers", "unit: marks tests as unit tests")
