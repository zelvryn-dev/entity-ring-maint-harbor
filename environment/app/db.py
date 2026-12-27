# SPDX-License-Identifier: MIT
"""PostgreSQL 16 SQLAlchemy 2.0 engine and session helpers."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DB_URL = "postgresql+psycopg://ringlab:ringlab_offline_dev@db:5432/ring_lab"
_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DB_URL)


def get_engine() -> Engine:
    global _ENGINE, _SESSION_FACTORY
    url = get_database_url()
    if _ENGINE is None or str(_ENGINE.url) != url:
        if _ENGINE is not None:
            _ENGINE.dispose()
        _ENGINE = create_engine(url, pool_pre_ping=True, future=True)
        _SESSION_FACTORY = sessionmaker(bind=_ENGINE, expire_on_commit=False, future=True)
    return _ENGINE


@contextmanager
def get_session() -> Iterator[Session]:
    get_engine()
    assert _SESSION_FACTORY is not None
    session = _SESSION_FACTORY()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_schema() -> None:
    eng = get_engine()
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
