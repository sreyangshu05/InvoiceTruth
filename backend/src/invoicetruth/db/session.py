from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from invoicetruth.core.config import Settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def create_db_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url,
        pool_size=settings.database_pool_size,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_pre_ping=True,
        future=True,
    )


def configure_session(settings: Settings) -> sessionmaker[Session]:
    global _engine, _session_factory
    if _session_factory is None:
        _engine = create_db_engine(settings)
        _session_factory = sessionmaker(_engine, expire_on_commit=False, autoflush=False)
    return _session_factory


def get_engine() -> Engine:
    if _engine is None:
        raise RuntimeError("Database engine is not configured")
    return _engine


def get_session() -> Generator[Session]:
    if _session_factory is None:
        raise RuntimeError("Database session factory is not configured")
    session = _session_factory()
    try:
        yield session
    finally:
        session.close()


def check_database() -> bool:
    if _engine is None:
        return False
    try:
        with _engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
