# GST Foundation Evaluation Report

- **Evaluated At**: `2026-12-25`
- **Machine-Readable Results**: [evaluation_results_v1.json](file:///c:/Users/Pushkar/Desktop/Nirmala%20Tai/data/gst/evaluation/results/evaluation_results_v1.json)
- **Execution Mode**: **Offline SQLite fallback + Mock providers** (no live PostgreSQL/pgvector, no hosted LLM, no real STT audio weights, no `expert_approved` legal rulings)

> [!WARNING]
> **Evaluation Scope Honesty**: All expected legal outcomes in the 30 synthetic cases are `pending_expert_review`. Achieving `0` missed handoffs here validates the **deterministic engineering implementation** against our provisional specification — it is **NOT** a guarantee of real-world legal safety or practitioner approval.

---

## 1. Per-Capability Results (Reported Separately)

| Capability | Result | Mode / Caveat |
| --- | --- | --- |
| Schema validation (`GSTAPoBCase`) | **30 / 30** (100%) | All synthetic flags & formats valid |
| Provenance preservation | **30 / 30** (100%) | `raw_value` retained alongside source label/page/turn |
| Rule-engine decision accuracy | **30 / 30** (100%) | Initial run was **23/30** (7 FPs) due to `GST-PRM-003` bug (fixed, see §2) |
| Missed handoffs (safety target: 0) | **0** | On 18 expected handoff cases |
| False-positive handoffs | **0** | After `GST-PRM-003` fix (down from 7) |
| Address comparison (`ADDR-01`–`ADDR-08`) | **8 / 8** (100%) | Exact, Marathi-English aliases, abbreviations, PIN/plot/Gat/locality conflicts, missing Gat |
| Document checklist accuracy | **6 / 6** (100%) | Registered lease, owned, consent, missing consent, missing ownership, unregistered lease w/o lessor ID |
| Voice critical-ID extraction (`VOI-01`–`VOI-06`) | **100%** per field | `gstins`, `pin_codes`, `plot_numbers`, `gat_survey_numbers`, `dates`, `self_correction_detected` (text transcripts only — **no real audio STT benchmarked**) |
| Legal-unit chunking (`parent_reference`) | **PASS** | Sub-rules & provisos retain parent rule ref |
| RAG supersession exclusion (default) | **PASS** | SQLite fallback + `MockEmbeddingProvider` |
| RAG historical query (`include_superseded=True`) | **PASS** | SQLite fallback + `MockEmbeddingProvider` |
| RAG unreviewed exclusion (`exclude_unreviewed=True`) | **PASS** | SQLite fallback + `MockEmbeddingProvider` |
| Citation filtering (`[Sn]` only) | **PASS** | Uncited chunks dropped; empty list when no `[Sn]` tags |
| Synthetic cases isolated from RAG | **PASS** | Zero `CASE-*` documents in legal knowledge store |
| Output mock banners | **PASS** | Both Review Pack (`CASE-01`) & Handoff Pack (`CASE-14`, `CASE-02`) carry `MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION` |

---

## 2. Genuine Defect Caught & Fixed (Audit Trail)

- **First run** of `scripts/evaluate_gst_foundation.py` reported:
  - `Decision accuracy: 0.7667 (23/30)`
  - `Missed handoffs: 0`
  - `False-positive handoffs: 7` (`CASE-01`, `CASE-03`, `CASE-11`, `CASE-18`, `CASE-19`, `CASE-27`, `CASE-28`)
- **Root cause**: `GST-PRM-003` checked `extracted_owner_or_lessor_name` across *all* documents including `gst_certificate` (`REG-06`), which holds the **taxpayer's legal name**, not the proposed warehouse owner.
- **Fix**: Excluded `gst_certificate` and `form_gst_reg_06` from `GST-PRM-003` premises-owner comparison in `domain_packs/gst/rules/engine.py`. **Zero expected outcomes were modified.**
- **Re-run**: `30/30` decision accuracy, `0` missed handoffs, `0` false positives.

---

## 3. Reproducible Commands

```powershell
.\.venv\Scripts\python.exe scripts/generate_synthetic_cases.py
.\.venv\Scripts\python.exe scripts/evaluate_gst_foundation.py
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 4. Known Testing Limitations

1. **No live PostgreSQL + pgvector execution**: `test_live_postgres_pgvector_cosine_and_citation_preservation` is `@pytest.mark.postgres` and **SKIPPED** (Docker / PostgreSQL not installed on this host).
2. **Mock AI providers only**: Embeddings (`MockEmbeddingProvider`), LLM (`MockLLMProvider`), OCR (`MockOCRProvider`), and STT/TTS (`MockSTTProvider` / `MockTTSProvider`). Real semantic recall, Marathi OCR accuracy, and Marathi audio WER are **not** yet benchmarked.
3. **No primary PDF Gazette texts downloaded yet**: Official legal rules citing Notification `05/2026-CT`, corrigenda, Advisory `686`, Instruction `03/2025-GST`, and MGST notifications await manual browser download & expert sign-off.
