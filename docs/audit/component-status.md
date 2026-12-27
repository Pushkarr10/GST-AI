# Component Status Matrix

Classification legend:

- **A** — Implemented and locally functional (verified against real local libraries/storage/DB)
- **B** — Implemented but only tested with mocks (or SQLite fallback for DB vector/FTS paths)
- **C** — Interface or placeholder only (no real backend implementation wired)
- **D** — Implemented but not integration-tested (real adapter code exists, never executed)
- **E** — Broken or incomplete (confirmed defect or unwired contract)

| Component | Primary File(s) | Status | Evidence & Notes |
| --- | --- | --- | --- |
| Configuration (`Settings`) | `backend/app/config.py` | **E** | Core validation works and is unit-tested, **but** `tts_language_providers` is never wired, and relative paths (`./storage`, `./domain_packs`) depend on CWD. |
| Structured logging | `backend/app/infrastructure/logging/logger.py` | **A** | Custom `JsonFormatter`, request ID `ContextVar`, secret redaction all work; `python-json-logger` dependency is unused. |
| Request middleware & error handlers | `backend/app/api/middleware/http.py` | **A** | Request IDs, timing headers, safe `AppError`/`RequestValidationError`/500 JSON responses work and are tested. |
| Auth extension point (`AuthContext`) | `backend/app/core/security/auth.py`, `dependencies.py` | **C** | Parses optional dev headers (`X-Organization-Id`, `X-User-Id`), always sets `is_authenticated=False`. No JWT/OIDC. |
| File upload validation & sanitization | `backend/app/core/security/files.py` | **E** | Path-traversal and extension checks work for ASCII, **but** `sanitize_filename('भाडेकरार.pdf')` returns `'pdf'`, and promised magic-byte validation is missing. |
| Prompt-safety delimiters | `backend/app/core/security/prompt_safety.py` | **A** | Wraps untrusted text and neutralizes closing `</untrusted_data>` tags; unit-tested. |
| Internal event bus (`EventBus`) | `backend/app/core/events/bus.py` | **C** | Implemented class, **zero callers** anywhere in `backend/app/`. |
| Core provider protocols (8) | `backend/app/core/interfaces/providers.py` | **A** | Clean `Protocol` definitions; minor signature drift on `VectorStoreProvider.upsert_knowledge_chunks` vs implementation (`provider_name` kwarg). |
| `DomainPack` protocol | `backend/app/core/interfaces/domain_pack.py` | **E** | Protocol works for manifest/schema/workflow/prompts, **but** `get_validators()` is never invoked by Layer A. |
| `MockLLMProvider` | `backend/app/infrastructure/providers/llm.py` | **B** | Explicitly flagged `is_mock=True`. Minor quirk: echoes `"User Query:"` header line instead of actual query text. |
| `OllamaLLMProvider` | `backend/app/infrastructure/providers/llm.py` | **D** | Uses `httpx` against `/api/chat` and `/api/tags`. Never tested against live Ollama; retries omit HTTP 429/502/503. |
| `OpenAICompatibleLLMProvider` | `backend/app/infrastructure/providers/llm.py` | **D** | Missing-key `health_check()` is unit-tested; live HTTP completion call is completely untested. |
| `MockEmbeddingProvider` | `backend/app/infrastructure/providers/embeddings.py` | **B** | Deterministic blake2b bag-of-tokens vectors (supports Devanagari). Lexical only, not semantic; flagged `is_mock=True`. |
| `SentenceTransformersEmbeddingProvider` | `backend/app/infrastructure/providers/embeddings.py` | **D** | Package `sentence-transformers 6.3.0` is installed in env, but adapter has never been executed; blocks threadpool on lazy weight download. |
| `OpenAICompatibleEmbeddingProvider` | `backend/app/infrastructure/providers/embeddings.py` | **D** | Missing-key `health_check()` is unit-tested; live call untested; only validates `len(vectors[0])` instead of all returned vectors. |
| `MockOCRProvider` | `backend/app/infrastructure/providers/ocr.py` | **B** | Returns placeholder marker with `is_mock=True`. |
| `TesseractOCRProvider` | `backend/app/infrastructure/providers/ocr.py` | **D** | `pytesseract` is NOT installed and `tesseract` binary is not on PATH; only `is_mock is False` asserted in unit test. |
| `MockSTTProvider` | `backend/app/infrastructure/providers/voice.py` | **B** | Returns placeholder transcript with `is_mock=True`. |
| `FasterWhisperSTTProvider` | `backend/app/infrastructure/providers/voice.py` | **D** | `faster-whisper` is NOT installed; never executed. |
| `MockTTSProvider` | `backend/app/infrastructure/providers/voice.py` | **B** | Returns 100ms silent 16kHz PCM WAV. **No real TTS provider adapter exists.** |
| Language detector (`detect_script_language`) | `backend/app/voice/language/detector.py` | **A** | Unicode Devanagari/Latin script-ratio heuristic; unit-tested for en/mr/code-switched. Cannot distinguish Marathi vs Hindi. |
| `STTService` / `TTSService` | `backend/app/voice/stt/`, `backend/app/voice/tts/` | **B** | Decoupled services work with mocks; `TTSService` per-language routing is unit-tested but **not wired** to `Settings.tts_language_providers`. |
| `LocalFileStorageProvider` | `backend/app/infrastructure/storage/local.py` | **A** | Immutable `uploads/`, path-traversal check, SHA-256 helper work and are tested. Minor gap: `save()` checks `root_dir`, not `root_dir / category`. |
| SQLAlchemy ORM models (15 tables) | `backend/app/infrastructure/database/models.py` | **B** | Milestone 1A fixed `EmbeddingVector` comparator/binding and switched `knowledge_chunks`/`citations` to versioned rows + `ON DELETE RESTRICT`. `users`/`generated_artifacts` still have no write services or APIs. |
| Alembic migration `0001_initial_schema` & `0002_versioned_chunks_citations` | `backend/migrations/versions/` | **B** | Verified on SQLite runtime and offline PG SQL generation (`RC: 0`), **not** yet run on live PostgreSQL; `0001` still lacks `effective_from`/`effective_to` indexes and has 3 redundant indexes. |
| `SQLAlchemyVectorStore` — PostgreSQL path | `backend/app/infrastructure/database/vector_store.py` | **D** | Milestone 1A fixed `cosine_distance` (`<=>`) compilation, `VECTOR(384)` dimension spec, and pgvector wire binding (`[0.25,-0.5,0.75]`). Live PG execution still pending (`@pytest.mark.postgres` skipped without `TEST_POSTGRES_URL`). |
| `SQLAlchemyVectorStore` — SQLite fallback | `backend/app/infrastructure/database/vector_store.py` | **B** | Python cosine + token overlap + RRF tested and working. Clearly tagged `sqlite_fallback` / `sqlite_keyword_fallback`. |
| `PDFDocumentParser` (`pymupdf`) | `backend/app/documents/parsers/pdf_parser.py` | **A** | Real PDF text extraction verified in integration & E2E tests. Scanned-page threshold (`< 25 chars`) not yet tested on a real scanned PDF. |
| `DOCXDocumentParser` (`python-docx`) | `backend/app/documents/parsers/docx_parser.py` | **A** | Real DOCX extraction verified in integration test (table extraction path not covered by tests). |
| `TextDocumentParser` | `backend/app/documents/parsers/text_parser.py` | **D** | Implemented cleanly, no dedicated unit/integration test covers `.txt`/`.md` uploads. |
| `OCRService` | `backend/app/documents/ocr/service.py` | **B** | Image path tested via mock OCR. `apply_ocr_to_pdf_pages()` path is **untested**. |
| `BaselineRuleClassifier` | `backend/app/documents/classification/classifier.py` | **A** | Extension-to-type lookup only (no content/domain classification). |
| `DocumentProcessingPipeline` | `backend/app/documents/processing/pipeline.py` | **E** | Happy path works locally, **but**: (1) `FAILED` status is rolled back by `get_db()` on exception; (2) `DocumentChunk` embeddings bypass `EmbeddingMetadata` & dim checks; (3) no streaming size limit before `file.read()`. |
| `TextChunker` | `backend/app/rag/chunking/chunker.py` | **A** | Heading-aware overlapping chunker preserves page/section metadata; unit-tested. |
| `KnowledgeIngestionPipeline` | `backend/app/rag/ingestion/pipeline.py` | **B** | Milestone 1A added idempotent re-ingest (no duplicate source/chunks for unchanged checksum+version) and version-preserving updates inside a savepoint. Still double-chunks/embeds uploaded docs and lacks audit event. |
| `EmbeddingIndexer` & `reindex_embeddings.py` | `backend/app/rag/indexing/indexer.py`, `scripts/reindex_embeddings.py` | **B** | Milestone 1A fixed citation loss (append-only generations) and pre-computes embeddings inside a savepoint before mutating metadata. Remaining gap: `--domain` scoped reindex still shares global `embedding_metadata`. |
| `reciprocal_rank_fusion` | `backend/app/rag/reranking/rrf.py` | **A** | Transparent score fusion preserving per-channel ranks and scores; unit-tested. |
| Citation builder & persistence | `backend/app/rag/citations/builder.py` | **A** | Rejects unretrieved `chunk_id`s; persists tied to message/case. Caveat: cites all retrieved chunks regardless of which `[Sn]` tags appear in the LLM answer. |
| `HybridRAGService` & `ComplianceOrchestrator` | `backend/app/rag/retrieval/service.py`, `backend/app/ai/orchestration/service.py` | **B** | Tested end-to-end with mock LLM/embeddings on SQLite. Minor bugs: `rrf_k` not forwarded to orchestrator; `record_interaction=true` silently skipped if `org_id` missing. |
| `StructuredExtractionService` | `backend/app/ai/extraction/service.py` | **B** | Conflict detection & provenance persistence tested via direct service calls. `extract_candidates()` tested only with mock returning `facts: []`, does **not** validate extracted values against `target_schema`, and lacks API tests. |
| `CaseService` | `backend/app/cases/service.py` | **A** | Org-isolated CRUD and resumable snapshot work; `artifacts` returned by service are dropped by `CaseResumeResponse` route. |
| `ConversationService` | `backend/app/conversations/service.py` | **A** | Org-isolated creation and ordered message persistence work and are tested. |
| `WorkflowEngine` | `backend/app/workflows/engine.py` | **A** | Explicit validated transitions and history logging work. `required_facts` guard exists in code but is **untested** and ignores `conflicting` duplicates. |
| `AuditService` | `backend/app/audit/service.py` | **A** | Append-only recording with secret redaction works for case/doc/workflow routes. Missing on knowledge ingest and extraction routes. |
| `DomainPackRegistry` | `backend/app/domain_registry.py` | **A** | Discovers `domain_packs/<name>/` and registers protocol-compliant packs cleanly. |
| GST Domain Pack (`domain_packs/gst/`) | `domain_packs/gst/*` | **C** | Scaffold only (`status: "scaffold"`). `build_scaffold_summary` and `KNOWLEDGE_SOURCE_PLACEHOLDERS` are unreferenced; `manifest.yaml` has `cbict_cgst_act_placeholder` typo. |
| Docker / Compose setup | `Dockerfile`, `docker-compose.yml` | **D** | Not executed on this host (no Docker CLI). `pip install .` runs before copying `backend/`/`domain_packs/` so it installs zero project packages. |
| Health endpoint (`/api/v1/health`) | `backend/app/api/routes/health.py` | **E** | Returns HTTP 200 and `"healthy"` even if PostgreSQL `pgvector_enabled=False` or configured providers are `unavailable`. |
