"""Milestone 1A regression tests for P0 defects:
1. PostgreSQL `EmbeddingVector` cosine-distance comparator & wire binding.
2. Versioned knowledge chunks & historical citation preservation across reindexing.

Note: Tests marked `@pytest.mark.integration` run against SQLite fallback + offline
PostgreSQL dialect compilation. The `@pytest.mark.postgres` test executes against a
REAL PostgreSQL + pgvector instance only when `TEST_POSTGRES_URL` is set.
"""

from __future__ import annotations

import os
import uuid
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.config import Settings
from app.core.exceptions import EmbeddingDimensionMismatchError
from app.core.interfaces import ChunkIndexRecord, RetrievalFilters
from app.infrastructure.database import (
    Case,
    Citation,
    KnowledgeChunk,
    KnowledgeSource,
    Organization,
    SQLAlchemyVectorStore,
    build_engine,
    create_session_factory,
    init_sqlite_schema,
    unit_of_work,
)
from app.infrastructure.database.models import DEFAULT_EMBEDDING_DIMENSION
from app.infrastructure.providers import MockEmbeddingProvider
from app.rag.citations import build_citations, persist_citations
from app.rag.indexing import EmbeddingIndexer
from app.rag.ingestion import KnowledgeIngestionPipeline


@pytest.mark.unit
def test_postgres_cosine_distance_expression_compilation_and_binding() -> None:
    """Defect 1 regression: EmbeddingVector exposes cosine_distance and preserves dim/wire."""
    pg_dialect = postgresql.dialect()
    col_type = KnowledgeChunk.embedding.type
    impl = col_type.load_dialect_impl(pg_dialect)
    assert impl.get_col_spec() == f"VECTOR({DEFAULT_EMBEDDING_DIMENSION})"

    sample_vec = [0.25, -0.5, 0.75]
    distance_expr = KnowledgeChunk.embedding.cosine_distance(sample_vec)
    stmt = (
        select(KnowledgeChunk.id, KnowledgeSource.title, distance_expr.label("distance"))
        .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
        .where(
            KnowledgeSource.domain == "generic",
            KnowledgeSource.is_active.is_(True),
            KnowledgeChunk.is_active.is_(True),
        )
        .order_by(distance_expr.asc())
        .limit(5)
    )
    compiled = stmt.compile(dialect=pg_dialect)
    sql_text = str(compiled)
    assert "knowledge_chunks.embedding <=>" in sql_text
    assert "knowledge_chunks.is_active IS true" in sql_text
    assert "ORDER BY" in sql_text

    # Verify pgvector wire format serialization & roundtrip via public dialect processor
    bind_proc = col_type.bind_processor(pg_dialect)
    result_proc = col_type.result_processor(pg_dialect, None)
    assert bind_proc is not None and result_proc is not None
    assert bind_proc(sample_vec) == "[0.25,-0.5,0.75]"
    assert result_proc("[0.25,-0.5,0.75]") == sample_vec


@pytest.mark.integration
def test_ingestion_idempotency_and_changed_source_versioning(tmp_path: Path) -> None:
    """Repeated unchanged ingest creates no duplicates; changed source appends new version."""
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'ingest_ver.db').as_posix()}")
    engine = build_engine(cfg)
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    emb = MockEmbeddingProvider(model_name="mock-v1", model_version="1.0", dimension=384)
    pipe = KnowledgeIngestionPipeline()

    with unit_of_work(sf) as session:
        org = Organization(name="Org One", slug="org-one")
        session.add(org)
        session.flush()

        # Initial ingestion
        s1, c1 = pipe.ingest_text(
            session,
            emb,
            organization_id=org.id,
            domain="generic",
            title="Policy Handbook",
            version="1.0",
            content="Clause 1: Maintain business address records for six years.",
        )
        assert c1 == 1

        # Repeat exact same ingestion -> idempotent, zero duplicate source or chunks
        s1_repeat, c1_repeat = pipe.ingest_text(
            session,
            emb,
            organization_id=org.id,
            domain="generic",
            title="Policy Handbook",
            version="1.0",
            content="Clause 1: Maintain business address records for six years.",
        )
        assert s1_repeat.id == s1.id
        assert c1_repeat == 1

        all_sources = session.execute(select(KnowledgeSource)).scalars().all()
        all_chunks = session.execute(select(KnowledgeChunk)).scalars().all()
        assert len(all_sources) == 1
        assert len(all_chunks) == 1

        # Explicit new source version remains distinguishable from 1.0
        s2, c2 = pipe.ingest_text(
            session,
            emb,
            organization_id=org.id,
            domain="generic",
            title="Policy Handbook",
            version="2.0",
            content="Clause 1: Maintain business address records for eight years.",
        )
        assert s2.id != s1.id
        assert s2.version == "2.0"
        assert c2 == 1

        all_sources = session.execute(select(KnowledgeSource)).scalars().all()
        assert {s.version for s in all_sources} == {"1.0", "2.0"}

    engine.dispose()


@pytest.mark.integration
def test_reindex_preserves_historical_citations_and_current_retrieval(tmp_path: Path) -> None:
    """Defect 2 regression: reindexing preserves old chunks & citations while searching active."""
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'citations_safe.db').as_posix()}")
    engine = build_engine(cfg)
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    emb_v1 = MockEmbeddingProvider(model_name="mock-hash", model_version="1.0", dimension=384)
    emb_v2 = MockEmbeddingProvider(model_name="mock-hash", model_version="2.0", dimension=384)
    pipe = KnowledgeIngestionPipeline()

    with unit_of_work(sf) as session:
        org = Organization(name="Audit Org", slug="audit-org")
        session.add(org)
        session.flush()
        case = Case(organization_id=org.id, domain="generic", title="Citation Safety Case")
        session.add(case)
        session.flush()

        # 1. Initial ingestion
        source, count = pipe.ingest_text(
            session,
            emb_v1,
            organization_id=org.id,
            domain="generic",
            title="Warehouse Policy",
            version="1.0",
            jurisdiction="IN-MH",
            effective_from=date(2025, 1, 1),
            content="Original warehouse notice: Plot 42, MIDC Bhosari, Pune.",
        )
        assert count == 1

        # 2. Retrieve active chunk and create historical Citation
        store = SQLAlchemyVectorStore(session)
        hits_v1 = store.hybrid_search(
            "MIDC Bhosari",
            emb_v1.embed_query("MIDC Bhosari"),
            RetrievalFilters(domain="generic", organization_id=org.id),
            top_k=5,
        )
        assert len(hits_v1) == 1
        old_chunk_id = hits_v1[0].chunk_id
        cit_dtos = build_citations(hits_v1, allowed_chunk_ids={old_chunk_id})
        persisted = persist_citations(
            session, cit_dtos, organization_id=org.id, case_id=case.id
        )
        citation_id = persisted[0].citation_id
        assert citation_id is not None

        # 3. Reindex same source under embedding model v2
        summary = EmbeddingIndexer().reindex_all_knowledge_sources(session, emb_v2)
        assert summary["chunks_reindexed"] == 1
        assert summary["model_version"] == "2.0"

        # 4. Update source content in-place (new chunk generation v3)
        store.upsert_knowledge_chunks(
            source_id=source.id,
            records=[
                ChunkIndexRecord(
                    chunk_id=uuid.uuid4(),
                    source_id=source.id,
                    chunk_index=0,
                    content="Updated warehouse notice: Plot 88, Chakan MIDC, Pune.",
                    embedding=emb_v2.embed_query(
                        "Updated warehouse notice: Plot 88, Chakan MIDC, Pune."
                    ),
                    page_number=1,
                )
            ],
            model_name=emb_v2.model_name,
            model_version=emb_v2.model_version,
            dimension=emb_v2.dimension,
            provider_name="mock",
        )

        # 5. Historical citation MUST still exist and reference intact immutable chunk v1
        saved_citation = session.get(Citation, citation_id)
        assert saved_citation is not None
        assert saved_citation.chunk_id == old_chunk_id
        assert "Plot 42" in saved_citation.excerpt

        historical_chunk = store.get_chunk_by_id(old_chunk_id, include_inactive=True)
        assert historical_chunk is not None
        assert historical_chunk.metadata["chunk_version"] == 1
        assert historical_chunk.metadata["is_active"] is False
        assert "Plot 42" in historical_chunk.content

        # Inactive historical chunk is excluded when include_inactive=False
        assert store.get_chunk_by_id(old_chunk_id, include_inactive=False) is None

        # 6. Current hybrid retrieval returns ONLY the active v3 chunk (no duplicates)
        hits_current = store.hybrid_search(
            "Pune warehouse notice",
            emb_v2.embed_query("Pune warehouse notice"),
            RetrievalFilters(domain="generic", organization_id=org.id),
            top_k=10,
        )
        assert len(hits_current) == 1
        assert "Plot 88" in hits_current[0].content
        assert hits_current[0].metadata["chunk_version"] == 3
        assert hits_current[0].metadata["is_active"] is True

        # Total generations preserved: v1 (superseded), v2 (superseded), v3 (active)
        all_versions = (
            session.execute(
                select(KnowledgeChunk)
                .where(KnowledgeChunk.source_id == source.id)
                .order_by(KnowledgeChunk.chunk_version.asc())
            )
            .scalars()
            .all()
        )
        assert [(c.chunk_version, c.is_active) for c in all_versions] == [
            (1, False),
            (2, False),
            (3, True),
        ]

    engine.dispose()


@pytest.mark.integration
def test_failed_indexing_rolls_back_without_partial_updates(tmp_path: Path) -> None:
    """Failed upsert or reindex must leave previously active chunks & metadata intact."""
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'rollback_idx.db').as_posix()}")
    engine = build_engine(cfg)
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    emb_384 = MockEmbeddingProvider(model_name="mock-384", model_version="1.0", dimension=384)
    emb_bad = MockEmbeddingProvider(model_name="mock-bad", model_version="2.0", dimension=128)

    with unit_of_work(sf) as session:
        src = KnowledgeSource(domain="generic", title="Rollback Doc", version="1.0")
        session.add(src)
        session.flush()
        store = SQLAlchemyVectorStore(session)
        orig_chunk_id = uuid.uuid4()
        store.upsert_knowledge_chunks(
            source_id=src.id,
            records=[
                ChunkIndexRecord(
                    chunk_id=orig_chunk_id,
                    source_id=src.id,
                    chunk_index=0,
                    content="Stable original chunk content.",
                    embedding=emb_384.embed_query("Stable original chunk content."),
                )
            ],
            model_name=emb_384.model_name,
            model_version="1.0",
            dimension=384,
            provider_name="mock",
        )

        # Attempt upsert with one invalid vector length in batch -> must raise & preserve v1 active
        with pytest.raises(EmbeddingDimensionMismatchError):
            store.upsert_knowledge_chunks(
                source_id=src.id,
                records=[
                    ChunkIndexRecord(
                        chunk_id=uuid.uuid4(),
                        source_id=src.id,
                        chunk_index=0,
                        content="Replacement 0",
                        embedding=emb_384.embed_query("Replacement 0"),
                    ),
                    ChunkIndexRecord(
                        chunk_id=uuid.uuid4(),
                        source_id=src.id,
                        chunk_index=1,
                        content="Bad vector",
                        embedding=emb_bad.embed_query("Bad vector"),
                    ),
                ],
                model_name=emb_384.model_name,
                model_version="1.0",
                dimension=384,
                provider_name="mock",
            )

        # Original chunk MUST remain active with zero partial inserts
        rows = (
            session.execute(
                select(KnowledgeChunk).where(KnowledgeChunk.source_id == src.id)
            )
            .scalars()
            .all()
        )
        assert len(rows) == 1
        assert rows[0].id == orig_chunk_id
        assert rows[0].is_active is True

        # Simulate mid-reindex provider crash after partial batch computation
        class _FailingProvider(MockEmbeddingProvider):
            def embed_texts(self, texts: list[str]):
                raise RuntimeError("Simulated embedding provider failure")

        with pytest.raises(RuntimeError, match="Simulated embedding provider failure"):
            EmbeddingIndexer().reindex_all_knowledge_sources(
                session, _FailingProvider(model_name="broken", model_version="9.9", dimension=384)
            )

        meta = EmbeddingIndexer().get_active_metadata(session)
        assert meta is not None
        assert meta.model_name == "mock-384"
        assert meta.model_version == "1.0"

    engine.dispose()


@pytest.mark.postgres
def test_live_postgres_pgvector_cosine_and_citation_preservation() -> None:
    """Real PostgreSQL + pgvector test (skipped unless TEST_POSTGRES_URL is configured)."""
    pg_url = os.environ.get("TEST_POSTGRES_URL")
    if not pg_url:
        pytest.skip("TEST_POSTGRES_URL is not set; live PostgreSQL+pgvector test skipped.")

    cfg = Settings(database_url=pg_url)
    engine = build_engine(cfg)
    sf = create_session_factory(engine)
    emb_v1 = MockEmbeddingProvider(model_name="pg-test", model_version="1.0", dimension=384)
    emb_v2 = MockEmbeddingProvider(model_name="pg-test", model_version="2.0", dimension=384)

    with unit_of_work(sf) as session:
        src = KnowledgeSource(domain="pg_test", title="PG Test Doc", version="1.0")
        session.add(src)
        session.flush()

        store = SQLAlchemyVectorStore(session)
        c1_id = uuid.uuid4()
        store.upsert_knowledge_chunks(
            source_id=src.id,
            records=[
                ChunkIndexRecord(
                    chunk_id=c1_id,
                    source_id=src.id,
                    chunk_index=0,
                    content="Maharashtra MIDC warehouse lease compliance evidence.",
                    embedding=emb_v1.embed_query(
                        "Maharashtra MIDC warehouse lease compliance evidence."
                    ),
                )
            ],
            model_name=emb_v1.model_name,
            model_version="1.0",
            dimension=384,
            provider_name="mock",
        )
        hits = store.similarity_search(
            emb_v1.embed_query("MIDC warehouse"),
            RetrievalFilters(domain="pg_test"),
            top_k=5,
        )
        assert len(hits) == 1
        assert hits[0].metadata["search_backend"] == "pgvector"

        EmbeddingIndexer().reindex_all_knowledge_sources(session, emb_v2, domain="pg_test")
        assert store.get_chunk_by_id(c1_id, include_inactive=True) is not None
        session.rollback()

    engine.dispose()
