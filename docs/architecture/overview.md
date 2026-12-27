# Architecture Overview

The platform is split into two strictly separated layers so future Indian MSME compliance domains (tax, licensing, labor, registrations) reuse the same AI and persistence foundation.

```mermaid
flowchart TB
    Client["Client / Voice UI / API Consumer"] --> API["FastAPI Layer (api/routes + middleware)"]

    subgraph LayerA["Layer A: Common AI Infrastructure (backend/app/)"]
        API --> Cases["Cases, Conversations, Workflows, Audit"]
        API --> Docs["Document Pipeline (PyMuPDF, python-docx, OCR, Classifier)"]
        API --> RAG["RAG Pipeline (Chunker, Ingestion, Hybrid RRF Retrieval, Citations)"]
        API --> AI["AI Services (LLM, Embeddings, Extraction, Prompt Safety)"]
        API --> Voice["Voice Services (STT, TTS, Language Detection)"]

        Cases --> DB["PostgreSQL + pgvector + FTS (SQLAlchemy 2 + Alembic)"]
        Docs --> Storage["FileStorageProvider (uploads/ processed/ generated/)"]
        Docs --> DB
        RAG --> DB
        AI --> Providers["Provider Registry (LLM, Embedding, STT, TTS, OCR)"]
        Voice --> Providers
    end

    subgraph LayerB["Layer B: Domain Packs (domain_packs/)"]
        Registry["DomainPackRegistry"] --> GST["gst/ (minimal scaffold)"]
        Registry -.-> Future["future_domain/ (e.g. shop_act, udyam)"]
    end

    API --> Registry
    Cases --> Registry
    AI --> Registry
```

## Key Architectural Invariants

1. **Dependency inversion**: Application services depend exclusively on `Protocol` interfaces in `app/core/interfaces/`, never vendor SDKs.
2. **Organization & domain isolation**: Every case, conversation, document, fact, and citation query enforces `organization_id`. RAG retrieval enforces `domain` and optional `jurisdiction`, `source_authority`, `document_type`, `version`, and `effective_on` filters.
3. **Immutable originals**: Raw uploads reside in `storage/uploads/` and are never overwritten. Extracted text is written separately to `storage/processed/`.
4. **Embedding integrity**: `embedding_metadata` records the active model name, version, and dimension. Incompatible embeddings are rejected with `EmbeddingDimensionMismatchError`.
5. **Untrusted data boundary**: Retrieved passages and uploaded text are wrapped in `<untrusted_data>` tags with explicit system instructions preventing prompt overrides.
6. **Epistemic honesty**:
   - Mock providers always set `is_mock=True` and clearly label mock output.
   - Extracted facts retain provenance and distinguish `user_confirmed`, `document_supported`, `unverified_claim`, and `conflicting`.
   - Citations are constructed strictly from retrieved `chunk_id`s.
   - Workflow transitions are validated deterministically by `WorkflowEngine`; the LLM is never the sole authority.
