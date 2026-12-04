from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.pool import NullPool
from sqlmodel import Session, create_engine

from app.core.config import get_settings

settings = get_settings()
# No idle connections kept open on Postgres: each session opens one and closes it when done.
# Idle pooled connections send TCP keepalives to Postgres every minute or so, which Railway
# counts as outbound traffic, so the API never sleeps (sleepApplication) and pays for its
# memory around the clock. Opening a connection over the private network takes a few ms.
_url = settings.sqlalchemy_database_url
engine = (
    create_engine(_url, poolclass=NullPool)
    if _url.startswith("postgresql")
    else create_engine(_url, pool_pre_ping=True)
)


def session_scope() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


def get_session() -> Iterator[Session]:
    yield from session_scope()
