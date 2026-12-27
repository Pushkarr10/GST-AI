# Changelog

All notable changes to this repository will be documented in this file.

## [0.1.1] - 2026-12-24 (Milestone 1A — Critical Correctness & Data Integrity)

### Fixed
- **P0 — PostgreSQL vector similarity search (`EmbeddingVector`)**: Exposed pgvector distance operators (`cosine_distance` -> `<=>`, `l2_distance`, `max_inner_product`, `l1_distance`) via `comparator_factory` and delegated PostgreSQL bind/result processing to `load_dialect_impl(dialect)`'s public `VECTOR` processors instead of returning a raw Python `list`.
- **P0 — Historical citation loss on reindexing**: Replaced destructive `DELETE FROM knowledge_chunks` in `SQLAlchemyVectorStore.upsert_knowledge_chunks()` with append-only versioned chunk generations (`chunk_version`, `is_active`, `superseded_at`, `content_sha256`) inside a savepoint (`begin_nested()`).
- Changed `knowledge_chunks.source_id`, `citations.source_id`, and `citations.chunk_id` foreign keys from `ON DELETE CASCADE` to `ON DELETE RESTRICT` in ORM and migration `0002_versioned_chunks_citations`.
- Made `KnowledgeIngestionPipeline.ingest_text()` idempotent for unchanged `(org, domain, source_document_id/title, version, checksum_sha256)` while preserving distinct explicit versions.
- Made `EmbeddingIndexer.reindex_all_knowledge_sources()` pre-compute active-chunk embeddings before mutating `embedding_metadata` and wrap writes in a savepoint to avoid partial updates on failure.
- Filtered standard vector/keyword/hybrid retrieval to `KnowledgeChunk.is_active IS TRUE` and added `get_chunk_by_id(..., include_inactive=True)` for historical evidence lookup.
- Changed `delete_by_source()` to soft-deactivate active chunks rather than hard-deleting referenced rows.

### Added
- Migration `backend/migrations/versions/0002_versioned_chunks_and_citation_integrity.py`.
- Regression tests in `backend/tests/integration/test_milestone_1a_regression.py` (including `@pytest.mark.postgres` live test).
- `docs/decisions/ADR-006-versioned-knowledge-chunks-and-citations.md` and `docs/milestones/milestone-1a.md`.

## [0.1.0] - 2026-12-24 (Initial Foundation + Milestone 0 Audit)

- Two-layer foundational AI compliance infrastructure (Layer A common infrastructure, Layer B `domain_packs/gst` scaffold).
- Milestone 0 repository audit documents under `docs/audit/`.
