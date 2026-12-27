# Milestone 1A — Critical Correctness and Data Integrity

**Status**: Complete (PostgreSQL live execution pending infrastructure availability)
**Date**: 2026-12-24
**Scope**: Strictly the two P0 defects identified in Milestone 0. No upload, Docker, voice, real-provider, or GST changes were made.

## 1. Original Defects & Root Causes

### Defect 1 (P0): PostgreSQL Vector Similarity Search Crash
- **Symptom**: `SQLAlchemyVectorStore.similarity_search()` on PostgreSQL called `KnowledgeChunk.embedding.cosine_distance(query_embedding)`, which raised `AttributeError: Neither 'InstrumentedAttribute' object nor 'Comparator' object associated with KnowledgeChunk.embedding has an attribute 'cosine_distance'`.
- **Secondary root cause discovered during fix**: Because `EmbeddingVector.impl = Text`, SQLAlchemy's `TypeDecorator.bind_processor()` ran `EmbeddingVector.process_bind_param()` (returning a raw Python `list[float]`) and bypassed `pgvector.sqlalchemy.Vector`'s `bind_processor()` (which produces the pgvector wire format `'[0.1,0.2,...]'`).
- **Fix**:
  - Defined `EmbeddingVector.Comparator(Vector.Comparator)` and `comparator_factory = Comparator` in `backend/app/infrastructure/database/base.py`.
  - Delegated PostgreSQL `process_bind_param()` and `process_result_value()` to `self.load_dialect_impl(dialect)`'s public `bind_processor()` / `result_processor()`. Zero private pgvector APIs and zero raw SQL workarounds used.
  - Preserved `VECTOR(384)` column spec on PostgreSQL and JSON array serialization on SQLite.

### Defect 2 (P0): Historical Citation Loss on Reindexing
- **Symptom**: `SQLAlchemyVectorStore.upsert_knowledge_chunks()` executed `DELETE FROM knowledge_chunks WHERE source_id = :source_id` and `EmbeddingIndexer.reindex_all_knowledge_sources()` assigned new `uuid.uuid4()` chunk IDs. Because `citations.chunk_id` used `ondelete="CASCADE"`, re-indexing silently deleted historical citations.
- **Additional issues fixed as part of safe reindexing**:
  - `KnowledgeIngestionPipeline.ingest_text()` previously created duplicate `KnowledgeSource` rows on repeated unchanged ingestion.
  - `EmbeddingIndexer.reindex_all_knowledge_sources()` previously mutated `embedding_metadata` before computing new embeddings and without a savepoint, risking partial updates on failure.
- **Fix** (documented in [ADR-006](../decisions/ADR-006-versioned-knowledge-chunks-and-citations.md)):
  - Added `chunk_version`, `is_active`, `superseded_at`, and `content_sha256` to `knowledge_chunks`.
  - Replaced `UNIQUE(source_id, chunk_index)` with `UNIQUE(source_id, chunk_version, chunk_index)` and added `ix_knowledge_chunks_source_active`.
  - Changed `knowledge_chunks.source_id`, `citations.source_id`, and `citations.chunk_id` foreign keys from `ON DELETE CASCADE` to `ON DELETE RESTRICT`.
  - Replaced destructive `DELETE` in `upsert_knowledge_chunks()` with savepoint-wrapped generation append (`is_active=False`, `superseded_at=now` on previous active chunks; `chunk_version = max + 1` on new chunks).
  - Updated `delete_by_source()` to soft-deactivate active chunks instead of hard-deleting.
  - Filtered `_apply_filters()` to `KnowledgeChunk.is_active.is_(True)` so search returns only current active chunks, and added `get_chunk_by_id(..., include_inactive=True)` for historical citation traceability.
  - Added idempotency check in `KnowledgeIngestionPipeline.ingest_text()` for unchanged `(org, domain, source_doc/title, version, checksum_sha256)` while keeping explicit distinct `version`s separate.
  - Pre-computed embeddings for active chunks in `EmbeddingIndexer.reindex_all_knowledge_sources()` before mutating `embedding_metadata`, wrapped in `session.begin_nested()`.

## 2. Files Modified / Added

### Modified
- `backend/app/infrastructure/database/base.py`
- `backend/app/infrastructure/database/models.py`
- `backend/app/infrastructure/database/vector_store.py`
- `backend/app/rag/ingestion/pipeline.py`
- `backend/app/rag/indexing/indexer.py`
- `docs/audit/component-status.md`
- `docs/audit/integration-gaps.md`

### Added
- `backend/migrations/versions/0002_versioned_chunks_and_citation_integrity.py`
- `backend/tests/integration/test_milestone_1a_regression.py`
- `docs/decisions/ADR-006-versioned-knowledge-chunks-and-citations.md`
- `docs/milestones/milestone-1a.md`
- `CHANGELOG.md`

## 3. Database Migration Requirements

- Revision `0002_versioned_chunks_citations` (revises `0001_initial_schema`).
- Verified **offline** for PostgreSQL (`alembic upgrade head --sql` -> `RC: 0`, contains `ON DELETE RESTRICT` and versioned chunk DDL).
- Verified **live** on fresh SQLite via `test_alembic_migration_upgrade_head_on_fresh_sqlite`.
- Apply to an existing PostgreSQL database via:
  ```powershell
  Push-Location backend
  python -m alembic upgrade head
  Pop-Location
  ```
- Existing rows receive defaults `chunk_version = 1`, `is_active = true`, `superseded_at = NULL`, `content_sha256 = NULL`.

## 4. Tests Added & Verification Status

Regression suite: `backend/tests/integration/test_milestone_1a_regression.py`

| Test | Mode | Covers |
| --- | --- | --- |
| `test_postgres_cosine_distance_expression_compilation_and_binding` | Unit / offline PG dialect | `cosine_distance` -> `<=>`, `VECTOR(384)`, `is_active` filter, wire format `"[0.25,-0.5,0.75]"`, roundtrip |
| `test_ingestion_idempotency_and_changed_source_versioning` | Integration (SQLite fallback) | Initial ingest, repeated unchanged ingest (no dupes), explicit v2 version separation |
| `test_reindex_preserves_historical_citations_and_current_retrieval` | Integration (SQLite fallback) | Initial ingest, citation creation, reindex v2, content update v3, citation & chunk v1 intact, current search returns only v3 |
| `test_failed_indexing_rolls_back_without_partial_updates` | Integration (SQLite fallback) | Invalid vector in batch & mid-reindex provider crash roll back cleanly |
| `test_live_postgres_pgvector_cosine_and_citation_preservation` | `@pytest.mark.postgres` | **SKIPPED** (no `TEST_POSTGRES_URL` / Docker PG on this host) |

## 5. Final Live PostgreSQL Verification Attempt

**Result: BLOCKED — Docker Desktop & local PostgreSQL are not installed on this host.**

Checked on 2026-12-24 (no application code modified; SQLite was NOT used to simulate PostgreSQL):

- `docker` / `docker-compose` / `psql` / `postgres` on `PATH`: **not found**.
- `C:\Program Files\Docker\Docker\resources\bin\docker.exe`: **missing**.
- `C:\Program Files\Docker\Docker\Docker Desktop.exe`: **missing**.
- `%LOCALAPPDATA%\Programs\Docker` and `%LOCALAPPDATA%\Docker`: **missing**.
- `C:\Program Files\PostgreSQL`: **missing**.
- `wsl.exe` exists at `C:\Windows\system32\wsl.exe`, but no Docker Desktop or host PostgreSQL binary is available.

### Steps Required Once Docker Desktop Is Available

Run these commands from the repository root in PowerShell against an isolated disposable container (leaving any development database untouched):

```powershell
# 1. Start a disposable pgvector PostgreSQL 16 container on an isolated port
docker run -d --name pg_verify_1a `
  -e POSTGRES_USER=test_user `
  -e POSTGRES_PASSWORD=test_pass `
  -e POSTGRES_DB=compliance_verify_1a `
  -p 55432:5432 `
  pgvector/pgvector:pg16

# 2. Apply migrations 0001 -> 0002 against the clean test database
$env:DATABASE_URL="postgresql+psycopg://test_user:test_pass@localhost:55432/compliance_verify_1a"
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location

# 3. Run the live PostgreSQL integration test suite
$env:TEST_POSTGRES_URL=$env:DATABASE_URL
.\.venv\Scripts\python.exe -m pytest -v -m postgres

# 4. Tear down disposable container
docker rm -f pg_verify_1a
```

> **Note**: Before closing live verification, also confirm `test_live_postgres_pgvector_cosine_and_citation_preservation` inserts a `Citation` row, updates chunk content (not only reindexing unchanged content), checks `SELECT extname FROM pg_extension WHERE extname='vector'`, verifies normal retrieval returns only active chunks, and verifies `get_chunk_by_id(..., include_inactive=True)` returns the superseded chunk.

## 6. Remaining Limitations (Out of Scope for 1A)

- **Live PostgreSQL + pgvector execution was NOT performed on this host** (Docker/PostgreSQL not installed). Run `TEST_POSTGRES_URL=postgresql+psycopg://... pytest -m postgres` against a live `pgvector/pgvector:pg16` instance to complete live verification.
- `--domain`-scoped reindexing in `EmbeddingIndexer` still updates the single global `embedding_metadata` row; multi-domain heterogeneous embedding indices are not yet supported.
- Inactive chunk generations remain in `knowledge_chunks` (consider a partial HNSW index `WHERE is_active` on PostgreSQL once corpus size grows).
- All P1/P2 audit items (failed upload rollback, Marathi filename sanitization, streaming upload cap, magic-byte validation, Dockerfile `pip install` order, health check degradation, real AI providers, voice turn orchestration, GST logic) remain deferred per Milestone 1A scope.
