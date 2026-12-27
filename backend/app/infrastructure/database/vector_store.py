"""PostgreSQL + pgvector VectorStoreProvider with SQLite test fallback.

- Enforces embedding dimension compatibility against `embedding_metadata`.
- On PostgreSQL: uses pgvector cosine distance (`<=>`) and native full-text search
  (`websearch_to_tsquery` + `ts_rank_cd`).
- On SQLite (unit/offline tests): uses exact Python cosine similarity and token
  overlap scoring, clearly tagged in chunk metadata as `search_backend="sqlite_fallback"`.
- Always fuses vector + keyword results via Reciprocal Rank Fusion (RRF).
"""

from __future__ import annotations

import math
import re
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.orm import Session

from app.core.exceptions import EmbeddingDimensionMismatchError
from app.core.interfaces import ChunkIndexRecord, RetrievalFilters, VectorStoreProvider
from app.core.schemas import RetrievedChunk
from app.infrastructure.database.models import (
    DEFAULT_EMBEDDING_DIMENSION,
    EmbeddingMetadata,
    KnowledgeChunk,
    KnowledgeSource,
)
from app.infrastructure.storage import compute_sha256
from app.rag.reranking.rrf import reciprocal_rank_fusion

DEFAULT_INDEX_NAME = "knowledge_chunks_default"
_TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097F]+")


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_overlap_score(query_tokens: set[str], content: str) -> float:
    if not query_tokens:
        return 0.0
    doc_tokens = [t.lower() for t in _TOKEN_RE.findall(content)]
    if not doc_tokens:
        return 0.0
    matches = sum(1 for t in doc_tokens if t in query_tokens)
    unique_hits = len(query_tokens.intersection(doc_tokens))
    if unique_hits == 0:
        return 0.0
    coverage = unique_hits / len(query_tokens)
    tf_boost = matches / max(len(doc_tokens), 1)
    return round(coverage + tf_boost, 6)


class SQLAlchemyVectorStore(VectorStoreProvider):
    """Single-DB vector + keyword store backed by SQLAlchemy (Postgres/pgvector primary)."""

    def __init__(self, session: Session, *, index_name: str = DEFAULT_INDEX_NAME) -> None:
        self._session = session
        self._index_name = index_name

    @property
    def _is_postgres(self) -> bool:
        return self._session.get_bind().dialect.name == "postgresql"

    def ensure_embedding_metadata(
        self,
        *,
        model_name: str,
        model_version: str,
        dimension: int,
        provider_name: str,
    ) -> EmbeddingMetadata:
        """Register or verify active embedding metadata; refuse dimension mismatches."""
        if self._is_postgres and dimension != DEFAULT_EMBEDDING_DIMENSION:
            raise EmbeddingDimensionMismatchError(
                f"PostgreSQL vector column is provisioned for dimension "
                f"{DEFAULT_EMBEDDING_DIMENSION}, got {dimension}. Run an explicit "
                f"reindex migration before changing dimensions.",
                details={
                    "expected_dimension": DEFAULT_EMBEDDING_DIMENSION,
                    "received_dimension": dimension,
                    "index_name": self._index_name,
                },
            )

        existing = self._session.execute(
            select(EmbeddingMetadata).where(EmbeddingMetadata.index_name == self._index_name)
        ).scalar_one_or_none()

        if existing is None:
            meta = EmbeddingMetadata(
                index_name=self._index_name,
                model_name=model_name,
                model_version=model_version,
                dimension=dimension,
                provider_name=provider_name,
                is_active=True,
            )
            self._session.add(meta)
            self._session.flush()
            return meta

        if existing.dimension != dimension:
            raise EmbeddingDimensionMismatchError(
                f"Embedding dimension mismatch for index '{self._index_name}': "
                f"stored={existing.dimension} ({existing.model_name} v{existing.model_version}), "
                f"incoming={dimension} ({model_name} v{model_version}). "
                f"Run scripts/reindex_embeddings.py to migrate.",
                details={
                    "index_name": self._index_name,
                    "stored_dimension": existing.dimension,
                    "incoming_dimension": dimension,
                    "stored_model": existing.model_name,
                    "incoming_model": model_name,
                },
            )

        if existing.model_name != model_name or existing.model_version != model_version:
            raise EmbeddingDimensionMismatchError(
                f"Embedding model mismatch for index '{self._index_name}': "
                f"stored={existing.model_name} v{existing.model_version}, "
                f"incoming={model_name} v{model_version}. "
                f"Explicit reindexing is required before mixing models in one index.",
                details={
                    "index_name": self._index_name,
                    "stored_model": existing.model_name,
                    "stored_version": existing.model_version,
                    "incoming_model": model_name,
                    "incoming_version": model_version,
                },
            )
        return existing

    def upsert_knowledge_chunks(
        self,
        *,
        source_id: uuid.UUID,
        records: list[ChunkIndexRecord],
        model_name: str,
        model_version: str,
        dimension: int,
        provider_name: str = "unknown",
    ) -> int:
        """Append a new active chunk generation without deleting historical chunks.

        Preserves all prior chunk rows (marked `is_active=False`, `superseded_at=now`)
        so historical citations remain intact and traceable. Runs inside a savepoint so
        any failure rolls back cleanly without leaving partially updated records.
        """
        source = self._session.get(KnowledgeSource, source_id)
        if source is None:
            raise ValueError(f"KnowledgeSource {source_id} not found")

        # Validate every vector upfront before mutating metadata or chunk generations
        for rec in records:
            if len(rec.embedding) != dimension:
                raise EmbeddingDimensionMismatchError(
                    f"Chunk {rec.chunk_index} embedding length {len(rec.embedding)} "
                    f"does not match expected dimension {dimension}"
                )

        now = datetime.now(UTC)
        with self._session.begin_nested():
            self.ensure_embedding_metadata(
                model_name=model_name,
                model_version=model_version,
                dimension=dimension,
                provider_name=provider_name,
            )

            current_max_ver = self._session.execute(
                select(func.max(KnowledgeChunk.chunk_version)).where(
                    KnowledgeChunk.source_id == source_id
                )
            ).scalar_one_or_none()
            next_version = (int(current_max_ver) if current_max_ver is not None else 0) + 1

            # Supersede previous active generation instead of DELETE (protects citations)
            self._session.execute(
                update(KnowledgeChunk)
                .where(
                    KnowledgeChunk.source_id == source_id,
                    KnowledgeChunk.is_active.is_(True),
                )
                .values(is_active=False, superseded_at=now)
            )

            for rec in records:
                meta = dict(rec.metadata or {})
                meta["chunk_version"] = next_version
                chunk = KnowledgeChunk(
                    id=rec.chunk_id,
                    source_id=source_id,
                    organization_id=source.organization_id,
                    domain=source.domain,
                    chunk_version=next_version,
                    is_active=True,
                    superseded_at=None,
                    chunk_index=rec.chunk_index,
                    content=rec.content,
                    content_sha256=compute_sha256(rec.content.encode("utf-8")),
                    page_number=rec.page_number,
                    section=rec.section,
                    embedding=rec.embedding,
                    embedding_model=model_name,
                    embedding_model_version=model_version,
                    embedding_dimension=dimension,
                    metadata_json=meta,
                )
                self._session.add(chunk)

            self._session.flush()

            if self._is_postgres and records:
                self._session.execute(
                    text(
                        "UPDATE knowledge_chunks "
                        "SET content_tsv = to_tsvector('simple', coalesce(content, '')) "
                        "WHERE source_id = :source_id AND chunk_version = :chunk_version"
                    ),
                    {"source_id": source_id, "chunk_version": next_version},
                )
        return len(records)

    def _validate_query_dimension(self, query_embedding: list[float]) -> None:
        meta = self._session.execute(
            select(EmbeddingMetadata).where(EmbeddingMetadata.index_name == self._index_name)
        ).scalar_one_or_none()
        if meta is not None and len(query_embedding) != meta.dimension:
            raise EmbeddingDimensionMismatchError(
                f"Query embedding dimension {len(query_embedding)} does not match "
                f"index '{self._index_name}' dimension {meta.dimension}"
            )

    def _apply_filters(self, stmt, filters: RetrievalFilters):
        stmt = stmt.where(
            KnowledgeSource.domain == filters.domain,
            KnowledgeSource.is_active.is_(True),
            KnowledgeChunk.is_active.is_(True),
        )
        # Allow global/shared knowledge sources (organization_id IS NULL) plus org-scoped ones
        if filters.organization_id is not None:
            stmt = stmt.where(
                or_(
                    KnowledgeSource.organization_id.is_(None),
                    KnowledgeSource.organization_id == filters.organization_id,
                )
            )
        else:
            stmt = stmt.where(KnowledgeSource.organization_id.is_(None))

        if filters.jurisdiction:
            stmt = stmt.where(KnowledgeSource.jurisdiction == filters.jurisdiction)
        if filters.source_authority:
            stmt = stmt.where(KnowledgeSource.source_authority == filters.source_authority)
        if filters.document_type:
            stmt = stmt.where(KnowledgeSource.document_type == filters.document_type)
        if filters.version:
            stmt = stmt.where(KnowledgeSource.version == filters.version)
        if filters.source_ids:
            stmt = stmt.where(KnowledgeSource.id.in_(filters.source_ids))
        if filters.effective_on is not None:
            eff: date = filters.effective_on
            stmt = stmt.where(
                or_(
                    KnowledgeSource.effective_from.is_(None),
                    KnowledgeSource.effective_from <= eff,
                ),
                or_(
                    KnowledgeSource.effective_to.is_(None),
                    KnowledgeSource.effective_to >= eff,
                ),
            )
        return stmt

    @staticmethod
    def _to_retrieved_chunk(
        chunk: KnowledgeChunk,
        source: KnowledgeSource,
        *,
        vector_score: float | None = None,
        keyword_score: float | None = None,
        backend: str,
    ) -> RetrievedChunk:
        meta = dict(chunk.metadata_json or {})
        meta["search_backend"] = backend
        meta["chunk_version"] = chunk.chunk_version
        meta["is_active"] = chunk.is_active
        return RetrievedChunk(
            chunk_id=chunk.id,
            source_id=source.id,
            source_title=source.title,
            source_url=source.source_url,
            domain=source.domain,
            jurisdiction=source.jurisdiction,
            source_authority=source.source_authority,
            document_type=source.document_type,
            version=source.version,
            page_number=chunk.page_number,
            section=chunk.section,
            content=chunk.content,
            vector_score=vector_score,
            keyword_score=keyword_score,
            metadata=meta,
        )

    @staticmethod
    def _passes_metadata_filters(
        chunk: KnowledgeChunk, source: KnowledgeSource, filters: RetrievalFilters
    ) -> bool:
        """Apply legal supersession & review-status filters consistently on PG & SQLite."""
        s_meta = source.metadata_json or {}
        c_meta = chunk.metadata_json or {}

        is_superseded = bool(
            c_meta.get("is_superseded")
            or s_meta.get("is_superseded")
            or c_meta.get("review_status") == "superseded"
            or s_meta.get("review_status") == "superseded"
        )
        if is_superseded and not filters.include_superseded:
            return False

        review_status = c_meta.get("review_status") or s_meta.get("review_status")
        if filters.allowed_review_statuses is not None:
            if review_status not in filters.allowed_review_statuses:
                return False
        elif filters.exclude_unreviewed and review_status in {
            None,
            "unreviewed",
            "machine_researched",
            "pending_expert_review",
            "disputed",
        }:
            return False
        return True

    def similarity_search(
        self,
        query_embedding: list[float],
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        self._validate_query_dimension(query_embedding)
        if top_k <= 0:
            return []

        if self._is_postgres:
            distance = KnowledgeChunk.embedding.cosine_distance(query_embedding)
            stmt = select(KnowledgeChunk, KnowledgeSource, distance.label("distance")).join(
                KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id
            )
            fetch_k = max(top_k * 3, 20)
            stmt = self._apply_filters(stmt, filters).order_by(distance.asc()).limit(fetch_k)
            rows = self._session.execute(stmt).all()
            filtered = [
                (chunk, source, dist)
                for chunk, source, dist in rows
                if self._passes_metadata_filters(chunk, source, filters)
            ]
            return [
                self._to_retrieved_chunk(
                    chunk,
                    source,
                    vector_score=round(1.0 - float(dist), 6),
                    backend="pgvector",
                )
                for chunk, source, dist in filtered[:top_k]
            ]

        # SQLite fallback for offline tests (exact cosine similarity in Python)
        stmt = select(KnowledgeChunk, KnowledgeSource).join(
            KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id
        )
        stmt = self._apply_filters(stmt, filters)
        rows = self._session.execute(stmt).all()
        scored = [
            (
                _cosine_similarity(query_embedding, chunk.embedding),
                chunk,
                source,
            )
            for chunk, source in rows
            if chunk.embedding
            and len(chunk.embedding) == len(query_embedding)
            and self._passes_metadata_filters(chunk, source, filters)
        ]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            self._to_retrieved_chunk(
                chunk,
                source,
                vector_score=round(score, 6),
                backend="sqlite_fallback",
            )
            for score, chunk, source in scored[:top_k]
        ]

    def keyword_search(
        self,
        query_text: str,
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        if top_k <= 0 or not query_text.strip():
            return []

        if self._is_postgres:
            ts_query = func.websearch_to_tsquery("simple", query_text)
            rank_expr = func.ts_rank_cd(KnowledgeChunk.content_tsv, ts_query)
            stmt = (
                select(KnowledgeChunk, KnowledgeSource, rank_expr.label("rank"))
                .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
                .where(KnowledgeChunk.content_tsv.op("@@")(ts_query))
            )
            fetch_k = max(top_k * 3, 20)
            stmt = self._apply_filters(stmt, filters).order_by(rank_expr.desc()).limit(fetch_k)
            rows = self._session.execute(stmt).all()
            filtered = [
                (chunk, source, rank)
                for chunk, source, rank in rows
                if self._passes_metadata_filters(chunk, source, filters)
            ]
            return [
                self._to_retrieved_chunk(
                    chunk,
                    source,
                    keyword_score=round(float(rank), 6),
                    backend="postgres_fts",
                )
                for chunk, source, rank in filtered[:top_k]
            ]

        # SQLite fallback for offline tests (Unicode-aware token overlap including Devanagari)
        tokens = {t.lower() for t in _TOKEN_RE.findall(query_text) if len(t) > 1}
        if not tokens:
            return []
        stmt = select(KnowledgeChunk, KnowledgeSource).join(
            KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id
        )
        stmt = self._apply_filters(stmt, filters)
        rows = self._session.execute(stmt).all()
        scored = [
            (_keyword_overlap_score(tokens, chunk.content), chunk, source)
            for chunk, source in rows
            if self._passes_metadata_filters(chunk, source, filters)
        ]
        scored = [item for item in scored if item[0] > 0.0]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            self._to_retrieved_chunk(
                chunk,
                source,
                keyword_score=score,
                backend="sqlite_keyword_fallback",
            )
            for score, chunk, source in scored[:top_k]
        ]

    def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> list[RetrievedChunk]:
        candidate_k = max(top_k * 3, 10)
        vec_hits = self.similarity_search(query_embedding, filters, top_k=candidate_k)
        kw_hits = self.keyword_search(query_text, filters, top_k=candidate_k)
        return reciprocal_rank_fusion(vec_hits, kw_hits, rrf_k=rrf_k, top_k=top_k)

    def get_chunk_by_id(
        self,
        chunk_id: uuid.UUID,
        *,
        include_inactive: bool = True,
    ) -> RetrievedChunk | None:
        """Retrieve a specific chunk by ID (including superseded historical chunks)."""
        stmt = select(KnowledgeChunk, KnowledgeSource).join(
            KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id
        ).where(KnowledgeChunk.id == chunk_id)
        if not include_inactive:
            stmt = stmt.where(KnowledgeChunk.is_active.is_(True))
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        chunk, source = row
        return self._to_retrieved_chunk(
            chunk,
            source,
            backend="direct_lookup",
        )

    def delete_by_source(self, source_id: uuid.UUID) -> int:
        """Soft-deactivate active chunks for a source so historical citations remain valid."""
        now = datetime.now(UTC)
        result = self._session.execute(
            update(KnowledgeChunk)
            .where(
                KnowledgeChunk.source_id == source_id,
                KnowledgeChunk.is_active.is_(True),
            )
            .values(is_active=False, superseded_at=now)
        )
        self._session.flush()
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
