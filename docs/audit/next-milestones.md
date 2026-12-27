# Recommended Next Milestones

Based strictly on verified audit findings, the recommended path prioritizes **fixing real P0/P1 foundation defects and proving live PostgreSQL + pgvector execution** before adding real AI models or GST business logic.

---

## Milestone 1 — Core Defect Fixes & PostgreSQL + pgvector Readiness (RECOMMENDED NEXT)

**Goal**: Eliminate every verified P0/P1 defect in Layer A and prove the real PostgreSQL + pgvector + FTS path works end-to-end.

**Scope**:
1. **Fix `EmbeddingVector` comparator (P0)**: Attach `pgvector.sqlalchemy.Vector.comparator_factory` (or dialected operator) on `EmbeddingVector` so `KnowledgeChunk.embedding.cosine_distance(...)` compiles and runs on PostgreSQL.
2. **Preserve citation history on reindex (P0)**: Stop `DELETE + new UUID` cascade-wiping `citations`. Either update embeddings in place (preserving stable `chunk_id`s), use soft-versioned chunk generations, or restrict `citations.chunk_id` FK from `CASCADE` to `RESTRICT`/`SET NULL` (with immutable excerpt snapshot preserved).
3. **Fix failed-upload rollback (P1)**: Commit/persist `processing_status="failed"` and `error_message` cleanly in an independent transaction (or clean up the orphaned upload file on rollback).
4. **Fix upload hardening & Marathi filenames (P1)**:
   - Update `sanitize_filename()` to preserve non-ASCII / Devanagari filenames safely (or fall back to UUID stem + preserved validated extension).
   - Stream/cap upload reads at `max_upload_size_bytes + 1` before buffering.
   - Add real magic-byte header checks for PDF (`%PDF`), DOCX/ZIP (`PK\x03\x04`), PNG, JPEG, TIFF.
5. **Fix `EmbeddingIndexer` domain-scoping & `rag.py` minor bugs (P1/P2)**:
   - Guard against partial-domain reindex corrupting global `embedding_metadata`; check PG vector column dimension before mutating `embedding_metadata`.
   - Forward `rrf_k` into `ComplianceOrchestrator.answer_and_record()` and return `422` if `record_interaction=True` without `organization_id`.
   - Deduplicate `KnowledgeSource` ingestion by checksum/source_document_id (or explicit version bump).
6. **Sync Alembic & Dockerfile & Health Check**:
   - Add missing `effective_from`/`effective_to` indexes and remove duplicate unique indexes in a new migration (or cleanly reconcile before first prod deploy).
   - Fix `Dockerfile` so `pip install` installs the actual package cleanly (and fix `LocalFileStorageProvider.save` category boundary check).
   - Make `/api/v1/health/ready` report `degraded` (and appropriate HTTP code) when `pgvector_enabled=False` on PostgreSQL.
   - Remove unused `python-json-logger` dependency (or adopt it).
7. **Live PostgreSQL + pgvector test gate**:
   - Add `@pytest.mark.postgres` integration tests covering `alembic upgrade head`, `upsert_knowledge_chunks`, HNSW `cosine_distance` search, `websearch_to_tsquery` FTS, hybrid RRF fusion, dimension mismatch rejection, and citation preservation across reindexing.

**Exit Criteria**: All P0/P1 defects resolved; PostgreSQL + pgvector test suite runs green on a live `pgvector/pgvector:pg16` container (Docker or local Postgres).

---

## Milestone 2 — Real Local AI Stack Verification (Embeddings + Ollama + OCR)

**Goal**: Replace mock-only confidence with measured local inference.

**Scope**:
1. Run `SentenceTransformersEmbeddingProvider` (`intfloat/multilingual-e5-small`, dim 384) against English, Marathi, and code-switched queries; verify download caching / non-blocking warmup.
2. Verify `OllamaLLMProvider` end-to-end against a real local model (grounded RAG answers + JSON structured extraction) and extend `retry.py` for HTTP 429/502/503.
3. Validate `TesseractOCRProvider` (`eng+mar`) on a real scanned PDF (`apply_ocr_to_pdf_pages()` path) and image.
4. Add post-generation `[Sn]` citation verification so only actually cited chunks are attached as citations.
5. Add automated tests for `extract_candidates()` against a real Pydantic `target_schema` and conflict-resolution / fact-confirmation API endpoints.

---

## Milestone 3 — End-to-End Voice Turn Pipeline

**Goal**: Connect the currently standalone voice endpoints into the conversation + case + RAG lifecycle.

**Scope**:
1. Add `POST /api/v1/voice/turn` orchestrating: audio upload (size-capped) -> STT -> `ConversationService` -> `ComplianceOrchestrator` -> TTS -> response with transcript, citations, and audio.
2. Wire `Settings.tts_language_providers` into `build_provider_bundle()` / `TTSService`.
3. Evaluate `faster-whisper` and at least one real TTS adapter on sample Marathi, English, and code-switched clips (benchmark WER/latency truthfully).

---

## Milestone 4 — Domain Pack Enforcement & First Vertical (GST)

**Goal**: Make Layer B fully operational before implementing GST compliance workflows.

**Scope**:
1. Wire `DomainPack.get_validators()` and `output_generators` into Layer A APIs/workflows.
2. Fix `WorkflowEngine` to respect conflicting facts during `required_facts` checks and add optimistic locking (`state_version`).
3. Add missing management endpoints (`GET /knowledge/sources`, `DELETE /knowledge/sources/{id}`, `GET /documents`, `GET /facts`, `POST /facts/{id}/confirm`, `GET /audit`, `GeneratedArtifact` endpoints).
4. Fix `cbict_cgst_act_placeholder` typo in `domain_packs/gst/manifest.yaml`.
5. Only **after** Milestones 1–4 are verified, ingest official CBIC/GST knowledge sources and implement the GST domain pack workflow.
