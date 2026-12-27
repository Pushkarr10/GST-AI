"""SQLAlchemy 2.0 base classes and cross-dialect column types."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import Text, TypeDecorator


class Base(DeclarativeBase):
    """Declarative base for all platform ORM models."""


class GUID(TypeDecorator[uuid.UUID]):
    """Platform-independent UUID column (native UUID on PostgreSQL, CHAR(36) elsewhere)."""

    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(String(36))

    def process_bind_param(self, value: uuid.UUID | str | None, dialect: Dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        return str(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> uuid.UUID | None:
        if value is None:
            return None
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


class JSONDict(TypeDecorator[dict[str, Any]]):
    """JSONB on PostgreSQL, JSON elsewhere."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(JSONB())
        return dialect.type_descriptor(JSON())


class EmbeddingVector(TypeDecorator[list[float]]):
    """pgvector `vector` on PostgreSQL; JSON float list on SQLite for offline tests.

    Exposes pgvector's distance operators (including `cosine_distance` -> `<=>`)
    through `comparator_factory` so SQLAlchemy compiles native pgvector expressions
    on PostgreSQL while preserving the configured vector dimension.

    Dimension enforcement is additionally guaranteed by `SQLAlchemyVectorStore`
    against the `embedding_metadata` registry table.
    """

    impl = Text
    cache_ok = True

    class Comparator(Vector.Comparator):
        """Expose pgvector distance comparators (`cosine_distance`, `l2_distance`, etc.)."""

    comparator_factory = Comparator

    def __init__(self, dim: int | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.dim = dim

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: list[float] | None, dialect: Dialect):
        if value is None:
            return None
        floats = [float(x) for x in value]
        if dialect.name == "postgresql":
            proc = self.load_dialect_impl(dialect).bind_processor(dialect)
            return proc(floats) if proc is not None else floats
        return json.dumps(floats)

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        if value is None:
            return None
        if dialect.name == "postgresql":
            proc = self.load_dialect_impl(dialect).result_processor(dialect, None)
            parsed_pg = proc(value) if proc is not None else value
            return [float(x) for x in parsed_pg] if parsed_pg is not None else None
        if isinstance(value, str):
            parsed = json.loads(value)
            return [float(x) for x in parsed]
        return [float(x) for x in value]


class SearchVector(TypeDecorator[str]):
    """PostgreSQL `tsvector` column; plain nullable Text elsewhere."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(TSVECTOR())
        return dialect.type_descriptor(Text())


def utc_now() -> datetime:
    return datetime.now(UTC)


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
        nullable=False,
    )
