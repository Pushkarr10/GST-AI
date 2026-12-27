# `readme mahi` — Master Bootstrap, Deployment, Audit & Continuation Guide for Antigravity

> **PROJECT**: Voice-First AI GST Compliance Navigator for Indian MSMEs (`msme-compliance-ai-foundation`)  
> **INITIAL DOMAIN**: Maharashtra GST Registration Compliance — Adding One Warehouse as an Additional Place of Business (APoB)  
> **PACKAGE VERSION**: `0.2.0` (`DELIVERY_FOR_VALIDATION.zip`)  
> **LAST UPDATED**: `2026-12-27`  
> **OUTPUT SAFETY NOTICE**: **MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION**  
> **LEGAL APPROVAL STATUS**: **0 items are `expert_approved`.** All post-2025/2026 legal interpretations remain **`pending_expert_review`**.

---

## 0. HOW TO USE THIS README (PROMPT FOR THE FRIEND'S ANTIGRAVITY)

You are a second **Antigravity** instance receiving:
1. This file: **`readme mahi.md`**
2. The archive: **`DELIVERY_FOR_VALIDATION.zip`**

Your job is to:
1. **Unpack and audit** the archive safely.
2. **Initialize and deploy the clean Git repository** using **`DELIVERY_FOR_VALIDATION/15_COMPLETE_REPO_SOURCE/`** (which holds the complete runnable repository snapshot — code, migrations, tests, Docker Compose, scripts, data, manifests, docs, `.gitignore`, `.env.example`, zero secrets, zero `.venv`, zero `.db`).
3. **Verify everything honestly** (offline SQLite tests + static checks + independent GST evaluation + SHA-256 hashes + Git hygiene).
4. **Bring up live PostgreSQL 16 + pgvector** via Docker Compose (if Docker is installed on the target machine) and close the pending live-PG verification gate (`pytest -v -m postgres`).
5. **Continue into the prioritized next phases** ("AND MORE" roadmap in **Section 12**) — without violating any architectural, security, legal-integrity, or honesty invariant in **Section 2**.

> [!IMPORTANT]
> **Copy-paste starter instruction the friend can give their Antigravity:**
> *"Read `readme mahi.md` end-to-end and inspect `DELIVERY_FOR_VALIDATION.zip`. First unpack and verify the archive checksums and structure, initialize the clean Git repository from `15_COMPLETE_REPO_SOURCE/` with strict `.gitignore` safety (do NOT commit secrets, `.venv`, `.env`, caches, or the zip), install dependencies, run all offline tests (`pytest`, `mypy`, `ruff` if installed, `scripts/evaluate_gst_foundation.py`, `scripts/smoke_test.py`), check if Docker is available to run live PostgreSQL + pgvector verification (`alembic upgrade head` + `pytest -v -m postgres`), report exact real vs mock vs skipped results, and STOP before pushing to a remote Git host or making Phase 1+ changes until I approve."*

---

## 1. PROJECT OVERVIEW & FROZEN INITIAL SCOPE

### 1.1 Vision
We are building a **modular, local-first, voice-first AI compliance navigator** for Indian Micro, Small and Medium Enterprises (MSMEs). Future compliance domains (FSSAI, Shops & Establishments, Udyam, Factory Act, etc.) must plug in as independent **Domain Packs** (`domain_packs/<name>/`) sharing one reusable **Platform Foundation** (`backend/app/`).

### 1.2 Frozen Initial Use Case (Do Not Silently Expand)
A fictional Indian manufacturing MSME already holds **one active, regular GST registration in Maharashtra** (`IN-MH`, GSTIN state prefix `27`) and wants to add **one new warehouse in Maharashtra** as an **Additional Place of Business (APoB)**.

- **Languages supported**: English (`en`), Marathi (`mr`), Marathi–English code-switched (`mr-en`).
- **Inputs**: Typed conversation (first priority), voice transcripts (critical-ID read-back confirmation), uploaded documents (GST registration certificate `REG-06`, registered/unregistered lease or rent agreement, electricity bill, ownership evidence, consent letter/NOC, lessor ID proof where applicable).
- **Outputs**:
  - **A. GST Review Pack** (`json` + `md`) — registration facts, warehouse facts, premises details, confirmed vs unconfirmed facts, address comparisons, rule-by-rule evaluation, provisional document checklist, missing info, citations, mock `FORM GST REG-14` draft, human review warning.
  - **B. Human Handoff Pack** (`json` + `md`) — summary, confirmed facts, unresolved facts, every conflict with both values and sources (page/turn), triggering rule IDs, missing evidence, unresolved legal questions, open questions, recommended practitioner action.
- **Every generated form/pack MUST prominently display**:
  > **`MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`**

### 1.3 Excluded Scenarios (MUST Trigger `handoff`, Never Auto-Approve)
- Inactive, suspended, cancelled, or provisional GST registrations
- Non-regular taxpayers (Composition, CTP, NRTP, ISD, TDS, TCS, OIDAR, UIN holders)
- **SEZ Units / SEZ Developers** (separate registration mandatory u/s 25(1) second proviso)
- **Rule 14A** optional simplified registrations (`Notification No. 18/2025–CT`, B2B monthly output tax ≤ ₹2.5 lakh)
- **Rule 14B** simplified e-commerce warehouse registrations (reported `Notification No. 05/2026–CT`, interstate ECO warehouse as PPoB, ≤ ₹2.5 lakh B2B output tax)
- **Interstate warehouse additions** (e.g., Goa with PIN `403001` starting with `4` — **never** infer State from PIN alone!)
- **Principal Place of Business (PPoB)** replacement/relocation (different approval pathway under Rule 19)
- Duplicate of existing PPoB or existing APoB
- Multiple warehouses requested in a single workflow run, or a pending amendment ARN
- Unresolved conflicts across spoken input and uploaded documents, expired leases, mismatched owner/lessor identity, coworking/sub-lease warehouses (`LQ-10`), late-reported changes beyond 15 days (handoff for review — **never** auto-declare legally invalid)
- Real GST Portal submission, OTP execution, payment processing, return filing, or autonomous legal certification

---

## 2. NON-NEGOTIABLE ENGINEERING, LEGAL & SAFETY INVARIANTS

Violating any of these breaks the project's core integrity. Enforce them in every commit:

1. **Zero Legal Fabrication**: Never invent PDFs, excerpts, URLs, publication dates, effective dates, or SHA-256 hashes. If a source cannot be downloaded, record the exact blocker and keep dependent logic explicitly `pending_expert_review`.
2. **Never Auto-Promote `expert_approved`**: AI agents and scripts may **only** assign `machine_researched`, `pending_expert_review`, `disputed`, or `superseded`. Only a qualified human GST practitioner (CA / Advocate / GST Practitioner) may mark anything `expert_approved`.
3. **Never Treat Secondary Blogs as Legal Authority**: Supplied secondary blogs (`finaccle.in`, `growthoraadvisory.com`, `razorpay.com`) are registered strictly as `secondary_non_authoritative` to surface questions/conflicts and must **never** be ingested into the official legal RAG corpus.
4. **Strict Separation of Corpus vs Cases**: `data/gst/synthetic_cases/` must **never** be embedded or ingested into `knowledge_sources` / `knowledge_chunks`.
5. **Preserve Layer A / Layer B Separation**:
   - Common domain-agnostic infrastructure → **`backend/app/`**
   - GST domain implementation → **`domain_packs/gst/`** *(do NOT create `backend/app/domains/gst/`)*
   - GST datasets, source registry, legal corpus, synthetic cases, eval sets → **`data/gst/`**
   - GST documentation → **`docs/gst_data/`**
   - Legacy empty folder **`gst-data/`** → leave untouched unless the project lead explicitly deletes it.
6. **Raw Values Are Sacred**: Always keep `raw_value` verbatim alongside `normalized_value`. Never silently overwrite a document value with a spoken value or vice versa.
7. **Protected Identifiers Never Auto-Correct**: Never alias-map, fuzzy-match, or silently repair **GSTIN**, **PIN code**, **plot/building number**, **survey/Gat number**, or **dates**. Substantive mismatch = `conflict` → `handoff`.
8. **Never Infer State from PIN Code Alone**: PIN codes beginning with `4` span Maharashtra, Goa, and Madhya Pradesh. Always require explicit State/District verification.
9. **Protect Historical Citations (Milestone 1A / ADR-006)**: Never `DELETE` superseded `knowledge_chunks` on reindex or re-upsert. Use append-only `chunk_version` + `is_active` + `superseded_at` inside savepoints, and keep `ON DELETE RESTRICT` on `citations.source_id`, `citations.chunk_id`, and `knowledge_chunks.source_id`.
10. **Strict Citation Traceability**: Refuse to cite unretrieved `chunk_id`s. Use `filter_cited_chunks()` so uncited retrieved chunks are not falsely presented as supporting citations.
11. **Zero LLM Authority Over Legal Decisions**: The deterministic rule engine (`domain_packs/gst/rules/engine.py`) decides `pass` / `ask` / `handoff`. LLMs may assist extraction/phrasing, never replace deterministic rules or workflow guards.
12. **Honest Test Reporting**: Always distinguish **SQLite fallback** vs **live PostgreSQL + pgvector**, **mock providers** vs **real providers**, and **passed** vs **skipped**. Never hide skipped tests.
13. **No TLS/CAPTCHA Bypass & No Unnecessary Infra**: Never disable TLS certificate verification to download government PDFs. Never introduce AWS, Redis, Kafka, Kubernetes, LangChain, LangGraph, or Supabase migration unless explicitly approved.
14. **Git Hygiene**: Never commit `.env`, API keys, `.venv/`, `*.db`, `*.sqlite*`, `postgres_data/`, `ollama_data/`, uploaded user files, or `DELIVERY_FOR_VALIDATION.zip` (keep the repo clean).

---

## 3. WHAT IS INSIDE `DELIVERY_FOR_VALIDATION.zip`

```text
DELIVERY_FOR_VALIDATION/
├── README_FIRST.md                         # Quick reviewer entry point
├── readme mahi.md                          # THIS master bootstrap & continuation guide
├── PACKAGE_MANIFEST.json                   # SHA-256 + origin path for every packaged file
├── 01_PROJECT_OVERVIEW/                    # Repo README, frozen scope, Milestone 1A report, pyproject.toml
├── 02_SOURCE_REGISTRY/                     # sources.csv, source_versions.csv, source-review-report.md, manifests
├── 03_OFFICIAL_SOURCE_DOCUMENTS/           # raw/ (4 fetched HTMLs w/ honest labels), reviewed/ (empty), superseded/
├── 04_EXTRACTED_KNOWLEDGE/                 # Truthful extraction JSONs noting JS shells / landing page
├── 05_STRUCTURED_SCHEMAS_AND_RULES/        # Schemas, 15-rule engine, rules catalog, workflows, prompts, manifest.yaml
├── 06_DOCUMENT_REQUIREMENTS/               # Provisional versioned document matrix JSON + evaluator
├── 07_SYNTHETIC_DATASET/                   # 30 fictional cases (profiles, defs, docs, convos, expected) + generator
├── 08_ADDRESS_INTELLIGENCE/                # Configurable Marathi-English aliases JSON + deterministic comparator
├── 09_RAG_AND_CITATIONS/                   # Layer A RAG modules, vector_store.py, providers.py, voice confirmation
├── 10_OUTPUT_TEMPLATES_AND_SAMPLES/        # Review/Handoff templates + samples + end-to-end CASE-01 trace
├── 11_EVALUATION_AND_TEST_RESULTS/         # Eval data, evaluation_results_v1.json, report, script, test_gst_domain.py
├── 12_ARCHITECTURE_AND_DATA_DICTIONARY/    # data-blueprint.md, generation-guide.md, overview.md, ADR-001..ADR-006
├── 13_FRIEND_VALIDATION/                   # 6 friend-validation docs (START_HERE, checklists, templates)
├── 14_KNOWN_LIMITATIONS/                   # Honest list of source, infra, AI provider & pre-existing audit gaps
└── 15_COMPLETE_REPO_SOURCE/                # ★ COMPLETE DEPLOYABLE GIT REPO SNAPSHOT ★
    ├── .dockerignore
    ├── .env.example
    ├── .gitignore
    ├── CHANGELOG.md
    ├── Dockerfile
    ├── README.md
    ├── readme mahi.md
    ├── docker-compose.yml
    ├── pyproject.toml
    ├── backend/
    │   ├── alembic.ini
    │   ├── app/                            # Complete Layer A FastAPI + SQLAlchemy + RAG + AI + Voice + Docs
    │   ├── migrations/                     # Alembic env.py + 0001_initial_schema.py + 0002_versioned_chunks...
    │   └── tests/                          # unit/, integration/, e2e/, conftest.py
    ├── data/gst/                           # source_registry/, legal_knowledge/, structured_rules/, synthetic_cases/, evaluation/, manifests/
    ├── docker/init-db.sql                  # CREATE EXTENSION IF NOT EXISTS vector;
    ├── docs/                               # architecture/, audit/, decisions/, gst_data/, milestones/, setup/
    ├── domain_packs/gst/                   # Complete Layer B GST Maharashtra APoB domain pack
    ├── scripts/                            # init_db.py, reindex_embeddings.py, smoke_test.py, fetch/generate/evaluate/package
    └── storage/{uploads,processed,generated}/.gitkeep
```

---

## 4. HONEST STATUS SNAPSHOT (AS OF `2026-12-27`)

| Component | Status | Honest Evidence & Caveat |
| --- | --- | --- |
| **Layer A FastAPI Platform** (`backend/app/`) | **Implemented & Tested (SQLite/Mock)** | 11 API routers, SQLAlchemy 2 ORM (15 tables), Alembic `0001` → `0002`, org isolation, audit log, prompt-safety wrappers, provider protocols |
| **Milestone 1A P0 Fixes** (`EmbeddingVector` + Citation Integrity) | **Code Complete; Live PG Pending** | Offline PG dialect compilation (`<=>`, `VECTOR(384)`, `"[0.25,-0.5,0.75]"`) verified; versioned chunks + `ON DELETE RESTRICT` verified on SQLite; **live PostgreSQL test skipped** (Docker absent on origin host) |
| **Layer B GST Domain Pack** (`domain_packs/gst/`) | **Active (Mock Outputs Only)** | Schemas, 15 ordered deterministic rules, Marathi-English address comparator, provisional document matrix, Review/Handoff Pack templates, critical-ID voice confirmation, wired into `DomainPackRegistry` |
| **Synthetic Dataset** (`data/gst/synthetic_cases/`) | **30 Fictional Cases Ready** | `4 pass`, `8 ask`, `18 handoff`; all GSTINs `NNTEST...`; all `pending_expert_review`; isolated from RAG |
| **GST Evaluation Suite** (`evaluate_gst_foundation.py`) | **Passing (Offline/SQLite/Mock)** | **30/30** decisions, **0** missed handoffs, **0** false positives *(after fixing `GST-PRM-003` bug — initial run was 23/30 with 7 FPs)*, **8/8** address, **6/6** checklist, **100%** text-only voice IDs |
| **Full Pytest Suite** (`pytest -v`) | **31 passed, 0 failed, 1 skipped** | Skipped test is `@pytest.mark.postgres` (no `TEST_POSTGRES_URL`) |
| **Mypy Type Check** (`mypy backend/app domain_packs/gst`) | **PASS (0 issues / 120 files)** | Verified in origin `.venv` |
| **Ruff Lint** (`ruff check`) | **Not run in origin `.venv`** | Origin `.venv\Scripts\ruff.exe` missing (conda wrapper issue); **run `ruff` on the new clean venv!** |
| **Official Primary Legal PDFs** (`data/gst/legal_knowledge/raw/`) | **BLOCKED — 0 full Gazette PDFs** | 4 HTMLs fetched & SHA-256 hashed (`3` JS SPA shells + `1` MAHAGST homepage); CBIC/eGazette hit `CERTIFICATE_VERIFY_FAILED`; GST FAQ hit `404` |
| **Real AI Providers** (Ollama, Sentence-Transformers, Tesseract, Faster-Whisper, TTS) | **Not Yet Verified** | All automated runs used `mock` providers |
| **Git Repository** | **Origin had NO commits yet** | Your friend's repo should be created cleanly from `15_COMPLETE_REPO_SOURCE/` |

---

## 5. STEP-BY-STEP: UNPACK, CREATE & DEPLOY THE CLEAN GIT REPOSITORY

### 5.1 Unpack & Inspect the Archive (Windows PowerShell)
```powershell
# Choose your target repo folder (example):
$TargetRepo = "C:\Projects\msme-gst-navigator"
$TempExtract = "C:\Temp\gst_val_unpack"

if (Test-Path $TempExtract) { Remove-Item -Recurse -Force $TempExtract }
Expand-Archive -Path ".\DELIVERY_FOR_VALIDATION.zip" -DestinationPath $TempExtract -Force

# Optional: confirm ZIP integrity and review manifest
Get-Content "$TempExtract\DELIVERY_FOR_VALIDATION\PACKAGE_MANIFEST.json" | ConvertFrom-Json | Select-Object package_name, dataset_version, total_files

# Copy ONLY the clean deployable repo source into your new Git repo folder
New-Item -ItemType Directory -Path $TargetRepo -Force | Out-Null
Copy-Item -Path "$TempExtract\DELIVERY_FOR_VALIDATION\15_COMPLETE_REPO_SOURCE\*" -Destination $TargetRepo -Recurse -Force
Copy-Item -Path "$TempExtract\DELIVERY_FOR_VALIDATION\15_COMPLETE_REPO_SOURCE\.*" -Destination $TargetRepo -Force -ErrorAction SilentlyContinue
```

> **macOS / Linux equivalent:**
> ```bash
> unzip -q DELIVERY_FOR_VALIDATION.zip -d /tmp/gst_val_unpack
> mkdir -p ~/projects/msme-gst-navigator
> cp -a /tmp/gst_val_unpack/DELIVERY_FOR_VALIDATION/15_COMPLETE_REPO_SOURCE/. ~/projects/msme-gst-navigator/
> ```

### 5.2 Double-Check Repo Contents & Recreate Empty Legacy Folder (Optional)
Inside `$TargetRepo`, confirm these essential root files exist:
- `.gitignore`, `.env.example`, `.dockerignore`
- `Dockerfile`, `docker-compose.yml`, `docker/init-db.sql`
- `pyproject.toml`, `README.md`, `readme mahi.md`, `CHANGELOG.md`
- `backend/` (`alembic.ini`, `app/`, `migrations/`, `tests/`)
- `domain_packs/gst/`
- `data/gst/`
- `docs/`
- `scripts/`
- `storage/{uploads,processed,generated}/.gitkeep`

Ensure no `.venv/`, `.env`, `*.db`, `__pycache__/`, or secrets exist before initializing Git.

### 5.3 Verify / Harden `.gitignore` Before First Commit
The included `.gitignore` already excludes `.venv/`, `.env`, `*.pem`, `*.key`, `*.db`, `*.sqlite*`, `postgres_data/`, `ollama_data/`, `storage/*/*` (keeping `.gitkeep`), caches, and model weights.  
**Recommended addition** if you plan to generate validation ZIPs inside the repo later:
```gitignore
# Validation delivery bundles (keep outside Git history)
DELIVERY_FOR_VALIDATION/
DELIVERY_FOR_VALIDATION.zip
*.zip
```

### 5.4 Initialize Git & Make the Clean Initial Commit
> **Note for Antigravity**: Only push to GitHub/GitLab **after** the user supplies the remote URL and approves pushing!

```powershell
Set-Location $TargetRepo
git init -b main

# Stage everything (safe because .gitignore blocks secrets/venv/dbs)
git add .

# Mandatory pre-commit safety audit — ensure NO .env, .venv, *.db, *.key, *.zip appear!
git status
git diff --cached --stat

# First clean commit (adjust message as preferred)
git commit -m "chore: initial commit — MSME compliance platform + GST Maharashtra APoB data foundation (v0.2.0)"

# Once your friend creates an empty repo on GitHub/GitLab:
# git remote add origin https://github.com/<ORG_OR_USER>/<REPO_NAME>.git
# git push -u origin main
```

---

## 6. LOCAL ENVIRONMENT SETUP & FULL VERIFICATION GATE

### 6.1 Create Clean Python 3.12 Virtual Environment
> **Python version note**: `pyproject.toml` requires `>=3.12`; `Dockerfile` uses `python:3.12-slim`. Origin host ran Python 3.14.6. Prefer **Python 3.12** for parity with Docker!

```powershell
Set-Location $TargetRepo
py -3.12 -m venv .venv   # or: python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

# Create local .env from template (mock providers work with zero API keys)
Copy-Item .env.example .env
```

### 6.2 Run Mandatory Verification Checks
```powershell
# 1. Full pytest suite (offline SQLite fallback + mock providers)
python -m pytest -v

# 2. Standalone 12-step platform smoke test
python scripts/smoke_test.py

# 3. Regenerate / confirm 30 synthetic cases + eval fixtures (should be deterministic & idempotent)
python scripts/generate_synthetic_cases.py

# 4. Run independent GST foundation evaluation suite
python scripts/evaluate_gst_foundation.py

# 5. Static type checking & linting
python -m mypy backend/app domain_packs/gst
python -m ruff check backend domain_packs scripts
```

**Expected baseline results (offline / mock):**
- `pytest -v`: **31 passed, 0 failed, 1 skipped** (`@pytest.mark.postgres`).
- `mypy`: **Success: no issues found in 120 source files**.
- `ruff check`: *First time running cleanly on your fresh venv — fix any real lint findings in a separate follow-up commit and report truthfully.*
- `evaluate_gst_foundation.py`:
  - `Cases valid: 30/30`
  - `Decision accuracy: 1.0 (30/30)`
  - `Missed handoffs: 0` | `FP handoffs: 0`
  - `Address accuracy: 1.0 (8/8)` | `Checklist acc: 1.0 (6/6)`
  - `Voice id acc: 1.0` per field (text transcripts only)
  - All RAG/citation contract booleans `True` (SQLite fallback + mock embeddings)
  - Review Pack & Handoff Pack banners verified

### 6.3 Optional: Verify Source File SHA-256 Hashes
```powershell
Get-FileHash -Algorithm SHA256 data\gst\legal_knowledge\raw\SRC-GSTN-ADV-686-2026.html
Get-FileHash -Algorithm SHA256 data\gst\legal_knowledge\raw\SRC-GST-PORTAL-MAN-AMEND-CORE.html
Get-FileHash -Algorithm SHA256 data\gst\legal_knowledge\raw\SRC-CGST-ACT-2017-indiacode.html
Get-FileHash -Algorithm SHA256 data\gst\legal_knowledge\raw\SRC-MH-SGST-mahagst.html
```
Compare against `hash` column in `data/gst/source_registry/sources.csv`.

---

## 7. DOCKER COMPOSE + LIVE POSTGRESQL 16 & PGVECTOR VERIFICATION (CRITICAL GATE)

The **#1 pending infrastructure verification** from Milestone 1A is running the live PostgreSQL 16 + `pgvector` test suite.

### 7.1 Fix `Dockerfile` Packaging Bug FIRST (Recommended Before Building Prod Images)
In the snapshot's `Dockerfile` (lines 18–25), `pip install .` runs **before** `COPY backend/ domain_packs/ scripts/`, which installs dependencies only and an empty project wheel (runtime currently works only via `ENV PYTHONPATH=/app/backend:/app`). Fix it cleanly when hardening Docker:
1. Copy `pyproject.toml`, `backend/`, `domain_packs/`, `scripts/` before `pip install --no-build-isolation .` (or install dependencies via `requirements`/two-stage wheel and `--no-deps` for the app).
2. Add a lockfile (`pip-compile` or `uv.lock`) for reproducible builds.

### 7.2 Run Isolated Disposable PostgreSQL + pgvector Test
```powershell
docker run -d --name pg_verify_1a `
  -e POSTGRES_USER=test_user `
  -e POSTGRES_PASSWORD=test_pass `
  -e POSTGRES_DB=compliance_verify_1a `
  -p 55432:5432 `
  pgvector/pgvector:pg16

# Wait until healthy (~5-10s), then run migrations 0001 -> 0002
$env:DATABASE_URL="postgresql+psycopg://test_user:test_pass@localhost:55432/compliance_verify_1a"
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location

# Run the live PostgreSQL + pgvector integration test
$env:TEST_POSTGRES_URL=$env:DATABASE_URL
.\.venv\Scripts\python.exe -m pytest -v -m postgres

# Verify pgvector extension & schema tables directly (optional)
docker exec pg_verify_1a psql -U test_user -d compliance_verify_1a -c "SELECT extname, extversion FROM pg_extension WHERE extname='vector';"
docker exec pg_verify_1a psql -U test_user -d compliance_verify_1a -c "\dt"

# Tear down disposable container
docker rm -f pg_verify_1a
```

> **Also expand `test_live_postgres_pgvector_cosine_and_citation_preservation`** (per `docs/milestones/milestone-1a.md` §5) to explicitly:
> 1. Check `pg_extension` has `vector`.
> 2. Insert a real `Citation` row referencing chunk v1.
> 3. Update chunk content (not only reindex unchanged content) to create chunk v2/v3.
> 4. Assert normal `similarity_search`, `keyword_search` (FTS `websearch_to_tsquery`), and `hybrid_search` (RRF) return only active chunks.
> 5. Assert `get_chunk_by_id(old_chunk_id, include_inactive=True)` still returns the intact v1 chunk and the `Citation` row is untouched.
> 6. Assert dimension mismatch raises `EmbeddingDimensionMismatchError`.

### 7.3 Full Stack via Docker Compose
```powershell
Copy-Item .env.example .env
# Change POSTGRES_PASSWORD in .env before non-local use!
docker compose up --build -d

# Check API health & Swagger UI
Invoke-RestMethod http://localhost:8000/api/v1/health
# Open http://localhost:8000/docs

# Optional: start local Ollama LLM container
docker compose --profile ollama up -d
docker exec compliance_ollama ollama pull llama3.1:8b
```

---

## 8. ARCHITECTURE REFERENCE (EXACT REPO MAP)

### 8.1 Platform Layer A (`backend/app/`)
- **Entrypoint & DI**: `main.py`, `config.py` (`Settings`), `dependencies.py` (`AppContainer`), `domain_registry.py` (`DomainPackRegistry`)
- **API Routers** (`/api/v1`, registered in `backend/app/api/routes/__init__.py`):
  `health`, `organizations`, `cases`, `conversations`, `documents`, `knowledge`, `rag`, `extraction`, `workflows`, `voice`, `domains`
- **Core Contracts**: `core/interfaces/{domain_pack.py,providers.py}`, `core/schemas/common.py`, `core/exceptions/errors.py`, `core/security/{auth.py,files.py,prompt_safety.py}`, `core/events/bus.py`
- **Database** (`infrastructure/database/`): `base.py` (`GUID`, `JSONDict`, `EmbeddingVector` with `Comparator` → `<=>`, `SearchVector`), `models.py` (**15 tables**), `session.py`, `vector_store.py` (`SQLAlchemyVectorStore` — PG pgvector/FTS + SQLite fallback + RRF + legal supersession/review filters)
- **Migrations**: `backend/migrations/versions/0001_initial_schema.py`, `0002_versioned_chunks_and_citation_integrity.py`
- **Providers** (`infrastructure/providers/`): `llm.py` (Mock, Ollama, OpenAI-compat), `embeddings.py` (Mock, Sentence-Transformers `intfloat/multilingual-e5-small` dim 384, OpenAI-compat), `ocr.py` (Mock, Tesseract `eng+mar`), `voice.py` (Mock STT/TTS, Faster-Whisper STT), `factory.py`, `retry.py`
- **Documents**: `documents/parsers/{pdf_parser.py,docx_parser.py,text_parser.py}`, `documents/ocr/service.py`, `documents/classification/classifier.py`, `documents/processing/{cleaner.py,pipeline.py}`
- **RAG**: `rag/chunking/chunker.py` (`TextChunker` + **`LegalUnitChunker`**), `rag/ingestion/pipeline.py`, `rag/indexing/indexer.py`, `rag/reranking/rrf.py`, `rag/retrieval/service.py`, `rag/citations/builder.py` (`build_citations`, **`filter_cited_chunks`**, `persist_citations`)
- **AI / Voice / Workflows / Audit**: `ai/{embeddings,llm,extraction,orchestration,prompts}/`, `voice/{language/detector.py,stt/,tts/}`, `workflows/engine.py`, `cases/service.py`, `conversations/service.py`, `audit/service.py`

### 8.2 GST Domain Pack Layer B (`domain_packs/gst/`)
- `manifest.yaml` (`status: active`, `version: 0.2.0`, `jurisdiction: IN-MH`)
- `__init__.py` (`GSTDomainPack` implementing `DomainPack`, plus `evaluate_case`, `generate_review_pack`, `generate_handoff_pack`)
- `schemas/facts.py` (`GSTAddress`, `RegistrationFacts`, `WarehouseFacts`, `PremisesFacts`, `SupportingDocumentEvidence`, `FactProvenance`, `EvidenceReference`, `FactConflict`, `GSTAPoBCase`, `GSTFactSchema`)
- `address/{aliases.py,comparator.py}` (Marathi-English alias normalization + protected-identifier enforcement)
- `document_requirements/matrix.py` (versioned matrix loader & checklist evaluator)
- `rules/engine.py` (**15 ordered deterministic rules**: `GST-REG-001..003`, `GST-STA-001..002`, `GST-LOC-001..002`, `GST-CON-001`, `GST-ADD-001..002`, `GST-PRM-001..004`, `GST-TIM-001`)
- `outputs/templates.py` (JSON + Markdown Review Pack & Human Handoff Pack + `persist_output_artifact()` + mandatory `MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`)
- `voice/confirmation.py` (critical-ID extraction + self-correction detection + bilingual `en`/`mr` read-back prompts)
- `workflows/__init__.py` (`GST_APOB_WORKFLOW`: `intake` → `collecting_documents` → `evaluating_rules` → `needs_clarification` / `human_handoff` / `review_pack_ready` → `completed`)
- `prompts/__init__.py` (`rag_system`, `handoff_notice`, `mock_output_warning`)

### 8.3 Key Database Tables (15 ORM Models)
`organizations`, `users`, `cases`, `conversations`, `messages`, `documents`, `document_chunks`, `embedding_metadata`, `knowledge_sources`, `knowledge_chunks`, `extracted_facts`, `citations`, `workflow_states`, `generated_artifacts`, `audit_events`.

### 8.4 Architecture Decision Records (`docs/decisions/`)
- `ADR-001`: Single PostgreSQL + pgvector database
- `ADR-002`: Protocol-based provider abstractions
- `ADR-003`: Domain Pack architecture (Layer A vs Layer B)
- `ADR-004`: Hybrid retrieval with Reciprocal Rank Fusion (RRF)
- `ADR-005`: Fact provenance & explicit workflow authority
- `ADR-006`: Versioned knowledge chunks & citation integrity (`ON DELETE RESTRICT`)

---

## 9. OFFICIAL GST SOURCES — EXACT DOWNLOAD STATUS & BLOCKERS

### 9.1 What Was Actually Downloaded & Hashed (4 Public HTML Files)
| `source_id` | File in `data/gst/legal_knowledge/raw/` | Bytes | Real SHA-256 | Honest Content Check |
| --- | --- | ---: | --- | --- |
| `SRC-GSTN-ADV-686-2026` | `SRC-GSTN-ADV-686-2026.html` | 7,825 | `60fb94c5abb77ff85b1850ad4d6003fadb80450b722e96b1baa134eac5c4f64b` | **JS SPA shell only** (89 visible chars) |
| `SRC-GST-PORTAL-MAN-AMEND-CORE` | `SRC-GST-PORTAL-MAN-AMEND-CORE.html` | 33,174 | `8de137548ac3b36a5d28dfd6a9819c830d4e9b5cb850cfee2e2af69273b5ed23` | **JS SPA shell only** (47 visible chars) |
| `SRC-CGST-ACT-2017-S2` | `SRC-CGST-ACT-2017-indiacode.html` | 6,818 | `8940c46598cfde67010c2c2a292339340c6a008245b0217220b5ca2c08239b1f` | **JS SPA shell only** (10 visible chars) |
| `SRC-MH-SGST-ACT-RULES` | `SRC-MH-SGST-mahagst.html` | 143,429 | `ae601b24687884713514232b48c6cbd4de8d0bc0c1702aa0757a1285c8258232` | **MAHAGST landing page only** |

### 9.2 Exact Manual Browser Download Checklist (Priority Order)
Why automated fetch failed:
- `cbic.gov.in`, `taxinformation.cbic.gov.in`, `egazette.gov.in`: `SSL: CERTIFICATE_VERIFY_FAILED` (missing Indian Govt root issuer CA in Python's certifi bundle — **do NOT bypass TLS**; download cleanly using your OS browser!).
- `services.gst.gov.in`, `tutorial.gst.gov.in`, `indiacode.nic.in`: client-side JS SPAs — open in browser and **Print → Save as PDF**.
- `https://www.gst.gov.in/help/faq`: returned HTTP **404** — find current FAQ URL in browser.

Download these into **`data/gst/legal_knowledge/raw/`**, compute SHA-256 (`Get-FileHash -Algorithm SHA256`), update `sources.csv` (`raw_file_accessed=true`), and extract cleanly into `extracted/`:
1. **`SRC-CBIC-NOTIF-05-2026-CT`** — Notification No. 05/2026–Central Tax (`G.S.R. 919(E)`, dated `2026-10-26`)
2. **`SRC-CBIC-CORR-GSR-1001E-2026`** — Corrigendum `G.S.R. 1001(E)` (dated `2026-11-18`)
3. **`SRC-CBIC-CORR-GSR-1005E-2026`** — Corrigendum `G.S.R. 1005(E)` (dated `2026-11-25`)
4. **`SRC-GSTN-ADV-686-2026`** — `https://services.gst.gov.in/services/advisoryandreleases/read/686` (PDF export)
5. **`SRC-GST-FORM-REG-14`** & **`SRC-GST-FORM-REG-01`** — Latest official forms + instructions
6. **`SRC-CBIC-INSTR-03-2025-GST`** — CBIC Instruction No. 03/2025–GST (`F. No. CBIC-20016/24/2025-GST`, dated `2025-04-17`)
7. **`SRC-CBIC-NOTIF-18-2025-CT`** — Notification No. 18/2025–Central Tax (Rule 9A & Rule 14A, dated `2025-10-31`)
8. **`SRC-CGST-ACT-2017-S2`, `S25`, `S28`** & **`SRC-CGST-RULES-2017-R8-R10`** — Consolidated PDFs
9. **`SRC-MH-SGST-ACT-RULES`** — Maharashtra GST notifications mirroring `18/2025-CT` and `05/2026-CT` (`mahagst.gov.in`)
10. Historical preservation into **`data/gst/legal_knowledge/superseded/`**: pre-2026 Rule 19, `Instruction No. 03/2023-GST`, legacy `tutorial.gst.gov.in` core-fields manual

---

## 10. UNRESOLVED LEGAL QUESTIONS (`LQ-01`–`LQ-10` — PRACTITIONER SIGN-OFF REQUIRED)

| ID | Question | Impacted Component |
| --- | --- | --- |
| `LQ-01` | Exact verbatim text, provisos, and effective dates of substituted **Rule 19** in Notification 05/2026–CT (`G.S.R. 919(E)`) | `GST-LOC-001`, pathway text |
| `LQ-02` | Do corrigenda `G.S.R. 1001(E)` or `G.S.R. 1005(E)` affect Rule 19, Rule 14B, or `REG-14`? | Source register, Rule 19 |
| `LQ-03` | Exact triggering event for the 15-day `REG-14` deadline (lease execution vs lease start vs possession vs actual use) | `GST-TIM-001` |
| `LQ-04` | Legal/penalty consequences of delayed `REG-14` filing (e.g. u/s 125 vs portal acceptance) | `GST-TIM-001` |
| `LQ-05` | Advisory 686 **3-day dual OTP window**: calendar vs working days, and sole-proprietorship behavior | Mock draft / guidance |
| `LQ-06` | Does CBIC Instruction `03/2025-GST` apply directly to `REG-14` APoB additions (not just fresh `REG-01`)? | Document matrix |
| `LQ-07` | Accepted Maharashtra-specific ownership proofs (MIDC allotment letter, 7/12 extract, Index II, Namuna 8) | Document matrix |
| `LQ-08` | Maharashtra State GST (`MGST`) notifications mirroring `18/2025-CT` and `05/2026-CT` | State jurisdiction |
| `LQ-09` | Any restriction on adding an APoB under an existing **Rule 14A** registration | `GST-REG-002` |
| `LQ-10` | Multi-tier coworking / sub-lease warehouse treatment for manufacturing MSMEs | `GST-PRM-001`, matrix |

---

## 11. KNOWN PRE-EXISTING LAYER A AUDIT GAPS (FIX IN PHASE 1)

From `docs/audit/integration-gaps.md` and `docs/audit/component-status.md`:

| Severity | Issue | Exact File(s) |
| --- | --- | --- |
| **P1** | Failed upload rolls back `FAILED` DB row while leaving orphaned file in `storage/uploads/` | `backend/app/documents/processing/pipeline.py`, `backend/app/dependencies.py` |
| **P1** | Marathi/non-ASCII filenames stripped to `'pdf'` (`sanitize_filename('भाडेकरार.pdf') == 'pdf'`) | `backend/app/core/security/files.py` |
| **P1** | Unbounded upload read into memory before max-size check | `backend/app/api/routes/documents.py`, `backend/app/api/routes/voice.py` |
| **P1** | Missing magic-byte validation (`%PDF`, `PK\x03\x04`, PNG, JPEG, TIFF) | `backend/app/core/security/files.py` |
| **P1** | `EmbeddingIndexer --domain` updates single global `embedding_metadata` row | `backend/app/rag/indexing/indexer.py` |
| **P1** | `Dockerfile` runs `pip install .` before copying source packages | `Dockerfile` |
| **P2** | `LocalFileStorageProvider.save()` checks `root_dir`, not `root_dir / category` | `backend/app/infrastructure/storage/local.py` |
| **P2** | `health.py` returns HTTP 200 `"healthy"` even if PG `pgvector_enabled=False` or providers are `unavailable` | `backend/app/api/routes/health.py` |
| **P2** | `rag.py` drops `rrf_k` when `record_interaction=True`, and skips recording silently if `org_id` missing | `backend/app/api/routes/rag.py` |
| **P2** | `StructuredExtractionService.extract_candidates()` never validates facts against `target_schema`; prior `conflicting` rows left stale on `user_confirmed=True` | `backend/app/ai/extraction/service.py` |
| **P2** | `WorkflowEngine` ignores `conflicting` facts in `required_facts` guard & lacks optimistic locking (`state_version`) | `backend/app/workflows/engine.py` |
| **P2** | `DomainPack.get_validators()` never invoked by Layer A; `HybridRAGService.answer()` should adopt `filter_cited_chunks()` | `backend/app/rag/retrieval/service.py` |
| **P2** | Missing CRUD/read endpoints: list/delete knowledge sources, list documents per case, list/confirm/resolve facts, list audit events, list/get `GeneratedArtifact` | `backend/app/api/routes/` |
| **P2** | `Settings.tts_language_providers` not wired into `factory.py`; `0001_initial_schema.py` missing `effective_from`/`effective_to` indexes | `backend/app/config.py`, `backend/migrations/` |
| **P2** | Relative paths (`./storage`, `./domain_packs`) depend on CWD; `python-json-logger` unused | `backend/app/config.py`, `pyproject.toml` |
| **P3** | `VectorStoreProvider.upsert_knowledge_chunks` Protocol missing `provider_name` kwarg; `MockLLMProvider` echoes header line | `backend/app/core/interfaces/providers.py`, `backend/app/infrastructure/providers/llm.py` |

---

## 12. "AND MORE" — PRIORITIZED EXECUTION ROADMAP FOR THE NEW REPO

After the Git repo is initialized, verified offline, and verified on live PostgreSQL + pgvector:

### Phase 1 — Harden Layer A & Close Audit Defects
1. Fix all **P1** items from Section 11 (Marathi filenames, streaming upload cap, magic bytes, failed-upload persistence/cleanup, `Dockerfile`, `--domain` reindex guard).
2. Fix key **P2** items (`health.py` readiness HTTP status, `rag.py` `rrf_k`/`org_id`, `WorkflowEngine` conflicting-fact guard + optimistic locking, wire `filter_cited_chunks()` in `HybridRAGService.answer()`, wire `DomainPack.get_validators()`).
3. Add a new additive Alembic migration (`0003_...`) to sync `effective_from`/`effective_to` indexes, add optional indexed `review_status`/`is_superseded` columns on `knowledge_sources`/`knowledge_chunks` (replacing Python post-filter for large PG HNSW corpora!), and consider a partial HNSW index `WHERE is_active`.
4. Set up **CI (GitHub Actions)** running `pytest -m "not postgres"`, `mypy`, `ruff`, `evaluate_gst_foundation.py`, and a live `pgvector/pgvector:pg16` service job running `alembic upgrade head && pytest -m postgres`.

### Phase 2 — Real Legal Corpus & Expert Review
1. Manually download all 18 official primary sources listed in Section 9.2 into `data/gst/legal_knowledge/raw/` and compute SHA-256 hashes.
2. Extract page- & rule-preserving text (PyMuPDF / structured HTML parser) into `data/gst/legal_knowledge/extracted/`.
3. Archive superseded texts in `data/gst/legal_knowledge/superseded/`.
4. Have a qualified GST practitioner resolve `LQ-01`–`LQ-10` and review `expected_outputs/*.expected.json` + `apob_document_matrix_v1.json`. Only after sign-off move verified passages to `data/gst/legal_knowledge/reviewed/` as `expert_approved`.
5. Build a repeatable ingestion script `scripts/ingest_legal_corpus.py` using `LegalUnitChunker` + `KnowledgeIngestionPipeline` (never touching `synthetic_cases/`!).

### Phase 3 — Real Local AI Stack Benchmarking
1. **Embeddings**: Run `SentenceTransformersEmbeddingProvider` (`intfloat/multilingual-e5-small`, dim 384) against English, Marathi, and `mr-en` retrieval queries; benchmark Recall@K & MRR vs `MockEmbeddingProvider`.
2. **LLM**: Test `OllamaLLMProvider` (e.g., `llama3.1:8b` or Qwen2.5-7B) on grounded `[Sn]` citations and JSON schema extraction (`target_schema` validation); extend `retry.py` for HTTP `429`/`502`/`503`.
3. **OCR**: Install Tesseract (`eng+mar`), test `apply_ocr_to_pdf_pages()` on real scanned English & Marathi lease/electricity bill PDFs (synthetic/public sample docs only — never private taxpayer data).
4. **Voice**: Install `faster-whisper`, build real audio clips for `VOI-01`–`VOI-06` (+ expand to 30+ clips), benchmark WER and **critical-identifier exact match** (GSTIN, PIN, plot, Gat, dates) on English, Marathi, and code-switched speech; add one real local/open-source TTS adapter (e.g., Piper / Indic TTS) and wire `Settings.tts_language_providers`.

### Phase 4 — Product APIs, Voice Turn & UI
1. Add FastAPI GST endpoints under `/api/v1/gst/` (evaluate case, compare addresses, document checklist, generate Review Pack / Handoff Pack persisted to `GeneratedArtifact`).
2. Add missing platform management endpoints (`GET/DELETE /knowledge/sources`, `GET /documents`, `GET/POST /facts/{id}/confirm`, `GET /artifacts`, `GET /audit`).
3. Add `POST /api/v1/voice/turn` orchestrating: size-capped audio upload → STT → critical-ID read-back confirmation gate → `ConversationService` → `GSTDomainPack` / `ComplianceOrchestrator` → TTS.
4. Build a clean, accessible voice-first frontend (React/Next.js or lightweight web UI) supporting Marathi + English, read-back confirmation modal for GSTIN/PIN/plot/Gat/dates, document upload, conflict side-by-side view, and downloadable mock Review/Handoff Packs with prominent **`MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`** banners.
5. Upgrade `AuthContext` from dev headers to real JWT/OIDC authentication before any shared deployment.

### Phase 5 — Multi-Domain Expansion
1. Add a second lightweight domain pack (e.g., `domain_packs/shops_establishments/` or `domain_packs/fssai/`) implementing `DomainPack` to prove Layer A remains 100% domain-agnostic.
2. Add domain-scoped `embedding_metadata` support if domains ever require distinct embedding models.

---

## 13. QUICK COMMAND CHEATSHEET

| Task | Command (Windows PowerShell, from repo root) |
| --- | --- |
| Activate venv | `.\.venv\Scripts\Activate.ps1` |
| Install dev deps | `python -m pip install -e ".[dev]"` |
| Run offline tests | `python -m pytest -v` |
| Run live PG tests | `$env:TEST_POSTGRES_URL="postgresql+psycopg://..."; python -m pytest -v -m postgres` |
| Run smoke test | `python scripts/smoke_test.py` |
| Type check | `python -m mypy backend/app domain_packs/gst` |
| Lint check | `python -m ruff check backend domain_packs scripts` |
| Regenerate 30 cases | `python scripts/generate_synthetic_cases.py` |
| Run GST evaluation | `python scripts/evaluate_gst_foundation.py` |
| Try official downloads | `python scripts/fetch_gst_sources.py` |
| Rebuild delivery ZIP | `python scripts/build_validation_package.py` |
| Start Docker stack | `docker compose up --build -d` |
| Start API locally (SQLite) | `$env:DATABASE_URL="sqlite:///./local_dev.db"; $env:PYTHONPATH="backend;."; uvicorn app.main:app --reload` |

---

## 14. FINAL REMINDER TO THE RECEIVING ANTIGRAVITY

- Be **brutally honest** about every test run, skipped test, mock provider, TLS failure, and unresolved legal question.
- Never silently change expected test outcomes just to make a suite green.
- Never commit secrets, `.env`, `.venv`, databases, or the delivery ZIP.
- Always stop after bootstrapping/verifying the repo and ask your user before pushing to a remote host or starting Phase 1 code changes.
