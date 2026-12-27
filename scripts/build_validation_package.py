"""Build the self-contained DELIVERY_FOR_VALIDATION/ directory and verified ZIP archive.

Copies actual deliverables (no broken symlinks, no secrets, no .venv, no .env, no .db,
no caches, no .git internals) and writes a packaging manifest recording origin & version.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = REPO_ROOT / "DELIVERY_FOR_VALIDATION"
ZIP_PATH = REPO_ROOT / "DELIVERY_FOR_VALIDATION.zip"

EXCLUDE_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", ".git", ".env"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".pem", ".key"}


def _copy_file(src: Path, dst: Path, manifest: list[dict[str, object]]) -> None:
    if not src.exists():
        raise FileNotFoundError(f"Missing expected artifact: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    data = dst.read_bytes()
    manifest.append(
        {
            "origin": str(src.relative_to(REPO_ROOT)).replace("\\", "/"),
            "package_path": str(dst.relative_to(PKG_ROOT)).replace("\\", "/"),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    )


def _copy_tree(src_dir: Path, dst_dir: Path, manifest: list[dict[str, object]]) -> None:
    if not src_dir.exists():
        raise FileNotFoundError(f"Missing expected directory: {src_dir}")
    for p in sorted(src_dir.rglob("*")):
        if not p.is_file():
            continue
        if any(part in EXCLUDE_NAMES for part in p.parts):
            continue
        if p.suffix.lower() in EXCLUDE_SUFFIXES:
            continue
        rel = p.relative_to(src_dir)
        _copy_file(p, dst_dir / rel, manifest)


def _write_text(dst: Path, content: str, manifest: list[dict[str, object]]) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(content, encoding="utf-8")
    data = dst.read_bytes()
    manifest.append(
        {
            "origin": "generated_by_build_validation_package.py",
            "package_path": str(dst.relative_to(PKG_ROOT)).replace("\\", "/"),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    )


def main() -> None:
    if PKG_ROOT.exists():
        shutil.rmtree(PKG_ROOT)
    PKG_ROOT.mkdir(parents=True, exist_ok=True)

    manifest: list[dict[str, object]] = []

    # Top-level README_FIRST.md & master handoff README ("readme mahi.md")
    _write_text(
        PKG_ROOT / "README_FIRST.md",
        """# DELIVERY FOR VALIDATION — GST Compliance Data-Engineering Foundation

> **MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION**
>
> All legal interpretations referencing post-2025/2026 notifications remain **`pending_expert_review`** (zero items are marked `expert_approved`).

## Start Here
1. **Creating the Git repo or handing off to another Antigravity?** Read **`readme mahi.md`** first! The complete deployable repository snapshot is inside **`15_COMPLETE_REPO_SOURCE/`**.
2. **Doing an independent technical/legal review?** Open **`13_FRIEND_VALIDATION/START_HERE.md`** first.
3. Follow **`13_FRIEND_VALIDATION/VALIDATION_CHECKLIST.md`** for technical validation.
4. Keep **`13_FRIEND_VALIDATION/LEGAL_REVIEW_CHECKLIST.md`** strictly separate (requires a qualified GST practitioner).

## What This Package Contains
- Self-contained snapshot of the **Maharashtra MSME Warehouse APoB** GST data-engineering track (`dataset_version: 0.2.0`).
- Real downloaded files (`03_OFFICIAL_SOURCE_DOCUMENTS/`) clearly flagged where JS SPA shells or landing pages lack full Gazette text.
- 30 fictional synthetic cases (`07_SYNTHETIC_DATASET/`), deterministic rule engine & schemas (`05_STRUCTURED_SCHEMAS_AND_RULES/`), document matrix (`06_DOCUMENT_REQUIREMENTS/`), address intelligence (`08_ADDRESS_INTELLIGENCE/`), RAG & citation code (`09_RAG_AND_CITATIONS/`), sample Review & Handoff Packs (`10_OUTPUT_TEMPLATES_AND_SAMPLES/`), and reproducible evaluation results (`11_EVALUATION_AND_TEST_RESULTS/`).
- Complete deployable Git repository source in **`15_COMPLETE_REPO_SOURCE/`** so a friend can initialize, test, Dockerize, and push a clean Git repo immediately.
- No `.venv`, `.env`, secrets, credentials, databases, caches, or `.git` internals are included.
""",
        manifest,
    )
    _copy_file(REPO_ROOT / "readme mahi.md", PKG_ROOT / "readme mahi.md", manifest)

    # 01_PROJECT_OVERVIEW
    _copy_file(REPO_ROOT / "README.md", PKG_ROOT / "01_PROJECT_OVERVIEW" / "REPO_README.md", manifest)
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "scope-and-assumptions.md", PKG_ROOT / "01_PROJECT_OVERVIEW" / "scope-and-assumptions.md", manifest)
    _copy_file(REPO_ROOT / "docs" / "milestones" / "milestone-1a.md", PKG_ROOT / "01_PROJECT_OVERVIEW" / "milestone-1a.md", manifest)
    _copy_file(REPO_ROOT / "pyproject.toml", PKG_ROOT / "01_PROJECT_OVERVIEW" / "pyproject.toml", manifest)

    # 02_SOURCE_REGISTRY
    _copy_tree(REPO_ROOT / "data" / "gst" / "source_registry", PKG_ROOT / "02_SOURCE_REGISTRY", manifest)
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "source-review-report.md", PKG_ROOT / "02_SOURCE_REGISTRY" / "source-review-report.md", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "manifests" / "dataset_versions.json", PKG_ROOT / "02_SOURCE_REGISTRY" / "dataset_versions.json", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "manifests" / "generation_log.csv", PKG_ROOT / "02_SOURCE_REGISTRY" / "generation_log.csv", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "manifests" / "fetch_attempts.json", PKG_ROOT / "02_SOURCE_REGISTRY" / "fetch_attempts.json", manifest)

    # 03_OFFICIAL_SOURCE_DOCUMENTS
    _copy_tree(REPO_ROOT / "data" / "gst" / "legal_knowledge" / "raw", PKG_ROOT / "03_OFFICIAL_SOURCE_DOCUMENTS" / "raw", manifest)
    _copy_tree(REPO_ROOT / "data" / "gst" / "legal_knowledge" / "reviewed", PKG_ROOT / "03_OFFICIAL_SOURCE_DOCUMENTS" / "reviewed", manifest)
    _copy_tree(REPO_ROOT / "data" / "gst" / "legal_knowledge" / "superseded", PKG_ROOT / "03_OFFICIAL_SOURCE_DOCUMENTS" / "superseded", manifest)

    # 04_EXTRACTED_KNOWLEDGE
    _copy_tree(REPO_ROOT / "data" / "gst" / "legal_knowledge" / "extracted", PKG_ROOT / "04_EXTRACTED_KNOWLEDGE", manifest)

    # 05_STRUCTURED_SCHEMAS_AND_RULES
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "schemas", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "schemas", manifest)
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "rules", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "rules", manifest)
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "workflows", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "workflows", manifest)
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "prompts", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "prompts", manifest)
    _copy_file(REPO_ROOT / "domain_packs" / "gst" / "manifest.yaml", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "manifest.yaml", manifest)
    _copy_file(REPO_ROOT / "domain_packs" / "gst" / "__init__.py", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "gst_domain_pack__init__.py", manifest)
    _copy_tree(REPO_ROOT / "data" / "gst" / "structured_rules" / "registration_rules", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "rules_catalog", manifest)
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "rule-catalogue.md", PKG_ROOT / "05_STRUCTURED_SCHEMAS_AND_RULES" / "rule-catalogue.md", manifest)

    # 06_DOCUMENT_REQUIREMENTS
    _copy_tree(REPO_ROOT / "data" / "gst" / "structured_rules" / "document_requirements", PKG_ROOT / "06_DOCUMENT_REQUIREMENTS" / "matrix_data", manifest)
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "document_requirements", PKG_ROOT / "06_DOCUMENT_REQUIREMENTS" / "evaluator", manifest)

    # 07_SYNTHETIC_DATASET
    _copy_tree(REPO_ROOT / "data" / "gst" / "synthetic_cases", PKG_ROOT / "07_SYNTHETIC_DATASET", manifest)
    _copy_file(REPO_ROOT / "scripts" / "generate_synthetic_cases.py", PKG_ROOT / "07_SYNTHETIC_DATASET" / "generate_synthetic_cases.py", manifest)

    # 08_ADDRESS_INTELLIGENCE
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "address", PKG_ROOT / "08_ADDRESS_INTELLIGENCE" / "code", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "structured_rules" / "address_aliases.json", PKG_ROOT / "08_ADDRESS_INTELLIGENCE" / "address_aliases.json", manifest)

    # 09_RAG_AND_CITATIONS
    _copy_tree(REPO_ROOT / "backend" / "app" / "rag", PKG_ROOT / "09_RAG_AND_CITATIONS" / "rag", manifest)
    _copy_file(REPO_ROOT / "backend" / "app" / "infrastructure" / "database" / "vector_store.py", PKG_ROOT / "09_RAG_AND_CITATIONS" / "vector_store.py", manifest)
    _copy_file(REPO_ROOT / "backend" / "app" / "core" / "interfaces" / "providers.py", PKG_ROOT / "09_RAG_AND_CITATIONS" / "providers.py", manifest)
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "voice", PKG_ROOT / "09_RAG_AND_CITATIONS" / "voice_confirmation", manifest)

    # 10_OUTPUT_TEMPLATES_AND_SAMPLES
    _copy_tree(REPO_ROOT / "domain_packs" / "gst" / "outputs", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "templates", manifest)
    _copy_tree(REPO_ROOT / "data" / "gst" / "evaluation" / "results" / "samples", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "samples", manifest)
    # Complete end-to-end sample trace (input -> expected -> docs -> conversation -> output)
    _copy_file(REPO_ROOT / "data" / "gst" / "synthetic_cases" / "case_definitions" / "CASE-01-clean_registered_lease.json", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "end_to_end_CASE-01" / "input_case.json", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "synthetic_cases" / "documents" / "CASE-01-clean_registered_lease.docs.md", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "end_to_end_CASE-01" / "documents.md", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "synthetic_cases" / "conversations" / "CASE-01-clean_registered_lease.conversation.json", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "end_to_end_CASE-01" / "conversation.json", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "synthetic_cases" / "expected_outputs" / "CASE-01-clean_registered_lease.expected.json", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "end_to_end_CASE-01" / "expected.json", manifest)
    _copy_file(REPO_ROOT / "data" / "gst" / "evaluation" / "results" / "samples" / "SAMPLE_REVIEW_PACK_CASE-01.md", PKG_ROOT / "10_OUTPUT_TEMPLATES_AND_SAMPLES" / "end_to_end_CASE-01" / "generated_review_pack.md", manifest)

    # 11_EVALUATION_AND_TEST_RESULTS
    _copy_tree(REPO_ROOT / "data" / "gst" / "evaluation", PKG_ROOT / "11_EVALUATION_AND_TEST_RESULTS" / "eval_data_and_results", manifest)
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "evaluation-report.md", PKG_ROOT / "11_EVALUATION_AND_TEST_RESULTS" / "evaluation-report.md", manifest)
    _copy_file(REPO_ROOT / "scripts" / "evaluate_gst_foundation.py", PKG_ROOT / "11_EVALUATION_AND_TEST_RESULTS" / "evaluate_gst_foundation.py", manifest)
    _copy_file(REPO_ROOT / "backend" / "tests" / "unit" / "test_gst_domain.py", PKG_ROOT / "11_EVALUATION_AND_TEST_RESULTS" / "test_gst_domain.py", manifest)

    # 12_ARCHITECTURE_AND_DATA_DICTIONARY
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "data-blueprint.md", PKG_ROOT / "12_ARCHITECTURE_AND_DATA_DICTIONARY" / "data-blueprint.md", manifest)
    _copy_file(REPO_ROOT / "docs" / "gst_data" / "generation-guide.md", PKG_ROOT / "12_ARCHITECTURE_AND_DATA_DICTIONARY" / "generation-guide.md", manifest)
    _copy_file(REPO_ROOT / "docs" / "architecture" / "overview.md", PKG_ROOT / "12_ARCHITECTURE_AND_DATA_DICTIONARY" / "platform_architecture_overview.md", manifest)
    _copy_tree(REPO_ROOT / "docs" / "decisions", PKG_ROOT / "12_ARCHITECTURE_AND_DATA_DICTIONARY" / "ADRs", manifest)

    # 13_FRIEND_VALIDATION (all 6 required documents)
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "START_HERE.md",
        """# Start Here — Independent Validation Guide

Thank you for independently reviewing the **GST Compliance Data-Engineering Foundation** (Maharashtra MSME adding one warehouse as an Additional Place of Business).

> **Important Distinction**: Technical validation (schemas, tests, synthetic cases, RAG/citation plumbing) is **separate** from Legal validation (statutory accuracy under CGST/MGST law). Approving this package technically does **NOT** constitute legal approval.

## Exact Inspection Order
1. `../01_PROJECT_OVERVIEW/scope-and-assumptions.md` — frozen scope & exclusions.
2. `../02_SOURCE_REGISTRY/source-review-report.md` & `sources.csv` — verify honesty of downloaded vs undownloaded sources.
3. `../03_OFFICIAL_SOURCE_DOCUMENTS/raw/` & `../04_EXTRACTED_KNOWLEDGE/` — inspect actual fetched files (notice 3 are JS SPA shells and 1 is a landing page).
4. `../05_STRUCTURED_SCHEMAS_AND_RULES/rule-catalogue.md` & `rules/engine.py` — inspect the 15 ordered rules.
5. `../06_DOCUMENT_REQUIREMENTS/matrix_data/apob_document_matrix_v1.json` — check requirement categories & provisional labels.
6. `../07_SYNTHETIC_DATASET/` — spot-check fictional cases (`CASE-01`..`CASE-30`) & ensure zero real credentials.
7. `../08_ADDRESS_INTELLIGENCE/` — verify Marathi-English aliases & confirm protected identifiers never auto-correct.
8. `../09_RAG_AND_CITATIONS/` — inspect legal-unit chunking, supersession/review-status filters, and `[Sn]` citation filtering.
9. `../10_OUTPUT_TEMPLATES_AND_SAMPLES/end_to_end_CASE-01/` — walk through one complete case input → generated mock output.
10. `../11_EVALUATION_AND_TEST_RESULTS/evaluation-report.md` & `eval_data_and_results/results/evaluation_results_v1.json`.
11. `../14_KNOWN_LIMITATIONS/LIMITATIONS_AND_BLOCKERS.md`.
12. Complete `VALIDATION_CHECKLIST.md`, log any defects via `ISSUE_REPORT_TEMPLATE.md`, and record your verdict in `VALIDATION_SUMMARY_TEMPLATE.md`.

## Status Legend
- **Complete (Offline / SQLite / Mock)**: Schemas, rule engine, address comparator, document matrix, 30 synthetic cases, mock Review/Handoff packs, evaluation harness, unit/integration tests.
- **Provisional (`pending_expert_review`)**: All post-2025/2026 legal rules (Rule 19 substitution, 3-day OTP, 15-day trigger, Instruction 03/2025–GST applicability to REG-14).
- **Disputed**: Legacy GST Portal core-fields tutorial (`SRC-GST-PORTAL-MAN-AMEND-CORE`).
- **Blocked**: Live PostgreSQL + pgvector (Docker not installed); full Gazette/CBIC PDFs (TLS CA bundle / JS SPA shells).
""",
        manifest,
    )
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "VALIDATION_CHECKLIST.md",
        """# Technical Validation Checklist

Mark each item `[x]` (Pass), `[!]` (Issue — file in `ISSUE_REPORT_TEMPLATE.md`), or `[ ]` (Not checked).

## 1. Source Registry Integrity
- [ ] Every row in `sources.csv` has a unique `source_id` and valid `verification_status`.
- [ ] Zero entries are marked `expert_approved`.
- [ ] Every non-empty `hash` matches the actual SHA-256 of the file in `03_OFFICIAL_SOURCE_DOCUMENTS/raw/`.
- [ ] Secondary blogs (`SRC-SEC-*`) are marked `secondary_non_authoritative`.
- [ ] JS SPA shells & MAHAGST homepage are honestly labelled (not claimed as full legal texts).

## 2. Schemas & Provenance
- [ ] Invalid PIN (e.g. 5 digits) and bad GSTIN length are rejected.
- [ ] Raw values are never silently overwritten by normalized values.
- [ ] Spoken vs document-extracted sources remain distinguishable.

## 3. Synthetic Dataset
- [ ] 30 case files exist with matching expected outputs, profiles, documents, and conversations.
- [ ] All GSTINs use fictional test identifiers (`NNTEST...`).
- [ ] Every expected output is marked `pending_expert_review`.
- [ ] Synthetic cases are NOT mixed into the legal RAG corpus.

## 4. Rule Engine & Document Matrix
- [ ] Goa warehouse (`CASE-04`, PIN `403001`) triggers `handoff`, proving State is not inferred from PIN.
- [ ] SEZ (`CASE-21`), Rule 14A (`CASE-22`), Rule 14B (`CASE-23`), PPoB replacement (`CASE-07`), duplicate (`CASE-08`), inactive (`CASE-09`), composition (`CASE-10`) all trigger `handoff`.
- [ ] Late case (`CASE-20`) triggers `handoff` for review and does NOT claim legal invalidity.
- [ ] `GST-PRM-003` ignores taxpayer `gst_certificate` when checking warehouse owner mismatch.

## 5. Address Intelligence
- [ ] Marathi-English alias case (`CASE-13`) matches as `spelling_variant`.
- [ ] PIN/plot/Gat conflicts (`CASE-02`, `CASE-12`) trigger `conflict` / `handoff`.

## 6. RAG & Citations
- [ ] `LegalUnitChunker` preserves `parent_reference` for sub-rules and provisos.
- [ ] Default retrieval excludes `is_superseded=True` passages.
- [ ] `include_superseded=True` retrieves historical passages for earlier `effective_on` dates.
- [ ] `exclude_unreviewed=True` hides `pending_expert_review` passages.
- [ ] `filter_cited_chunks` drops uncited retrieved chunks.

## 7. Outputs & Reproducibility
- [ ] Every sample Review Pack & Handoff Pack displays `MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`.
- [ ] Evaluation & pytest commands reproduce cleanly (see `TEST_EXECUTION_GUIDE.md`).
""",
        manifest,
    )
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "TEST_EXECUTION_GUIDE.md",
        r"""# Test Execution & Reproducibility Guide

Run commands from the **full repository root** (Windows PowerShell) with Python 3.12+ and `.venv` activated:

```powershell
# 1. Regenerate 30 synthetic cases + evaluation fixtures
.\.venv\Scripts\python.exe scripts/generate_synthetic_cases.py

# 2. Run independent evaluation runner
.\.venv\Scripts\python.exe scripts/evaluate_gst_foundation.py

# 3. Run full pytest suite (SQLite fallback + mock providers)
.\.venv\Scripts\python.exe -m pytest -v

# 4. Static lint & type checks
.\.venv\Scripts\python.exe -m ruff check backend domain_packs scripts
.\.venv\Scripts\python.exe -m mypy backend/app domain_packs/gst
```

### Live PostgreSQL + pgvector Test (Optional — Requires Docker)
If you have Docker Desktop installed, the skipped `@pytest.mark.postgres` test can be run with:
```powershell
docker run -d --name pg_verify -e POSTGRES_USER=test_user -e POSTGRES_PASSWORD=test_pass -e POSTGRES_DB=compliance_verify -p 55432:5432 pgvector/pgvector:pg16
$env:TEST_POSTGRES_URL="postgresql+psycopg://test_user:test_pass@localhost:55432/compliance_verify"
.\.venv\Scripts\python.exe -m pytest -v -m postgres
docker rm -f pg_verify
```

### Verify File SHA-256 Hashes in This Package (PowerShell)
```powershell
Get-FileHash -Algorithm SHA256 .\03_OFFICIAL_SOURCE_DOCUMENTS\raw\SRC-GSTN-ADV-686-2026.html
```
Compare against `02_SOURCE_REGISTRY/sources.csv`.
""",
        manifest,
    )
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "ISSUE_REPORT_TEMPLATE.md",
        """# Issue Report Template

Copy this block for each issue found:

```markdown
### Issue ID: VAL-001
- **Severity**: P0 (crash/data loss/missed handoff) | P1 (incorrect rule/citation/security) | P2 (clarity/docs) | P3 (polish)
- **Category**: Source Integrity | Schema | Synthetic Data | Rule Logic | Document Matrix | Address | RAG/Citations | Output Pack | Reproducibility | Legal Question
- **File Path**: <relative path>
- **Case ID / Source ID**: <e.g. CASE-04-goa_interstate_warehouse>
- **Expected Behaviour**: <what should happen>
- **Actual Behaviour**: <what actually happened>
- **Evidence / Screenshot / Output**: <snippet>
- **Suggested Fix**: <optional>
```
""",
        manifest,
    )
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "VALIDATION_SUMMARY_TEMPLATE.md",
        """# Technical Validation Summary Template

- **Reviewer Name / Initials**: _____________________
- **Review Date**: _____________________
- **Environment**: OS / Python version / Docker PG available? (Yes/No)
- **Package Version**: `0.2.0` (`DELIVERY_FOR_VALIDATION`)

## Verdict (Select One)
- [ ] **PASS** — Technical foundation matches documented scope & claims.
- [ ] **PASS WITH ISSUES** — Core works; non-blocking P2/P3 issues logged.
- [ ] **FAIL** — Blocking P0/P1 defects found.

## Disclaimer
This technical validation verdict does **NOT** constitute legal certification or approval of Indian GST statutory interpretations. Legal approval requires a qualified GST practitioner completing `LEGAL_REVIEW_CHECKLIST.md`.

## Summary of Issues Found
- P0: ___
- P1: ___
- P2: ___
- P3: ___

## Notes & Recommendations
- 
""",
        manifest,
    )
    _write_text(
        PKG_ROOT / "13_FRIEND_VALIDATION" / "LEGAL_REVIEW_CHECKLIST.md",
        """# Legal Review Checklist (Qualified GST Practitioner Only)

> **DO NOT** mark items approved unless you are a qualified GST professional (CA / Advocate / GST Practitioner) reviewing **downloaded primary Gazette/CBIC PDFs**.

1. **`LQ-01` (Notification No. 05/2026–Central Tax, G.S.R. 919(E))**: Confirm verbatim text, provisos, and effective dates of substituted **Rule 19**. Does APoB truly bypass officer approval?
2. **`LQ-02` (Corrigenda `G.S.R. 1001(E)` & `G.S.R. 1005(E)`)**: Confirm neither corrigendum alters Rule 19, Rule 14B, or `FORM GST REG-14`.
3. **`LQ-03` (15-day trigger)**: Under substituted Rule 19(1), what starts the 15-day clock for a new warehouse (lease execution, lease start, possession handover, or actual use)?
4. **`LQ-04` (Late `REG-14` filing)**: Confirm penalty/remediation consequences (e.g. Section 125 general penalty vs portal acceptance) — verify our `handoff` policy.
5. **`LQ-05` (GSTN Advisory No. 686)**: Confirm 3-day dual OTP verification window (calendar vs working days) and sole-proprietorship behavior.
6. **`LQ-06` (CBIC Instruction No. 03/2025–GST)**: Confirm whether rented/leased proof rules (and ban on demanding lessor PAN/Aadhaar/photos) apply directly to `REG-14` APoB amendments, not just `REG-01`.
7. **`LQ-07` (Maharashtra docs)**: Confirm accepted MH-specific premises proofs (MIDC allotment letter, 7/12 extract, Index II, Namuna 8).
8. **`LQ-08` (MGST Act/Rules)**: Confirm corresponding Maharashtra State GST notifications mirroring `18/2025-CT` and `05/2026-CT`.
9. **`LQ-09` (Rule 14A)**: Confirm whether existing Rule 14A registrations have any restriction on adding an APoB.
10. **`LQ-10` (Coworking/sub-lease)**: Confirm acceptable evidence or mandatory handoff policy for manufacturing MSME warehouses in coworking/shared facilities.
11. **Synthetic Case Expected Outputs**: Review `expected_outputs/*.expected.json` and sign off which cases may move from `pending_expert_review` to `expert_approved`.
""",
        manifest,
    )

    # 14_KNOWN_LIMITATIONS
    _write_text(
        PKG_ROOT / "14_KNOWN_LIMITATIONS" / "LIMITATIONS_AND_BLOCKERS.md",
        """# Known Limitations & Remaining Blockers

## 1. Legal / Source Blockers
- **0 full Gazette/CBIC PDFs downloaded yet**:
  - `services.gst.gov.in`, `tutorial.gst.gov.in`, and `indiacode.nic.in` returned HTTP 200 **client-side JS SPA shells** without statutory/advisory text.
  - `mahagst.gov.in/en` returned the portal homepage HTML, not the MGST amendment notification PDF.
  - `cbic.gov.in`, `taxinformation.cbic.gov.in`, and `egazette.gov.in` failed TLS certificate validation (`CERTIFICATE_VERIFY_FAILED`: missing NIC/Govt root issuer in Python's CA bundle). TLS verification was intentionally **NOT** bypassed.
  - `https://www.gst.gov.in/help/faq` returned HTTP 404.
- **0 items are `expert_approved`**: All post-2025/2026 interpretations (`LQ-01`–`LQ-10`) remain `pending_expert_review`.

## 2. Infrastructure / AI Provider Limitations
- **Live PostgreSQL + pgvector NOT verified**: Docker / PostgreSQL are not installed on this host; `@pytest.mark.postgres` test is skipped. All DB/RAG verification ran on **SQLite fallback**.
- **Mock AI providers only**: `MockEmbeddingProvider`, `MockLLMProvider`, `MockOCRProvider`, `MockSTTProvider`, `MockTTSProvider`. Real semantic retrieval quality, Devanagari OCR accuracy, and Marathi/code-switched audio WER are **not** yet benchmarked.
- **Voice evaluation** covers text-level critical-identifier extraction and self-correction detection (`VOI-01`–`VOI-06`), not real audio ASR.

## 3. Pre-Existing Platform Gaps (Documented in Repo Audit)
- Marathi/non-ASCII filename sanitization in `backend/app/core/security/files.py`.
- Unbounded upload reads & missing magic-byte checks.
- Failed-upload DB status rollback in `backend/app/documents/processing/pipeline.py`.
- `WorkflowEngine` optimistic locking & `conflicting` fact check.
- `Dockerfile` `pip install .` ordering.
""",
        manifest,
    )

    # 15_COMPLETE_REPO_SOURCE — full clean deployable Git repository blueprint
    repo_snap = PKG_ROOT / "15_COMPLETE_REPO_SOURCE"
    for root_file in (
        ".dockerignore",
        ".env.example",
        ".gitignore",
        "CHANGELOG.md",
        "Dockerfile",
        "README.md",
        "readme mahi.md",
        "docker-compose.yml",
        "pyproject.toml",
    ):
        _copy_file(REPO_ROOT / root_file, repo_snap / root_file, manifest)
    for top_dir in ("backend", "data", "docker", "docs", "domain_packs", "scripts"):
        _copy_tree(REPO_ROOT / top_dir, repo_snap / top_dir, manifest)
    for storage_sub in ("uploads", "processed", "generated"):
        gitkeep = REPO_ROOT / "storage" / storage_sub / ".gitkeep"
        if gitkeep.exists():
            _copy_file(gitkeep, repo_snap / "storage" / storage_sub / ".gitkeep", manifest)

    # Package manifest recording every copied file's origin + SHA-256
    pkg_manifest = {
        "package_name": "DELIVERY_FOR_VALIDATION",
        "dataset_version": "0.2.0",
        "built_at": datetime.now(UTC).isoformat(),
        "total_files": len(manifest),
        "exclusions": sorted(EXCLUDE_NAMES | EXCLUDE_SUFFIXES),
        "files": manifest,
    }
    (PKG_ROOT / "PACKAGE_MANIFEST.json").write_text(
        json.dumps(pkg_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Create ZIP archive
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(PKG_ROOT.rglob("*")):
            if file_path.is_file():
                arcname = Path("DELIVERY_FOR_VALIDATION") / file_path.relative_to(PKG_ROOT)
                zf.write(file_path, arcname.as_posix())

    # Verify ZIP integrity
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"ZIP integrity failure at {bad}"
        names = zf.namelist()
        for forbidden in (".venv/", ".git/", "__pycache__/"):
            assert not any(forbidden in n for n in names), f"Forbidden entry in ZIP: {forbidden}"
        assert not any(n.endswith("/.env") or n == ".env" for n in names), (
            "Forbidden .env file found in ZIP"
        )
        assert not any(n.endswith((".db", ".sqlite", ".sqlite3", ".pem", ".key")) for n in names), (
            "Forbidden DB or key file found in ZIP"
        )

    print(f"Built {PKG_ROOT} ({len(manifest) + 1} files)")
    print(f"Built & verified {ZIP_PATH} ({ZIP_PATH.stat().st_size:,} bytes, {len(names)} entries)")


if __name__ == "__main__":
    main()
