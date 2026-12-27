# Execution Flows Audit

Traces of the 7 core flows using actual file paths, function names, and verified gaps.

---

## Flow 1: API Request -> Service -> Database

1. HTTP request enters `RequestContextMiddleware.dispatch` (`backend/app/api/middleware/http.py:22`):
   - Assigns/propagates `X-Request-Id` into `ContextVar` (`logger.py:25`).
   - Measures latency, adds `X-Request-Id` and `X-Process-Time-Ms` headers.
2. FastAPI resolves dependencies (`backend/app/dependencies.py`):
   - `get_container(request)` reads `request.app.state.container`.
   - `get_db(container)` opens a SQLAlchemy `Session`, yields to route, commits on return, rolls back on exception (`dependencies.py:57-66`).
   - `get_auth_context()` parses optional `X-Organization-Id` / `X-User-Id` headers (`is_authenticated=False`).
   - `require_org_id()` verifies org header matches explicit body/query org ID when both are present.
3. Route calls service method (e.g., `cases.create_case` -> `CaseService.create_case`, `AuditService.record`).
4. Exceptions propagate to `register_exception_handlers()` (`http.py:47`):
   - `AppError` -> mapped JSON `ErrorResponse` with HTTP status and `request_id`.
   - `RequestValidationError` -> HTTP 422 JSON.
   - `Exception` -> logged server-side, generic HTTP 500 JSON (no traceback leakage).

**Gaps**:
- `app = create_app()` executes at module import (`main.py:145`), creating engine and loading domain packs eagerly.
- `get_db()` rollback semantics break `FAILED` status persistence in Flow 2.
- `health.py:25` ignores `pgvector_enabled=False` and provider `unavailable` states.

---

## Flow 2: File Upload -> Storage -> Document Extraction

1. `POST /api/v1/documents/upload` -> `upload_document()` (`api/routes/documents.py:25`).
2. `require_org_id()` validates org scope; if `case_id` given, verifies case ownership via `CaseService.get_case()`.
3. `content = await file.read()` buffers the **entire upload in memory** before size validation.
4. `DocumentProcessingPipeline.ingest_upload()` (`documents/processing/pipeline.py:60`):
   - `validate_upload_metadata()` (`core/security/files.py:49`) -> `sanitize_filename()` (strips non-ASCII/Devanagari chars!).
   - `compute_sha256(content)` (`infrastructure/storage/local.py:21`).
   - `LocalFileStorageProvider.save("uploads", ...)` writes immutable original file.
   - Inserts `Document` row (`processing_status="processing"`), calls `session.flush()`.
   - `_extract()` selects image OCR path (for `.png/.jpg/.jpeg/.tiff`) or `ParserRegistry.get_parser()` -> `PDFDocumentParser.parse()` / `DOCXDocumentParser.parse()` / `TextDocumentParser.parse()`.
   - For PDFs with any page `< 25 chars`, calls `OCRService.apply_ocr_to_pdf_pages()`.
   - `clean_extracted_text()` normalizes Unicode NFC and whitespace.
   - `LocalFileStorageProvider.save("processed", ...)` stores extracted `.txt` separately.
   - `BaselineRuleClassifier.classify()` assigns extension-based `document_type`.
   - Updates `Document` to `processing_status="processed"`.
5. Optionally (when `create_chunks=True`): chunks via `TextChunker.chunk_pages()`, embeds via `embedding_provider.embed_texts()` directly (bypassing `EmbeddingService` & `embedding_metadata`), and saves `DocumentChunk` rows.
6. Route records `AuditService.record(event_type="document.uploaded")`.

**Gaps**:
- On failure inside `_extract()`, `ingest_upload()` sets `processing_status=FAILED`, flushes, and re-raises — causing `get_db()` to roll back the DB row while the file remains orphaned on disk.
- No magic-byte verification despite comment in `core/security/files.py:20`.
- `sanitize_filename()` breaks Marathi filenames.
- Unbounded `await file.read()` before max-size check.

---

## Flow 3: Document Text -> Chunking -> Embedding -> Indexing

1. `POST /api/v1/knowledge/ingest` -> `ingest_knowledge_source()` (`api/routes/knowledge.py:17`).
2. Branches on `payload.source_document_id`:
   - **Document path**: `KnowledgeIngestionPipeline.ingest_from_document()` (`rag/ingestion/pipeline.py:105`) loads `Document`, reconstructs `PageText` list (re-grouping `doc.chunks` if multi-page, otherwise using `doc.extracted_text`).
   - **Raw text path**: `KnowledgeIngestionPipeline.ingest_text()` (`rag/ingestion/pipeline.py:24`).
3. `TextChunker.chunk_pages()` / `chunk_text()` (`rag/chunking/chunker.py:34`) produces `ChunkDraft` list with page numbers, detected headings, offsets.
4. Inserts `KnowledgeSource` row with `checksum_sha256` (no duplicate check!).
5. Calls `embedding_provider.embed_texts()` directly (bypasses `EmbeddingService`!).
6. Builds `ChunkIndexRecord` list with fresh `uuid.uuid4()` chunk IDs.
7. `SQLAlchemyVectorStore.upsert_knowledge_chunks()` (`infrastructure/database/vector_store.py:142`):
   - `ensure_embedding_metadata()` verifies/registers model name, version, dimension (and checks `DEFAULT_EMBEDDING_DIMENSION` on PostgreSQL).
   - Validates every vector length matches `dimension`.
   - Executes `DELETE FROM knowledge_chunks WHERE source_id = :id` (**cascades and wipes `citations`!**).
   - Inserts `KnowledgeChunk` rows and flushes.
   - On PostgreSQL only, runs `UPDATE knowledge_chunks SET content_tsv = to_tsvector('simple', coalesce(content, ''))`.

**Gaps**:
- Double chunking & double embedding when uploading a document (`create_chunks=True`) and then ingesting it into the knowledge base.
- `DocumentChunk` rows are never searched by RAG.
- Re-ingesting same document/text creates duplicate `KnowledgeSource` rows.
- Missing `AuditService.record()` call on knowledge ingestion.
- `KnowledgeChunk` deletion cascades to `Citation` rows.

---

## Flow 4: Query -> Hybrid Retrieval -> Citation Generation

1. `POST /api/v1/rag/search` or `POST /api/v1/rag/answer` (`api/routes/rag.py:21`, `:53`).
2. Route builds `RetrievalFilters` with `domain`, `organization_id`, `jurisdiction`, `source_authority`, `document_type`, `version`, `effective_on`.
3. For `/answer`: looks up `pack.get_prompts().get("rag_system")` from `DomainPackRegistry`, loads last 8 messages from `ConversationService.list_messages()` if `conversation_id` and `org_id` are set.
4. Calls `ComplianceOrchestrator.answer_and_record()` (if `record_interaction and org_id`) or `HybridRAGService.answer()`.
5. `HybridRAGService.search()` (`rag/retrieval/service.py:49`):
   - `EmbeddingService.embed_query()` validates vector dimension.
   - `SQLAlchemyVectorStore.hybrid_search()` executes:
     - `similarity_search()` -> **PG path BROKEN** (`cosine_distance` `AttributeError`); SQLite fallback uses exact Python cosine similarity.
     - `keyword_search()` -> PG uses `websearch_to_tsquery('simple', ...)` + `ts_rank_cd`; SQLite uses Unicode token overlap.
     - `reciprocal_rank_fusion()` (`rag/reranking/rrf.py:13`) merges lists preserving `vector_rank`, `keyword_rank`, `rrf_score`.
6. If no chunks: returns `insufficient_evidence=True`, `citations=[]`.
7. Otherwise:
   - `build_citations()` (`rag/citations/builder.py:16`) verifies `chunk_id in allowed_chunk_ids` and truncates excerpt to 320 chars.
   - `build_rag_messages()` (`ai/prompts/builder.py:18`) wraps each passage in `<untrusted_data>` tags with system prompt override protection.
   - `LLMService.generate()` invokes configured `LLMProvider` (mock returns `[MOCK RESPONSE ...]`).
8. If `record_interaction=True`: `ComplianceOrchestrator.answer_and_record()` inserts user & assistant `Message` rows and calls `persist_citations()`.

**Gaps**:
- PostgreSQL `similarity_search()` crashes at runtime before querying PG.
- `rrf_k` is dropped when `record_interaction=True` (`api/routes/rag.py:80-91`).
- `record_interaction=True` with `organization_id=None` silently skips recording.
- Citations attach all retrieved chunks unconditionally — does not verify which `[Sn]` citations the LLM actually referenced.
- `MockLLMProvider` echoes `"User Query:"` instead of the actual query line because `build_rag_messages()` puts `"User Query:"` on line 0.

---

## Flow 5: Conversation -> Fact Extraction -> Provenance Persistence

1. User turns stored via `POST /api/v1/conversations/{id}/messages` (`ConversationService.add_message`) or via `/rag/answer` with `record_interaction=True`.
2. **Disconnected gap**: Adding a message does **not** trigger fact extraction. Callers must separately copy text into `POST /api/v1/extraction/extract` (`api/routes/extraction.py:27`) or manually call `POST /api/v1/extraction/facts` (`api/routes/extraction.py:69`).
3. `extract_facts()` fetches `pack.get_fact_schema()` when `use_domain_schema=True` and passes it to `StructuredExtractionService.extract_candidates()` (`ai/extraction/service.py:67`):
   - `build_extraction_messages()` embeds the JSON schema as prompt text and wraps `source_text` in `<untrusted_data>`.
   - Calls `LLMService.generate(..., temperature=0.0, json_mode=True)`.
   - Validates JSON **only** against generic `ExtractionEnvelope` (`fact_key`, `raw_value`, `normalized_value`, `confidence`, `evidence_excerpt`), **not** against the domain `target_schema`.
4. `StructuredExtractionService.persist_fact()` (`ai/extraction/service.py:119`):
   - Derives initial `FactStatus` (`user_confirmed` > `document_supported` if `DOCUMENT` and `confidence >= 0.7` > `unverified_claim`).
   - Checks existing rows for `(case_id, org_id, fact_key)`; marks value disagreements `conflicting` with a shared `conflict_group` (preserving confirmed status).
   - Stores provenance FKs (`source_document_id`, `source_document_chunk_id`, `source_message_id`, `evidence_excerpt`).

**Gaps**:
- `extract_facts()` accepts `source_document_id` / `source_message_id` without verifying they exist or belong to the same org/case, and does not read text from them automatically.
- `source_document_chunk_id` is absent from `ExtractionRequest` and `FactCreateRequest`.
- No API endpoint exists to list, filter, resolve, or confirm existing conflicting facts.
- No `AuditService.record()` emitted on extraction or fact creation.

---

## Flow 6: Domain Registry -> Domain Pack Loading -> Workflow Execution

1. At app startup, `build_container()` (`main.py:46-47`) instantiates `DomainPackRegistry(settings.domain_packs_dir)` and calls `discover_and_load(settings.enabled_domain_packs)`.
2. Registry prepends `packs_dir.parent` to `sys.path`, imports `domain_packs.<name>`, calls `get_domain_pack()`, checks `isinstance(pack, DomainPack)`, and stores in `self._packs[domain_id]`.
3. `GET /api/v1/domains` and `GET /api/v1/domains/{domain_id}` expose manifest, workflow, fact schema JSON, and prompt keys.
4. `POST /api/v1/cases` calls `container.domains.get_workflow_or_default(payload.domain)` and passes the `WorkflowDefinition` into `CaseService.create_case()` -> `WorkflowEngine.initialize_for_case()`.
5. `POST /api/v1/workflows/{case_id}/transition` loads `case`, fetches workflow definition from registry, validates `(current_state, event)` and `required_facts` in `WorkflowEngine.transition()` (`workflows/engine.py:110`), updates `history_json` and `state_version`, and emits `AuditService.record("workflow.transitioned")`.

**Gaps**:
- `DomainPack.get_validators()` is **never called** by any workflow transition or extraction endpoint.
- `GSTDomainPack.manifest.required_documents`, `rules`, and `outputs` are metadata only — not enforced or executed anywhere.
- `domain_packs/gst/outputs/build_scaffold_summary` and `domain_packs/gst/knowledge/KNOWLEDGE_SOURCE_PLACEHOLDERS` are unreferenced.
- `WorkflowEngine.transition()` checks `required_facts` for confirmed/supported rows without checking whether conflicting rows exist for the same `fact_key`, and has no optimistic locking on `state_version`.

---

## Flow 7: Audio Input -> STT Interface -> Conversation Processing -> TTS Interface

**Current actual flow is fragmented (endpoints are standalone):**

1. `POST /api/v1/voice/stt/transcribe` (`api/routes/voice.py:15`) -> reads unbounded bytes -> `STTService.transcribe()` -> `MockSTTProvider.transcribe()` (or optional `FasterWhisperSTTProvider`). Returns JSON transcript. **Stops here.**
2. `POST /api/v1/voice/tts/synthesize` (`api/routes/voice.py:37`) -> `TTSService.synthesize()` -> `MockTTSProvider.synthesize()` (always default provider because `tts_language_providers` is unwired). Returns base64 silent WAV. **Standalone.**

**Missing link**:
- There is **no** end-to-end voice turn orchestration connecting Audio -> STT -> `ConversationService.add_message` -> `HybridRAGService` / `ComplianceOrchestrator` -> `TTSService` -> Audio response, and no org/case scoping or audit trail on voice routes.
- `detect_script_language()` (`voice/language/detector.py`) is only called in `STTService.transcribe()` when `result.language is None and not is_mock`; it is never called for user text messages or TTS language routing.
