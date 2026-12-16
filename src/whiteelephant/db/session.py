"""Engine and session management."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlmodel import Session

from whiteelephant import config


@cache
def _engine_for(path: str) -> Engine:
    Path(path).parent.mkdir(parents=True, exist_ok=True)  # the file itself is created on connect
    engine = create_engine(f"sqlite:///{path}")

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_conn, _record) -> None:
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    return engine


def engine() -> Engine:
    """The engine for the configured database (resolved per call so tests can override it)."""
    return _engine_for(str(config.database_path()))


@contextmanager
def session() -> Iterator[Session]:
    """A transaction: commits on success, rolls back on error. Objects stay usable afterwards."""
    with Session(engine(), expire_on_commit=False) as s, s.begin():
        yield s


@contextmanager
def use_session(s: Session | None) -> Iterator[Session]:
    """Reuse the caller's session, or open a new transaction if none was given."""
    if s is not None:
        yield s
    else:
        with session() as new:
            yield new
