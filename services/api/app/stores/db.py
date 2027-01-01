"""Database engine and sessions (SQLAlchemy; SQLite locally, Postgres via QUFIN_DATABASE_URL).

The schema is owned by the Alembic migrations in `migrations/`; see app/stores/migrate.py.
"""

import logging
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings

log = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def import_models() -> None:
    """Import every model module so its tables are registered on Base.metadata."""
    from app.stores import (  # noqa: F401
        candidates,
        contract,
        decisions,
        held_loads,
        jobs,
        macro,
        positioning,
        score_snapshots,
        source_decisions,
        taxonomy,
        users,
    )


def as_utc(value: datetime) -> datetime:
    """SQLite drops the offset; every timestamp is stored in UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


SLOW_WRITE_SECONDS = 5.0  # a write held this long makes the jobs beside it wait, or give up


def _log_long_writes(engine: Engine) -> None:
    """Say which statement began any write that kept SQLite's one write lock too long."""

    @event.listens_for(engine, "before_cursor_execute")
    def started(conn, _cursor, statement, *_args) -> None:
        if statement.lstrip()[:6].upper() in ("INSERT", "UPDATE", "DELETE"):
            conn.info.setdefault("writing", (time.monotonic(), statement[:80]))

    @event.listens_for(engine, "commit")
    def ended(conn) -> None:
        began = conn.info.pop("writing", None)
        if began and (held := time.monotonic() - began[0]) >= SLOW_WRITE_SECONDS:
            log.warning("A write held the database for %.1f s: %s", held, began[1])

    @event.listens_for(engine, "rollback")
    def dropped(conn) -> None:
        conn.info.pop("writing", None)


def make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        # Wait for another job's write (the default, 5 seconds, ended the refresh watcher).
        kwargs: dict = {"connect_args": {"check_same_thread": False, "timeout": 60}}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool  # one shared in-memory database
        engine = create_engine(url, **kwargs)
        _log_long_writes(engine)
        return engine
    return create_engine(url, pool_pre_ping=True)


def create_all(engine: Engine) -> None:
    """Create every table directly from the models. For tests only; use migrations elsewhere."""
    import_models()
    Base.metadata.create_all(engine)


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(get_engine(), expire_on_commit=False)


def session_scope() -> Session:
    """A session for scripts and jobs (use as a context manager)."""
    return _session_factory()()


def patiently[T](session: Session, work: Callable[[], T], tries: int = 5) -> T:
    """Do `work` again while another job's long write holds the database. Each try already waits a
    minute, so a check that only reads outlasts a load instead of ending with it. `work` must be
    safe to repeat."""
    for attempt in range(1, tries + 1):
        try:
            return work()
        except OperationalError as exc:
            session.rollback()
            if "database is locked" not in str(exc) or attempt == tries:
                raise
    raise AssertionError("unreachable")  # pragma: no cover


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a database session."""
    with _session_factory()() as session:
        yield session
