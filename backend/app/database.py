from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()

# SQLite lacks true SELECT ... FOR UPDATE row locking across threads, so we
# guard critical loyalty write sections with an in-process mutex when running
# on SQLite. On PostgreSQL, native row-level locks handle cross-worker safety.
sqlite_write_lock = threading.RLock()


class Base(DeclarativeBase):
    pass


def _build_engine(database_url: str):
    for prefix in ("postgres://", "postgresql://"):
        if database_url.startswith(prefix):
            database_url = "postgresql+psycopg://" + database_url[len(prefix):]
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False, "timeout": 30} if is_sqlite else {}
    engine_kwargs = {"future": True, "pool_pre_ping": True}
    if is_sqlite:
        engine_kwargs["connect_args"] = connect_args
    else:
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20

    eng = create_engine(database_url, **engine_kwargs)

    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()

    return eng


engine = _build_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction_lock(db: Session):
    """Acquire dialect-appropriate concurrency guard for stamp/redeem writes."""
    bind = db.get_bind()
    is_sqlite = bind is not None and bind.dialect.name == "sqlite"
    if is_sqlite:
        with sqlite_write_lock:
            yield
    else:
        yield


def init_db() -> None:
    # Ensure all ORM models are registered before creating tables.
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=engine)
