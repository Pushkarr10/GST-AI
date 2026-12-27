"""Embedding index metadata management and explicit reindexing helper."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.interfaces import ChunkIndexRecord, EmbeddingProvider
from app.infrastructure.database.models import (
    EmbeddingMetadata,
    KnowledgeChunk,
    KnowledgeSource,
)
from app.infrastructure.database.vector_store import DEFAULT_INDEX_NAME, SQLAlchemyVectorStore


class EmbeddingIndexer:
    """Manages active embedding model metadata and explicit full reindexing."""

    def __init__(self, *, index_name: str = DEFAULT_INDEX_NAME) -> None:
        self._index_name = index_name

    def get_active_metadata(self, session: Session) -> EmbeddingMetadata | None:
        return session.execute(
            select(EmbeddingMetadata).where(EmbeddingMetadata.index_name == self._index_name)
        ).scalar_one_or_none()

    def reindex_all_knowledge_sources(
        self,
        session: Session,
        embedding_provider: EmbeddingProvider,
        *,
        domain: str | None = None,
    ) -> dict[str, object]:
        """Recompute embeddings for all currently active knowledge chunks.

        Appends a new active chunk generation per source while preserving all prior
        generations (`is_active=False`) so historical citations remain valid.
        Runs inside a savepoint so any failure rolls back cleanly without partial updates.

        Must be run explicitly whenever changing embedding model or version.
        (Dimension changes on PostgreSQL additionally require an Alembic migration.)
        """
        stmt = select(KnowledgeSource).where(KnowledgeSource.is_active.is_(True))
        if domain:
            stmt = stmt.where(KnowledgeSource.domain == domain)
        sources = session.execute(stmt).scalars().all()

        # Pre-compute embeddings for active chunks only BEFORE mutating DB metadata
        pending_batches: list[tuple[KnowledgeSource, list[ChunkIndexRecord], str, str, int]] = []
        for source in sources:
            chunks = (
                session.execute(
                    select(KnowledgeChunk)
                    .where(
                        KnowledgeChunk.source_id == source.id,
                        KnowledgeChunk.is_active.is_(True),
                    )
                    .order_by(KnowledgeChunk.chunk_index)
                )
                .scalars()
                .all()
            )
            if not chunks:
                continue
            emb_res = embedding_provider.embed_texts([c.content for c in chunks])
            records = [
                ChunkIndexRecord(
                    chunk_id=uuid.uuid4(),
                    source_id=source.id,
                    chunk_index=c.chunk_index,
                    content=c.content,
                    embedding=emb_res.vectors[i],
                    page_number=c.page_number,
                    section=c.section,
                    metadata=dict(c.metadata_json or {}),
                )
                for i, c in enumerate(chunks)
            ]
            pending_batches.append(
                (source, records, emb_res.model_name, emb_res.model_version, emb_res.dimension)
            )

        reindexed_chunks = 0
        with session.begin_nested():
            meta = self.get_active_metadata(session)
            now = datetime.now(UTC)
            if meta is None:
                meta = EmbeddingMetadata(
                    index_name=self._index_name,
                    model_name=embedding_provider.model_name,
                    model_version=embedding_provider.model_version,
                    dimension=embedding_provider.dimension,
                    provider_name=embedding_provider.provider_name,
                    is_active=True,
                    reindexed_at=now,
                )
                session.add(meta)
            else:
                meta.model_name = embedding_provider.model_name
                meta.model_version = embedding_provider.model_version
                meta.dimension = embedding_provider.dimension
                meta.provider_name = embedding_provider.provider_name
                meta.reindexed_at = now
            session.flush()

            store = SQLAlchemyVectorStore(session, index_name=self._index_name)
            for source, records, model_name, model_version, dimension in pending_batches:
                reindexed_chunks += store.upsert_knowledge_chunks(
                    source_id=source.id,
                    records=records,
                    model_name=model_name,
                    model_version=model_version,
                    dimension=dimension,
                    provider_name=embedding_provider.provider_name,
                )

        return {
            "index_name": self._index_name,
            "model_name": embedding_provider.model_name,
            "model_version": embedding_provider.model_version,
            "dimension": embedding_provider.dimension,
            "sources_processed": len(sources),
            "chunks_reindexed": reindexed_chunks,
        }
