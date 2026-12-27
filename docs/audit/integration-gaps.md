# Integration Gaps, Database Audit & Technical Risks

Findings are ranked by severity: **P0** (runtime crash / data loss), **P1** (correctness / security / major gap), **P2** (maintainability / contract drift), **P3** (polish / cleanup).

---

## 1. Database Audit: SQLAlchemy Models vs Alembic vs SQLite vs PostgreSQL

| Area | Finding | Severity |
| --- | --- | --- |
| **Vector similarity query on PostgreSQL** | **FIXED (Milestone 1A — offline SQL verified; live PG pending)**: `EmbeddingVector` now defines `Comparator(Vector.Comparator)` and delegates bind/result processing to `load_dialect_impl(dialect)`. Verified `<=>` compilation, `VECTOR(384)`, and `"[0.25,-0.5,0.75]"` wire binding. | **P0 → Resolved (D)** |
| **Citation cascade-delete on reindex/re-upsert** | **FIXED (Milestone 1A)**: `knowledge_chunks` now uses append-only `chunk_version` + `is_active` + `superseded_at` + `content_sha256` inside savepoints, and `citations` / `knowledge_chunks` FKs use `ON DELETE RESTRICT`. Regression-tested on SQLite. | **P0 → Resolved (B)** |
| **Lost `FAILED` status on upload error** | `ingest_upload()` sets `processing_status=FAILED`, flushes, and re-raises (`pipeline.py:181-189`), triggering `session.rollback()` in `get_db()` (`dependencies.py:62-64`). The DB row disappears while the uploaded file remains in `storage/uploads/`. | **P1** |
| **Alembic vs ORM index drift** | `KnowledgeSource.effective_from` and `effective_to` declare `index=True` in `models.py:245-246`, omitted in `0001_initial_schema.py:263-264`. | **P2** |
| **Redundant indexes in migration** | `organizations.slug`, `embedding_metadata.index_name`, and `workflow_states.case_id` declare `unique=True` AND separate non-unique `create_index(...)` calls in `0001_initial_schema.py`. | **P3** |
| **Offline vs live PG verification** | `alembic upgrade head --sql` (PostgreSQL dialect) emits `CREATE EXTENSION IF NOT EXISTS vector`, `vector(384)`, `TSVECTOR`, `GIN`, and `HNSW` cleanly (`RC: 0`), **but** migration has never run on a live PostgreSQL 16 server. | **P1** |
| **PG vs SQLite search semantics** | SQLite fallback uses exact Python cosine + Unicode regex token overlap (including Devanagari). PostgreSQL uses HNSW approximate cosine + `websearch_to_tsquery('simple', ...)`. Filtered HNSW queries (`JOIN knowledge_sources` + `WHERE domain = ...`) may return fewer than `top_k` rows under pgvector defaults without iterative scans or pre-filtering considerations. | **P1** |
| **`content_tsv` maintenance** | PostgreSQL `content_tsv` is populated manually via `UPDATE` inside `upsert_knowledge_chunks()` (`vector_store.py:194-202`), not via a `GENERATED ALWAYS AS` column or trigger. Direct SQL updates leave `content_tsv` stale. | **P2** |
| **Fixed `vector(384)` DDL** | `DEFAULT_EMBEDDING_DIMENSION = 384` is hardcoded in `models.py:38` and baked into `0001_initial_schema.py`. Switching to `BAAI/bge-m3` (1024-dim) requires an Alembic migration + reindex. | **P2** |
| **Unprotected `DocumentChunk` embeddings** | `DocumentChunk` has no `embedding_model_version`, no `content_tsv`, no HNSW index, no `EmbeddingMetadata` check, and is never queried by RAG retrieval. | **P2** |
| **Unused schema tables** | `users` and `generated_artifacts` exist in ORM + migration with zero write services or API routes (`CaseService.get_resumable_snapshot()` queries `artifacts`, but `CaseResumeResponse` drops it). | **P2** |

---

## 2. Functional, Security & Contract Gaps

| Gap | Location | Severity |
| --- | --- | --- |
| Marathi/non-ASCII filenames stripped to `'pdf'` | `backend/app/core/security/files.py:10,32` (confirmed: `sanitize_filename('भाडेकरार.pdf') == 'pdf'`) | **P1** |
| Unbounded upload read into memory before max-size check | `api/routes/documents.py:41`, `api/routes/voice.py:21` | **P1** |
| No magic-byte verification despite comment | `core/security/files.py:20` | **P1** |
| `domain`-scoped reindex corrupts global `embedding_metadata` | `rag/indexing/indexer.py:48-68` updates the single global row even when `--domain` filters sources; also mutates metadata before checking PG column dim. | **P1** |
| `LocalFileStorageProvider.save()` allows cross-category traversal via `../processed/...` | `infrastructure/storage/local.py:45-47` validates against `root_dir`, not `root_dir / category`. | **P2** |
| `rrf_k` silently dropped when `record_interaction=True` | `api/routes/rag.py:80-91` does not pass `rrf_k` into `ComplianceOrchestrator.answer_and_record()`. | **P2** |
| `record_interaction=True` silently skipped when `organization_id` is omitted | `api/routes/rag.py:80` | **P2** |
| `health.py` returns HTTP 200 `"healthy"` even when PG `pgvector_enabled=False` or providers are `unavailable` | `api/routes/health.py:22-33` | **P2** |
| `StructuredExtractionService.extract_candidates()` never validates facts against `target_schema` | `ai/extraction/service.py:81-100` | **P2** |
| `extraction.py` does not verify `source_document_id`/`source_message_id` ownership or extract text from them | `api/routes/extraction.py:27-66` | **P2** |
| Conflict resolution flow missing (no list/confirm/resolve fact API; `user_confirmed=True` leaves prior `conflicting` rows stale) | `ai/extraction/service.py:167`, `api/routes/extraction.py` | **P2** |
| `WorkflowEngine` ignores conflicting facts when checking `required_facts` and lacks optimistic locking | `workflows/engine.py:143-166` | **P2** |
| `RAGAnswerResult` cites all retrieved chunks instead of verified cited `[Sn]` references | `rag/retrieval/service.py:107-115` | **P2** |
| Voice endpoints completely disconnected from conversations, cases, RAG, auth/org scope, and audit | `api/routes/voice.py` | **P2** |
| `KnowledgeSource` re-ingestion creates duplicates (no checksum/source_doc dedup) | **RESOLVED (Milestone 1A)** for unchanged `(org, domain, source_doc/title, version, checksum)` in `rag/ingestion/pipeline.py` | **Resolved (B)** |
| `AuditService` not called on knowledge ingestion or fact extraction | `api/routes/knowledge.py`, `api/routes/extraction.py` | **P2** |
| `OpenAICompatibleEmbeddingProvider` only validates `vectors[0]` length; retries miss HTTP 429/502/503 | `infrastructure/providers/embeddings.py:243`, `providers/retry.py:10` | **P2** |
| `VectorStoreProvider.upsert_knowledge_chunks` protocol omits `provider_name` kwarg present on implementation | `core/interfaces/providers.py:208` vs `vector_store.py:142` | **P3** |
| `MockLLMProvider` echoes `"User Query:"` instead of actual query line | `infrastructure/providers/llm.py:43` | **P3** |
| Typo `cbict_cgst_act_placeholder` in GST manifest | `domain_packs/gst/manifest.yaml:14` | **P3** |

---

## 3. Disconnected / Unwired Modules

Confirmed by repository-wide symbol scan:

- `EventBus` (`backend/app/core/events/bus.py`) — zero callers.
- `Settings.tts_language_providers` (`config.py:95`, `.env.example:65`) — never wired in `factory.py` or `main.py`.
- `DomainPack.get_validators()` (`core/interfaces/domain_pack.py:86`) — never invoked in Layer A.
- `GeneratedArtifact` (`models.py:382`) — queried in `CaseService.get_resumable_snapshot()`, dropped in `CaseResumeResponse`, no write service or API route.
- `User` (`models.py:56`) — no user creation/lookup API or service.
- `build_scaffold_summary` (`domain_packs/gst/outputs/__init__.py`) and `KNOWLEDGE_SOURCE_PLACEHOLDERS` (`domain_packs/gst/knowledge/__init__.py`) — unreferenced.
- Missing CRUD/read endpoints: list/delete knowledge sources, list documents per case, list/resolve facts, list audit events directly.

---

## 4. Dependencies & Configuration Audit

### `pyproject.toml` vs Installed Environment (Python 3.14.6 in `.venv` via Anaconda)

- **Python version note**: `pyproject.toml` declares `requires-python = ">=3.12"`, `Dockerfile` uses `python:3.12-slim`, while this local audit host runs **Python 3.14.6**. Compatibility on Python 3.12 itself has not been executed on this host.
- **Unused dependency**: `python-json-logger` is declared in `pyproject.toml:22` and installed (`4.0.0`), **but never imported** (`logger.py` implements its own `JsonFormatter`).
- **Transitive-only dependency**: `python-dotenv` is declared in `pyproject.toml:21` and never imported directly (used internally by `pydantic-settings`).
- **Optional dependencies installed locally**: `sentence-transformers 6.3.0`, `numpy 2.4.6` (never executed in tests).
- **Optional dependencies NOT installed locally**: `pytesseract`, `faster-whisper`.
- **No lockfile**: Only lower-bound `>=` pins exist in `pyproject.toml` (installed versions are very recent — e.g., `fastapi 0.168.4`, `pydantic 2.13.4`, `sqlalchemy 2.0.51`, `pgvector 0.5.1`, `pymupdf 2.1`). Reproducible Docker builds are not locked.
- **Dockerfile packaging bug**: `Dockerfile:18-20` runs `pip install .` **before** copying `backend/`, `domain_packs/`, and `scripts/`. Because `setuptools.packages.find` runs at install time, it installs dependencies only and an empty project wheel; runtime relies solely on `ENV PYTHONPATH=/app/backend:/app`.
- **Docker Compose config note**: `POSTGRES_HOST` and `POSTGRES_PORT` appear in `.env.example` but are not fields in `Settings` (`POSTGRES_PORT` is used by `docker-compose.yml` port mapping; `POSTGRES_HOST` is unused).
- **CWD sensitivity**: `storage_root=./storage` and `domain_packs_dir=./domain_packs` are relative paths; running `uvicorn` from `backend/` silently fails to discover domain packs.
- **No real TTS SDK/adapter dependency**: Only `MockTTSProvider` exists.

---

## 5. Testing Quality Audit

`.\.venv\Scripts\python.exe -m pytest -v` ran cleanly during this audit: **19 passed in 6.83s**.

| Test Suite | Real Components Exercised | Mocked / Fallback Components | Critical Untested Gaps |
| --- | --- | --- | --- |
| `unit/test_core.py` (13 tests) | Pydantic `Settings`, `sanitize_filename`, `validate_safe_path`, `LocalFileStorageProvider`, `wrap_untrusted_text`, `redact_sensitive`, `TextChunker`, `reciprocal_rank_fusion`, `build_citations`, `detect_script_language`, `TTSService` | `MockLLMProvider`, `MockEmbeddingProvider`, `MockSTTProvider`, `MockTTSProvider`, `MockOCRProvider`, missing-key `OpenAICompatible*` health checks | Marathi filename sanitization, `local.py` cross-category `../`, `call_with_retry` HTTP errors, `WorkflowEngine.transition()` with `required_facts` |
| `integration/test_rag_and_persistence.py` (5 tests) | Real Alembic `upgrade head` (SQLite), real `PyMuPDF` PDF extraction, real `python-docx` paragraph extraction, real `SQLAlchemy` ORM & transactions, `DomainPackRegistry` | **SQLite DB + fallback cosine/keyword search**, `MockEmbeddingProvider`, `MockLLMProvider`, `MockOCRProvider` | **Live PostgreSQL + pgvector + FTS** (which is why the P0 `cosine_distance` crash slipped through!), DOCX table extraction, `.txt`/`.md` uploads, scanned PDF OCR fallback (`apply_ocr_to_pdf_pages`), failed upload rollback behavior, citation preservation across reindexing |
| `e2e/test_smoke_flow.py` (1 test) | Full FastAPI app lifecycle, HTTP middleware, org isolation, workflow transition validation (409/200), PDF upload, chunking, knowledge ingest, RAG answer, restart persistence | **SQLite DB + fallback search**, `MockLLMProvider`, `MockEmbeddingProvider`, `MockSTTProvider`, `MockTTSProvider` | Does **not** hit `/extraction/extract`, `/extraction/facts`, `/rag/search`, `/documents/{id}`, `/workflows/{id}` GET, `/conversations/{id}/messages` POST; does **not** exercise PostgreSQL, pgvector, or any real model inference |

**Explicit conclusion**: The existing E2E test genuinely verifies FastAPI wiring, SQLite restart persistence, PDF parsing, and mock-mode contracts — it does **NOT** verify PostgreSQL, pgvector, native FTS, real embeddings, real LLMs, real OCR, or real STT/TTS.
