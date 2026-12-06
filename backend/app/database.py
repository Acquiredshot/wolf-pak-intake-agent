"""SQLite engine and session helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

_engine = None
_Session = None


class Base(DeclarativeBase):
    pass


def _sqlite_creator(path: str):
    def connect() -> sqlite3.Connection:
        conn = sqlite3.connect(path, check_same_thread=False)
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    return connect


def get_engine():
    global _engine, _Session
    if _engine is None:
        settings = get_settings()
        path = settings.resolved_database_path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            "sqlite://",
            creator=_sqlite_creator(path),
            future=True,
        )

        @event.listens_for(_engine, "connect")
        def _pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        _Session = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    return _engine


def reset_engine() -> None:
    global _engine, _Session
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _Session = None


def get_session() -> Generator[Session, None, None]:
    session = session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def session_factory():
    get_engine()
    assert _Session is not None
    return _Session


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(get_engine())
