# Generation & Extension Guide

## 1. Reproducible Commands (Windows PowerShell)

```powershell
# 1. Regenerate 30 synthetic cases + evaluation fixtures
.\.venv\Scripts\python.exe scripts/generate_synthetic_cases.py

# 2. Run independent multi-metric evaluation & sample output generation
.\.venv\Scripts\python.exe scripts/evaluate_gst_foundation.py

# 3. Attempt downloading public official GST sources (requires internet + OS/CA trust for CBIC/eGazette)
.\.venv\Scripts\python.exe scripts/fetch_gst_sources.py

# 4. Run full test suite (SQLite + mock providers; live PG test skips unless TEST_POSTGRES_URL set)
.\.venv\Scripts\python.exe -m pytest -v

# 5. Rebuild self-contained friend-validation package + ZIP
.\.venv\Scripts\python.exe scripts/build_validation_package.py
```

## 2. Adding a New Official GST Source
1. Download the genuine PDF/HTML into `data/gst/legal_knowledge/raw/` (never fabricate files or overwrite existing immutable files).
2. Compute its SHA-256 hash (`Get-FileHash -Algorithm SHA256 <file>`).
3. Add or update its row in `data/gst/source_registry/sources.csv` and `source_versions.csv` (marking `raw_file_accessed=true`).
4. Extract page- and rule-preserving text into `data/gst/legal_knowledge/extracted/`.
5. Have a qualified GST practitioner review before copying into `data/gst/legal_knowledge/reviewed/` and setting `expert_approved`.
6. If replacing an older source, move/mark the older passage `superseded` with `superseded_by=<new_source_id>`.

## 3. Adding a New Synthetic Test Case
1. Add a `_case(...)` entry in `scripts/generate_synthetic_cases.py` using strictly fictional GSTINs (`NNTESTXNNNNXNZN`).
2. Define `expected_decision`, `expected_handoff`, `expected_triggering_rules`, and `source_references` **before** adjusting rules.
3. Keep `expert_review_status: "pending_expert_review"` until validated by a human expert.
4. Never ingest `data/gst/synthetic_cases/` into the official legal RAG corpus.

## 4. Adding or Modifying a Rule
1. Register the rule metadata in `data/gst/structured_rules/registration_rules/rules_catalog_v1.json`.
2. Implement pure Python logic inside `domain_packs/gst/rules/engine.py` with explicit `rule_basis` and `review_status`.
3. Add unit tests in `backend/tests/unit/test_gst_domain.py`.
4. Re-run `scripts/evaluate_gst_foundation.py` and document changes in `docs/gst_data/rule-catalogue.md`.

## 5. Adding a New Compliance Domain Pack (e.g., FSSAI, Shops & Establishments)
1. Create `domain_packs/<domain_id>/` implementing `DomainPack` (`manifest.yaml`, `get_fact_schema()`, `get_workflow_definition()`, `get_prompts()`, `get_validators()`).
2. Store domain datasets under `data/<domain_id>/` — keep Layer A (`backend/app/`) strictly domain-agnostic.
3. Enable `<domain_id>` in `ENABLED_DOMAIN_PACKS` (`.env` / `Settings`).
