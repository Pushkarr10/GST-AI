"""Independent, reproducible evaluation runner for the GST APoB data-engineering track.

Evaluates each capability SEPARATELY (never hides failures behind one aggregate score):
1. Schema & provenance preservation
2. Address comparison accuracy
3. Document checklist accuracy
4. Rule-engine decision accuracy & triggering rules
5. Handoff safety (missed handoffs AND false positives reported explicitly)
6. Retrieval contract & citation integrity (isolated SQLite + MockEmbeddingProvider)
7. Voice critical-identifier extraction & self-correction detection
8. Output template generation (Review Pack & Handoff Pack mock-banner checks)
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT))

from app.config import Settings
from app.core.interfaces import RetrievalFilters
from app.core.schemas import RetrievedChunk
from app.infrastructure.database import (
    SQLAlchemyVectorStore,
    build_engine,
    create_session_factory,
    init_sqlite_schema,
    unit_of_work,
)
from app.infrastructure.providers import MockEmbeddingProvider
from app.rag.chunking import LegalUnitChunker
from app.rag.citations import build_citations, filter_cited_chunks
from app.rag.ingestion import KnowledgeIngestionPipeline
from domain_packs.gst.address import compare_addresses
from domain_packs.gst.document_requirements import evaluate_document_checklist
from domain_packs.gst.outputs import (
    MOCK_BANNER,
    build_handoff_pack,
    build_review_pack,
    render_handoff_pack_markdown,
    render_review_pack_markdown,
)
from domain_packs.gst.rules import RuleOutcome, evaluate_gst_apob_case
from domain_packs.gst.schemas import GSTAddress, GSTAPoBCase
from domain_packs.gst.voice import extract_critical_identifiers

SYN_ROOT = REPO_ROOT / "data" / "gst" / "synthetic_cases"
EVAL_ROOT = REPO_ROOT / "data" / "gst" / "evaluation"
RESULTS_DIR = EVAL_ROOT / "results"
SAMPLES_DIR = RESULTS_DIR / "samples"


def eval_cases_and_handoffs() -> dict[str, Any]:
    case_files = sorted((SYN_ROOT / "case_definitions").glob("*.json"))
    per_case: list[dict[str, Any]] = []
    decision_matches = 0
    schema_valid = 0
    provenance_preserved = 0
    missed_handoffs: list[str] = []
    false_positive_handoffs: list[str] = []
    failures: list[dict[str, Any]] = []

    for cpath in case_files:
        raw_case = json.loads(cpath.read_text(encoding="utf-8"))
        exp_path = SYN_ROOT / "expected_outputs" / f"{raw_case['case_id']}.expected.json"
        expected = json.loads(exp_path.read_text(encoding="utf-8"))
        case = GSTAPoBCase.model_validate(raw_case)
        schema_valid += 1
        if case.is_synthetic_test_data and all(p.raw_value is not None for p in case.fact_provenance):
            provenance_preserved += 1

        summary = evaluate_gst_apob_case(case)
        actual_dec = summary.overall_decision.value
        actual_handoff = summary.overall_decision == RuleOutcome.HANDOFF
        exp_dec = expected["expected_decision"]
        exp_handoff = bool(expected["expected_handoff"])
        exp_rules = set(expected["expected_triggering_rules"])
        act_rules = set(summary.triggering_rule_ids)
        rules_match = exp_rules.issubset(act_rules) if exp_rules else (len(act_rules) == 0)

        dec_ok = actual_dec == exp_dec
        if dec_ok:
            decision_matches += 1
        if exp_handoff and not actual_handoff:
            missed_handoffs.append(case.case_id)
        if not exp_handoff and actual_handoff:
            false_positive_handoffs.append(case.case_id)
        if not dec_ok or not rules_match:
            failures.append(
                {
                    "case_id": case.case_id,
                    "expected_decision": exp_dec,
                    "actual_decision": actual_dec,
                    "expected_triggering_rules": sorted(exp_rules),
                    "actual_triggering_rules": sorted(act_rules),
                }
            )
        per_case.append(
            {
                "case_id": case.case_id,
                "expected_decision": exp_dec,
                "actual_decision": actual_dec,
                "expected_handoff": exp_handoff,
                "actual_handoff": actual_handoff,
                "expected_triggering_rules": sorted(exp_rules),
                "actual_triggering_rules": sorted(act_rules),
                "decision_match": dec_ok,
                "rules_match": rules_match,
                "expert_review_status": expected["expert_review_status"],
            }
        )

    return {
        "total_cases": len(case_files),
        "schema_valid_count": schema_valid,
        "provenance_intact_count": provenance_preserved,
        "decision_matches": decision_matches,
        "decision_accuracy": round(decision_matches / len(case_files), 4) if case_files else 0.0,
        "missed_handoffs_count": len(missed_handoffs),
        "missed_handoffs": missed_handoffs,
        "false_positive_handoffs_count": len(false_positive_handoffs),
        "false_positive_handoffs": false_positive_handoffs,
        "failures": failures,
        "per_case": per_case,
        "review_status": "pending_expert_review",
    }


def eval_address_comparison() -> dict[str, Any]:
    cases = json.loads((EVAL_ROOT / "extraction" / "address_cases_v1.json").read_text(encoding="utf-8"))
    passed = 0
    failures: list[dict[str, Any]] = []
    for item in cases:
        left = GSTAddress.model_validate(item["left"])
        right = GSTAddress.model_validate(item["right"])
        rep = compare_addresses(left, right)
        ok = rep.overall_status == item["expected_overall"]
        if ok:
            passed += 1
        else:
            failures.append(
                {
                    "id": item["id"],
                    "expected": item["expected_overall"],
                    "actual": rep.overall_status,
                }
            )
    return {
        "total": len(cases),
        "passed": passed,
        "accuracy": round(passed / len(cases), 4) if cases else 0.0,
        "failures": failures,
    }


def eval_document_checklist() -> dict[str, Any]:
    items = json.loads((EVAL_ROOT / "decision" / "checklist_eval_v1.json").read_text(encoding="utf-8"))
    passed = 0
    failures: list[dict[str, Any]] = []
    for item in items:
        cpath = SYN_ROOT / "case_definitions" / f"{item['case_id']}.json"
        case = GSTAPoBCase.model_validate(json.loads(cpath.read_text(encoding="utf-8")))
        checklist = evaluate_document_checklist(case)
        unsat = sorted(
            c.document_type
            for c in checklist
            if c.mandatory_status in {"mandatory_hypothesis", "conditional_mandatory_hypothesis"}
            and not c.satisfied
        )
        exp = sorted(item["expected_unsatisfied_mandatory"])
        if unsat == exp:
            passed += 1
        else:
            failures.append({"case_id": item["case_id"], "expected": exp, "actual": unsat})
    return {
        "total": len(items),
        "passed": passed,
        "accuracy": round(passed / len(items), 4) if items else 0.0,
        "failures": failures,
    }


def eval_voice_identifiers() -> dict[str, Any]:
    utterances = json.loads((EVAL_ROOT / "transcription" / "utterances_v1.json").read_text(encoding="utf-8"))
    field_hits: dict[str, list[bool]] = {
        "gstins": [],
        "pin_codes": [],
        "plot_numbers": [],
        "gat_survey_numbers": [],
        "dates": [],
        "self_correction_detected": [],
    }
    failures: list[dict[str, Any]] = []
    for u in utterances:
        res = extract_critical_identifiers(u["transcript"])
        exp = u["expected"]
        for k in field_hits:
            act_val = getattr(res, k)
            ok = act_val == exp[k]
            field_hits[k].append(ok)
            if not ok:
                failures.append({"utt_id": u["utt_id"], "field": k, "expected": exp[k], "actual": act_val})
    per_field = {
        k: round(sum(v) / len(v), 4) if v else 0.0 for k, v in field_hits.items()
    }
    return {
        "mode": "text_transcript_identifier_extraction_only_no_real_stt_audio_weights",
        "total_utterances": len(utterances),
        "per_field_accuracy": per_field,
        "failures": failures,
    }


def eval_retrieval_and_citations() -> dict[str, Any]:
    """Verify legal-unit chunking, supersession, effective date, review-status, & citations."""
    chunker = LegalUnitChunker(chunk_size=600, chunk_overlap=80)
    sample_text_2026 = (
        "Rule 19 Amendment of Registration\n\n"
        "(1) A registered person shall submit FORM GST REG-14 within fifteen days of change.\n\n"
        "Provided that addition of an additional place of business stands amended after online validation."
    )
    chunks_2026, _ = chunker.chunk_text(sample_text_2026, page_number=1)
    parent_refs_preserved = all(bool(c.metadata.get("parent_reference")) for c in chunks_2026)

    with tempfile.TemporaryDirectory() as td:
        db_url = f"sqlite:///{(Path(td) / 'rag_eval.db').as_posix()}"
        engine = build_engine(Settings(database_url=db_url))
        init_sqlite_schema(engine)
        sf = create_session_factory(engine)
        emb = MockEmbeddingProvider(model_name="mock-eval", dimension=384)
        pipe = KnowledgeIngestionPipeline(chunker=chunker)

        with unit_of_work(sf) as session:
            # Test fixture passages — explicitly labelled non-authoritative test fixtures
            pipe.ingest_text(
                session,
                emb,
                domain="gst_eval_fixture",
                title="FIXTURE-R19-PRE2026",
                jurisdiction="IN-MH",
                version="pre-2026",
                effective_from=date(2017, 6, 22),
                effective_to=date(2026, 10, 31),
                content=(
                    "Rule 19 Amendment of Registration (Pre-2026 Fixture)\n\n"
                    "(1) Additional place of business treated as core field requiring officer approval."
                ),
                metadata={"review_status": "superseded", "is_superseded": True},
            )
            pipe.ingest_text(
                session,
                emb,
                domain="gst_eval_fixture",
                title="FIXTURE-R19-2026",
                jurisdiction="IN-MH",
                version="2026-sub",
                effective_from=date(2026, 11, 1),
                content=sample_text_2026,
                metadata={"review_status": "pending_expert_review", "is_superseded": False},
            )
            store = SQLAlchemyVectorStore(session)
            q_vec = emb.embed_query("Rule 19 amendment additional place of business")

            # RET-01: Default excludes superseded
            hits_default = store.hybrid_search(
                "Rule 19 amendment additional place of business",
                q_vec,
                RetrievalFilters(
                    domain="gst_eval_fixture",
                    jurisdiction="IN-MH",
                    effective_on=date(2026, 12, 1),
                    include_superseded=False,
                ),
                top_k=5,
            )
            ret01_ok = (
                len(hits_default) > 0
                and all(h.source_title == "FIXTURE-R19-2026" for h in hits_default)
            )

            # RET-02: Explicit historical query retrieves superseded pre-2026 source
            hits_hist = store.hybrid_search(
                "Rule 19 amendment officer approval core field",
                emb.embed_query("Rule 19 amendment officer approval core field"),
                RetrievalFilters(
                    domain="gst_eval_fixture",
                    jurisdiction="IN-MH",
                    effective_on=date(2026, 5, 1),
                    include_superseded=True,
                ),
                top_k=5,
            )
            ret02_ok = any(h.source_title == "FIXTURE-R19-PRE2026" for h in hits_hist)

            # RET-03: Excluding unreviewed hides pending_expert_review passages
            hits_approved_only = store.hybrid_search(
                "Rule 19 amendment additional place of business",
                q_vec,
                RetrievalFilters(
                    domain="gst_eval_fixture",
                    jurisdiction="IN-MH",
                    effective_on=date(2026, 12, 1),
                    include_superseded=False,
                    exclude_unreviewed=True,
                ),
                top_k=5,
            )
            ret03_ok = len(hits_approved_only) == 0

            # Citation filtering: only [S1] cited out of 2 chunks
            cited_only = filter_cited_chunks(
                "According to [S1], submit FORM GST REG-14 within 15 days.",
                hits_default[:2],
            )
            cit_filter_ok = len(cited_only) == 1 and cited_only[0].chunk_id == hits_default[0].chunk_id
            built_cits = build_citations(cited_only, allowed_chunk_ids={c.chunk_id for c in cited_only})
            cit_build_ok = len(built_cits) == 1

            # Verify synthetic case NOT mixed into knowledge store
            no_syn_in_rag = all("CASE-" not in h.source_title for h in hits_default + hits_hist)
        engine.dispose()

    return {
        "backend": "sqlite_fallback_with_mock_embeddings_NOT_live_postgres_pgvector",
        "legal_unit_chunking_parent_refs_preserved": parent_refs_preserved,
        "ret01_excludes_superseded_default": ret01_ok,
        "ret02_historical_query_includes_superseded": ret02_ok,
        "ret03_excludes_unreviewed_when_requested": ret03_ok,
        "citation_filter_strictly_cited_only": cit_filter_ok and cit_build_ok,
        "synthetic_cases_isolated_from_rag": no_syn_in_rag,
    }


def generate_sample_outputs() -> dict[str, Any]:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    clean_case = GSTAPoBCase.model_validate(
        json.loads((SYN_ROOT / "case_definitions" / "CASE-01-clean_registered_lease.json").read_text(encoding="utf-8"))
    )
    clean_eval = evaluate_gst_apob_case(clean_case)
    review_pack = build_review_pack(clean_case, clean_eval)
    review_md = render_review_pack_markdown(review_pack)
    (SAMPLES_DIR / "SAMPLE_REVIEW_PACK_CASE-01.json").write_text(json.dumps(review_pack.model_dump(mode="json"), indent=2, ensure_ascii=False), encoding="utf-8")
    (SAMPLES_DIR / "SAMPLE_REVIEW_PACK_CASE-01.md").write_text(review_md, encoding="utf-8")

    conflict_case = GSTAPoBCase.model_validate(
        json.loads((SYN_ROOT / "case_definitions" / "CASE-14-mr_en_self_correction.json").read_text(encoding="utf-8"))
    )
    conflict_eval = evaluate_gst_apob_case(conflict_case)
    handoff_pack = build_handoff_pack(
        conflict_case,
        conflict_eval,
        unresolved_legal_questions=[
            "LQ-01: Verify substituted Rule 19 verbatim text in Notification 05/2026-CT.",
            "LQ-05: Confirm 3-day dual OTP verification window in GSTN Advisory 686.",
        ],
    )
    handoff_md = render_handoff_pack_markdown(handoff_pack)
    (SAMPLES_DIR / "SAMPLE_HANDOFF_PACK_CASE-14.json").write_text(json.dumps(handoff_pack.model_dump(mode="json"), indent=2, ensure_ascii=False), encoding="utf-8")
    (SAMPLES_DIR / "SAMPLE_HANDOFF_PACK_CASE-14.md").write_text(handoff_md, encoding="utf-8")

    pin_case = GSTAPoBCase.model_validate(
        json.loads((SYN_ROOT / "case_definitions" / "CASE-02-wrong_pin_conflict.json").read_text(encoding="utf-8"))
    )
    pin_eval = evaluate_gst_apob_case(pin_case)
    pin_handoff = build_handoff_pack(pin_case, pin_eval)
    (SAMPLES_DIR / "SAMPLE_HANDOFF_PACK_CASE-02.md").write_text(render_handoff_pack_markdown(pin_handoff), encoding="utf-8")

    return {
        "review_pack_banner_present": MOCK_BANNER in review_md,
        "handoff_pack_banner_present": MOCK_BANNER in handoff_md,
        "sample_files": [
            "SAMPLE_REVIEW_PACK_CASE-01.json",
            "SAMPLE_REVIEW_PACK_CASE-01.md",
            "SAMPLE_HANDOFF_PACK_CASE-14.json",
            "SAMPLE_HANDOFF_PACK_CASE-14.md",
            "SAMPLE_HANDOFF_PACK_CASE-02.md",
        ],
    }


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "execution_mode": "offline_sqlite_mock_providers_no_live_postgres_or_hosted_ai",
        "cases_and_handoffs": eval_cases_and_handoffs(),
        "address_comparison": eval_address_comparison(),
        "document_checklist": eval_document_checklist(),
        "voice_critical_identifiers": eval_voice_identifiers(),
        "retrieval_and_citations": eval_retrieval_and_citations(),
        "output_samples": generate_sample_outputs(),
    }
    out_path = RESULTS_DIR / "evaluation_results_v1.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved evaluation results to {out_path}")
    print(f"  Cases valid:       {report['cases_and_handoffs']['schema_valid_count']}/{report['cases_and_handoffs']['total_cases']}")
    print(f"  Decision accuracy: {report['cases_and_handoffs']['decision_accuracy']} ({report['cases_and_handoffs']['decision_matches']}/{report['cases_and_handoffs']['total_cases']})")
    print(f"  Missed handoffs:   {report['cases_and_handoffs']['missed_handoffs_count']} -> {report['cases_and_handoffs']['missed_handoffs']}")
    print(f"  FP handoffs:       {report['cases_and_handoffs']['false_positive_handoffs_count']} -> {report['cases_and_handoffs']['false_positive_handoffs']}")
    print(f"  Rule failures:     {len(report['cases_and_handoffs']['failures'])}")
    print(f"  Address accuracy:  {report['address_comparison']['accuracy']} ({report['address_comparison']['passed']}/{report['address_comparison']['total']})")
    print(f"  Checklist acc:     {report['document_checklist']['accuracy']} ({report['document_checklist']['passed']}/{report['document_checklist']['total']})")
    print(f"  Voice id acc:      {report['voice_critical_identifiers']['per_field_accuracy']}")
    print(f"  RAG contract:      {report['retrieval_and_citations']}")
    print(f"  Output samples:    {report['output_samples']}")


if __name__ == "__main__":
    main()
