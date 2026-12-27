# MSME Compliance AI Platform — Foundational Infrastructure

Reusable, domain-independent AI infrastructure for a voice-first Government Interface Navigator for Indian MSMEs.

This repository deliberately separates:

- **Layer A ( `backend/app/`)**: Common AI infrastructure (providers, PostgreSQL + pgvector persistence, document processing, OCR, chunking, hybrid RAG with RRF, citations, structured extraction with provenance, decoupled STT/TTS interfaces, case/conversation persistence, validated workflow engine, audit trail, FastAPI API).
- **Layer B (`domain_packs/`)**: Pluggable compliance domain packs (`domain_packs/gst/` is a minimal **scaffold** demonstrating the contract — production GST rules and workflows are intentionally not yet implemented).

## Architectural Status (Honest Snapshot)

| Capability | Status | Notes |
| --- | --- | --- |
| FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic | Implemented & Tested | OpenAPI at `/docs`; migrations verified on SQLite |
| PostgreSQL + pgvector + native FTS | Implemented (Docker-ready) | Live PG execution could not run in this build host (Docker not installed); SQLite fallback verified in tests |
| Provider abstractions (8 protocols) | Implemented & Tested | Mock providers work offline with no paid API keys |
| Ollama local LLM adapter | Implemented (`httpx`) | Optional Docker Compose profile `ollama` |
| OpenAI-compatible LLM & Embedding adapters | Implemented (`httpx`) | Missing API key safely reports `unavailable` without crashing |
| Sentence-Transformers multilingual embeddings | Implemented (lazy-load) | Default `intfloat/multilingual-e5-small` (dim 384) |
| PDF (`PyMuPDF`), DOCX (`python-docx`), TXT/MD parsing | Implemented & Tested | Scanned PDF pages and images route to `OCRProvider` |
| Tesseract OCR adapter | Implemented (optional) | Reports `unavailable` if `pytesseract`/binary missing |
| Hybrid RAG (vector + FTS via RRF) & citations | Implemented & Tested | Refuses unretrieved citations and unrelated domains |
| Structured extraction & fact provenance | Implemented & Tested | Tracks `user_confirmed`, `document_supported`, `unverified_claim`, `conflicting` |
| Voice STT/TTS & script language detection | Interfaces & Mock Tested | Optional `faster-whisper` adapter; Marathi voice quality **not yet verified** |
| Domain pack registry & GST scaffold | Implemented & Tested | Minimal scaffold only; no hardcoded GST rules in Layer A |

## Quick Start (Windows PowerShell)

### Option 1: Docker Compose (PostgreSQL + pgvector + FastAPI)

```powershell
Copy-Item .env.example .env
# Edit .env if desired (mock providers work with zero API keys)
docker compose up --build -d

# Verify health & pgvector
Invoke-RestMethod http://localhost:8000/api/v1/health

# Optional: start local Ollama LLM profile
docker compose --profile ollama up -d
```

Open Swagger UI at http://localhost:8000/docs.

### Option 2: Local Python Development (no Docker needed for offline tests)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# Run unit, integration, and end-to-end smoke tests (uses isolated temp SQLite + mock providers)
python -m pytest -v

# Run standalone 12-step smoke test
python scripts/smoke_test.py

# Lint & type check
python -m ruff check backend domain_packs scripts
python -m mypy backend/app domain_packs/gst
```

To initialize a fresh PostgreSQL database configured in `.env`:

```powershell
python scripts/init_db.py
# Or explicitly via Alembic:
Push-Location backend
python -m alembic upgrade head
Pop-Location
```

## Documentation

- [Architecture Overview & Diagram](docs/architecture/overview.md)
- [Local Development & PowerShell Setup](docs/setup/local-development.md)
- [Extending: Adding Providers & Domain Packs](docs/setup/extending-system.md)
- Architecture Decision Records (ADRs):
  - [ADR-001: Single PostgreSQL + pgvector Database](docs/decisions/ADR-001-single-postgres-pgvector.md)
  - [ADR-002: Protocol-Based Provider Abstractions](docs/decisions/ADR-002-provider-abstractions.md)
  - [ADR-003: Domain Pack Architecture](docs/decisions/ADR-003-domain-pack-architecture.md)
  - [ADR-004: Hybrid Retrieval with Reciprocal Rank Fusion](docs/decisions/ADR-004-hybrid-rrf-retrieval.md)
  - [ADR-005: Fact Provenance & Explicit Workflow Authority](docs/decisions/ADR-005-fact-provenance-and-workflow-authority.md)

## Known Limitations

- Authentication/authorization currently exposes a clean `AuthContext` extension point (`X-Organization-Id` / `X-User-Id` headers for local dev) rather than full JWT/OIDC verification.
- Multilingual voice accuracy (Marathi / English / code-switched) has **not** been benchmarked with real audio weights.
- Real-time audio streaming and WebSocket voice sessions are deferred to a later phase.
- PostgreSQL + pgvector live tests require Docker or a local PostgreSQL 16+ instance with the `pgvector` extension; offline tests transparently fall back to SQLite.
- Changing embedding **dimension** on PostgreSQL requires an explicit Alembic migration updating `vector(N)` and rebuilding the HNSW index, followed by `scripts/reindex_embeddings.py`.
