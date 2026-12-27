"""Database engine, session management, transaction helper, and health check."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.infrastructure.database.base import Base


def build_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy 2.0 engine suited for PostgreSQL or SQLite test runs."""
    url = settings.database_url
    if url.startswith("sqlite"):
        engine = create_engine(
            url,
            echo=settings.db_echo,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
        future=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_sqlite_schema(engine: Engine) -> None:
    """Create tables directly for SQLite test databases (never use in place of Alembic on PG)."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def unit_of_work(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Explicit transaction boundary committing on success and rolling back on error."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_health(engine: Engine) -> dict[str, Any]:
    """Verify DB connectivity and (on PostgreSQL) pgvector extension availability."""
    dialect = engine.dialect.name
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            pgvector_enabled: bool | None = None
            if dialect == "postgresql":
                row = conn.execute(
                    text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
                ).first()
                pgvector_enabled = row is not None
        return {
            "status": "healthy",
            "dialect": dialect,
            "pgvector_enabled": pgvector_enabled,
        }
    except Exception as exc:  # pragma: no cover - verified when DB is unreachable
        return {
            "status": "unavailable",
            "dialect": dialect,
            "pgvector_enabled": False,
            "error": type(exc).__name__,
        }
