"""Database models, session helpers, and pgvector store."""

from app.infrastructure.database.base import Base
from app.infrastructure.database.models import (
    DEFAULT_EMBEDDING_DIMENSION,
    AuditEvent,
    Case,
    Citation,
    Conversation,
    Document,
    DocumentChunk,
    EmbeddingMetadata,
    ExtractedFact,
    GeneratedArtifact,
    KnowledgeChunk,
    KnowledgeSource,
    Message,
    Organization,
    User,
    WorkflowState,
)
from app.infrastructure.database.session import (
    build_engine,
    check_database_health,
    create_session_factory,
    init_sqlite_schema,
    unit_of_work,
)
from app.infrastructure.database.vector_store import DEFAULT_INDEX_NAME, SQLAlchemyVectorStore

__all__ = [
    "DEFAULT_EMBEDDING_DIMENSION",
    "DEFAULT_INDEX_NAME",
    "AuditEvent",
    "Base",
    "Case",
    "Citation",
    "Conversation",
    "Document",
    "DocumentChunk",
    "EmbeddingMetadata",
    "ExtractedFact",
    "GeneratedArtifact",
    "KnowledgeChunk",
    "KnowledgeSource",
    "Message",
    "Organization",
    "SQLAlchemyVectorStore",
    "User",
    "WorkflowState",
    "build_engine",
    "check_database_health",
    "create_session_factory",
    "init_sqlite_schema",
    "unit_of_work",
]
