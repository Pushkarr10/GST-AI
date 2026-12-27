# ADR-006: Append-Only Versioned Knowledge Chunks & Non-Cascading Citation Integrity

- **Status**: Accepted (Milestone 1A)
- **Context**: In the initial implementation, `SQLAlchemyVectorStore.upsert_knowledge_chunks()` executed `DELETE FROM knowledge_chunks WHERE source_id = :source_id` before re-inserting chunks, and `EmbeddingIndexer` generated new UUIDs for every chunk. Because `citations.chunk_id` declared `ondelete="CASCADE"`, re-indexing or updating a knowledge source silently destroyed historical `Citation` rows, breaking audit traceability for previously generated answers.
- **Decision**:
  1. Treat `knowledge_chunks` as **append-only versioned generations** per `source_id` using `chunk_version` (monotonically increasing int), `is_active` (bool), `superseded_at` (nullable UTC timestamp), and `content_sha256`.
  2. Replace `UNIQUE(source_id, chunk_index)` with `UNIQUE(source_id, chunk_version, chunk_index)` and add `ix_knowledge_chunks_source_active(source_id, is_active)`.
  3. Change `knowledge_chunks.source_id`, `citations.source_id`, and `citations.chunk_id` foreign keys from `ON DELETE CASCADE` to `ON DELETE RESTRICT` so historical evidence cannot be silently wiped.
  4. On `upsert_knowledge_chunks()` (and `reindex_all_knowledge_sources()`), execute inside a SQLAlchemy savepoint (`begin_nested()`), validate dimensions upfront, mark previous active chunks `is_active=False` + `superseded_at=now`, and insert the new active generation.
  5. Restrict standard similarity/keyword/hybrid retrieval queries to `KnowledgeChunk.is_active IS TRUE` while providing `get_chunk_by_id(..., include_inactive=True)` for historical citation traceability.
  6. Make `KnowledgeIngestionPipeline.ingest_text()` idempotent for unchanged `(organization_id, domain, source_document_id/title, version, checksum_sha256)` while keeping distinct explicit `version` rows separate.
- **Trade-offs**:
  - **Pros**: Zero silent loss of historical citations; atomic rollback on failed upsert/reindex via savepoints; clear audit trail of source content & embedding generations; unchanged re-ingestion avoids duplicates.
  - **Cons**: Storage grows with each reindex generation until an explicit retention/archival job is introduced (never deleting rows referenced by `citations`). Inactive chunks remain in the same table and rely on `is_active=True` filtering (consider a partial HNSW index `WHERE is_active` on PostgreSQL when corpus size grows large).
