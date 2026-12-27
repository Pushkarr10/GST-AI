# Milestone 0 — Foundation Repository Audit

**Audit date**: 2026-12-24
**Scope**: Full source-code inspection of Layer A (`backend/app/`), Layer B (`domain_packs/gst/`), migrations, Docker/packaging, configuration, and tests.
**Mode**: Read-only audit (no source files, schemas, or dependencies modified).

## 1. Executive Summary

The repository provides a clean, well-structured two-layer FastAPI skeleton that passes **19/19 automated tests on SQLite with mock providers** (verified directly during this audit via `.\.venv\Scripts\python.exe -m pytest -v` — `19 passed in 6.83s`).

However, inspecting the actual code rather than the implementation summary reveals **critical runtime gaps on PostgreSQL**, **unwired configuration/extension points**, **one severe citation-history data-loss bug**, and **zero live tests against PostgreSQL, pgvector, real LLMs, real embeddings, real OCR, or real speech models**.

### Headline Findings

1. **P0 Blocker (PostgreSQL runtime crash)**: `KnowledgeChunk.embedding.cosine_distance(...)` in `backend/app/infrastructure/database/vector_store.py:296` raises `AttributeError: Neither 'InstrumentedAttribute' object nor 'Comparator' object associated with KnowledgeChunk.embedding has an attribute 'cosine_distance'` because `EmbeddingVector` (`base.py:59`) is a custom `TypeDecorator` without `comparator_factory`. It was never caught because tests only execute the SQLite fallback branch.
2. **P0 Data-loss bug (Citation traceability)**: `SQLAlchemyVectorStore.upsert_knowledge_chunks` (`vector_store.py:172`) runs `DELETE FROM knowledge_chunks WHERE source_id = ...` before re-inserting chunks with new UUIDs (`indexer.py:87`). Because `citations.chunk_id` has `ondelete="CASCADE"` (`models.py:349`), re-indexing silently deletes historical citations.
3. **P1 Transactional bug (Lost failure status)**: On document processing errors, `DocumentProcessingPipeline.ingest_upload` (`pipeline.py:181-189`) sets `processing_status = FAILED`, flushes, and re-raises — causing `get_db()` (`dependencies.py:62-64`) to roll back the `FAILED` status while leaving the uploaded file orphaned in `storage/uploads/`.
4. **P1 Multilingual filename bug**: `sanitize_filename('भाडेकरार.pdf')` returns `'pdf'` (confirmed via Python check), causing Marathi-named uploads to fail extension validation.
5. **P1 Unverified live integrations**: No Docker/PostgreSQL instance exists on this audit host. Ollama, OpenAI-compatible adapters, `sentence-transformers`, Tesseract, and `faster-whisper` have **not** been executed against real services or model weights.

## 2. Actual Current Architecture (Verified from Code)

The existing diagram in `docs/architecture/overview.md` inaccurately shows `Cases --> Registry` and `AI --> Registry`. In reality, **only API routes** query `DomainPackRegistry` directly; `CaseService`, `WorkflowEngine`, and `StructuredExtractionService` receive extracted primitives (workflow definitions, schemas, prompts). Voice endpoints are isolated from cases, conversations, and RAG.

```mermaid
flowchart TB
    Client["Client / API Consumer"] --> MW["RequestContextMiddleware + ExceptionHandlers\n(api/middleware/http.py)"]
    MW --> Routes["FastAPI Routes (api/routes/* — 24 endpoints)"]

    subgraph LayerA["Layer A: Common AI Infrastructure (backend/app/)"]
        Routes --> CaseSvc["CaseService + WorkflowEngine + AuditService"]
        Routes --> ConvSvc["ConversationService"]
        Routes --> DocPipe["DocumentProcessingPipeline\n(PyMuPDF, python-docx, Text, OCRService)"]
        Routes --> KIngest["KnowledgeIngestionPipeline"]
        Routes --> RAG["HybridRAGService + ComplianceOrchestrator"]
        Routes --> Ext["StructuredExtractionService"]
        Routes --> Voice["STTService / TTSService\n(isolated from Case/Conv/RAG)"]

        DocPipe --> Storage["LocalFileStorageProvider\n(uploads/ processed/ generated/)"]
        DocPipe --> DB["SQLAlchemy 2.0 ORM\n(PG+pgvector BROKEN on cosine_distance;\nSQLite fallback tested)"]
        KIngest --> VS["SQLAlchemyVectorStore\n(RRF fusion)"]
        RAG --> VS
        VS --> DB
        CaseSvc --> DB
        ConvSvc --> DB
        Ext --> DB

        RAG --> LLM["LLMService / EmbeddingService"]
        Ext --> LLM
        LLM --> Prov["ProviderBundle\n(mock tested; Ollama/OpenAI/ST/Tesseract/Whisper untested)"]
        Voice --> Prov
        DocPipe --> Prov
    end

    subgraph LayerB["Layer B: Domain Packs (domain_packs/)"]
        Reg["DomainPackRegistry"] --> GST["gst/ (scaffold only)"]
    end

    Routes --> Reg
    Dead["Disconnected / Unused:\nEventBus, User table/API, GeneratedArtifact API,\ntts_language_providers, DomainPack.get_validators(),\nGST outputs/ & knowledge/"]

    style Dead stroke-dasharray: 5 5
    style Voice stroke-dasharray: 5 5
```

## 3. Repository Structure Check

- `backend/app/`: Well-partitioned into `core/`, `api/`, `infrastructure/`, `ai/`, `rag/`, `documents/`, `voice/`, `cases/`, `conversations/`, `workflows/`, `audit/`.
- `backend/migrations/`: Single revision `0001_initial_schema.py` creating 15 tables, `vector` extension, `GIN`, and `HNSW` indexes on PostgreSQL. Offline SQL generation (`alembic upgrade head --sql` against PostgreSQL dialect) succeeded with `RC: 0` and confirmed `CREATE EXTENSION IF NOT EXISTS vector`, `vector(384)`, `TSVECTOR`, `USING gin`, and `USING hnsw`.
- `domain_packs/gst/`: Minimal scaffold (`manifest.yaml`, `schemas`, `rules`, `knowledge`, `workflows`, `prompts`, `outputs`). No GST business logic leaks into Layer A.
- `scripts/`: `init_db.py`, `reindex_embeddings.py`, `smoke_test.py`.
- `docs/`: `architecture/overview.md`, `setup/local-development.md`, `setup/extending-system.md`, and `decisions/ADR-001` through `ADR-005`.
- `backend/tests/`: `unit/test_core.py`, `integration/test_rag_and_persistence.py`, `e2e/test_smoke_flow.py`.

## 4. Audit Verification Commands Executed (Read-Only)

| Check | Result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -v` | **19 passed in 6.83s** (SQLite + mock providers only) |
| Offline PostgreSQL DDL (`alembic upgrade head --sql`) | **RC 0**: contains `vector` extension, `vector(384)`, `TSVECTOR`, `GIN`, `HNSW` |
| Compile `KnowledgeChunk.embedding.cosine_distance(...)` | **FAILED**: `AttributeError` (`TDComparator` lacks `cosine_distance`) |
| Compile `KnowledgeChunk.content_tsv.op('@@')(websearch_to_tsquery(...))` | **OK** |
| `sanitize_filename('भाडेकरार.pdf')` | **Returns `'pdf'`** (extension dot lost; Marathi upload breaks) |
| Disconnected symbol scan (`backend/app`) | Confirmed zero callers for `EventBus`, `tts_language_providers`, `get_validators`, `build_scaffold_summary`, `KNOWLEDGE_SOURCE_PLACEHOLDERS` |
| Installed package version audit | Confirmed `pytesseract` and `faster-whisper` NOT installed; `python-json-logger` installed but unused |

## 5. Related Audit Documents

- [component-status.md](component-status.md) — Status matrix (A/B/C/D/E) for every component
- [execution-flows.md](execution-flows.md) — End-to-end call traces for all 7 flows
- [integration-gaps.md](integration-gaps.md) — Bugs, PG vs SQLite gaps, deps/config & test audit
- [next-milestones.md](next-milestones.md) — Prioritized remediation & implementation roadmap
