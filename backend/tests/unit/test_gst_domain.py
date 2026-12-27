"""Comprehensive unit & integration tests for the GST Maharashtra APoB domain pack."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.core.interfaces import RetrievalFilters
from app.domain_registry import DomainPackRegistry
from app.infrastructure.database import (
    Case,
    GeneratedArtifact,
    Organization,
    SQLAlchemyVectorStore,
    build_engine,
    create_session_factory,
    init_sqlite_schema,
    unit_of_work,
)
from app.infrastructure.providers import MockEmbeddingProvider
from app.rag.chunking import LegalUnitChunker
from app.rag.citations import filter_cited_chunks
from app.rag.ingestion import KnowledgeIngestionPipeline
from domain_packs.gst import GSTDomainPack
from domain_packs.gst.address import FieldMatchStatus, compare_addresses
from domain_packs.gst.document_requirements import evaluate_document_checklist
from domain_packs.gst.outputs import (
    MOCK_BANNER,
    build_handoff_pack,
    build_review_pack,
    persist_output_artifact,
    render_handoff_pack_markdown,
    render_review_pack_markdown,
)
from domain_packs.gst.rules import RuleOutcome, evaluate_gst_apob_case
from domain_packs.gst.schemas import GSTAddress, GSTAPoBCase
from domain_packs.gst.voice import extract_critical_identifiers

REPO_ROOT = Path(__file__).resolve().parents[3]
SYN_CASES_DIR = REPO_ROOT / "data" / "gst" / "synthetic_cases" / "case_definitions"
SYN_EXPECTED_DIR = REPO_ROOT / "data" / "gst" / "synthetic_cases" / "expected_outputs"


@pytest.mark.unit
def test_schema_validation_rejects_bad_pin_and_gstin_length() -> None:
    with pytest.raises(ValidationError):
        GSTAddress(pin_code="41050")  # must be 6 digits
    with pytest.raises(ValidationError):
        GSTAPoBCase.model_validate({"case_id": "X", "registration": {"gstin": "27SHORT"}})


@pytest.mark.unit
def test_address_comparison_marathi_aliases_and_protected_identifiers() -> None:
    left = GSTAddress(
        building_or_plot="Plot 12",
        survey_gat_number="Gat 45/2",
        street="MIDC Road",
        locality="Chakan",
        taluka="Khed",
        district="Pune",
        state="Maharashtra",
        pin_code="410501",
    )
    right_mr = GSTAddress(
        building_or_plot="Plot No. 12",
        survey_gat_number="45/2",
        street="एमआयडीसी रस्ता",
        locality="चाकण",
        taluka="खेड",
        district="पुणे",
        state="महाराष्ट्र",
        pin_code="410501",
    )
    rep_ok = compare_addresses(left, right_mr)
    assert rep_ok.overall_status == "spelling_variant"
    assert rep_ok.recommended_action == "pass"

    # Protected identifier (PIN) difference MUST conflict, never auto-correct
    rep_pin = compare_addresses(left, left.model_copy(update={"pin_code": "410502"}))
    assert rep_pin.overall_status == "conflict"
    assert rep_pin.recommended_action == "handoff"
    pin_field = next(f for f in rep_pin.fields if f.field_name == "pin_code")
    assert pin_field.status == FieldMatchStatus.CONFLICT

    # Unmapped different localities MUST conflict
    rep_loc = compare_addresses(left, left.model_copy(update={"locality": "Bhosari"}))
    assert rep_loc.overall_status == "conflict"


@pytest.mark.unit
def test_all_30_synthetic_cases_match_expected_decisions_with_zero_missed_handoffs() -> None:
    if not SYN_CASES_DIR.exists():
        pytest.skip("data/gst/synthetic_cases/ not present yet (add manually or run generate_synthetic_cases.py).")
    case_files = sorted(SYN_CASES_DIR.glob("*.json"))
    assert len(case_files) == 30
    missed_handoffs: list[str] = []
    mismatches: list[str] = []
    for cpath in case_files:
        case = GSTAPoBCase.model_validate(json.loads(cpath.read_text(encoding="utf-8")))
        expected = json.loads(
            (SYN_EXPECTED_DIR / f"{case.case_id}.expected.json").read_text(encoding="utf-8")
        )
        assert expected["expert_review_status"] == "pending_expert_review"
        assert case.is_synthetic_test_data is True

        summary = evaluate_gst_apob_case(case)
        if expected["expected_handoff"] and summary.overall_decision != RuleOutcome.HANDOFF:
            missed_handoffs.append(case.case_id)
        if summary.overall_decision.value != expected["expected_decision"]:
            mismatches.append(
                f"{case.case_id}: expected={expected['expected_decision']} actual={summary.overall_decision.value}"
            )
    assert missed_handoffs == [], f"Missed handoffs: {missed_handoffs}"
    assert mismatches == [], f"Decision mismatches: {mismatches}"


@pytest.mark.unit
def test_document_checklist_distinguishes_registered_unregistered_and_consent() -> None:
    if not SYN_CASES_DIR.exists():
        pytest.skip("data/gst/synthetic_cases/ not present yet (add manually or run generate_synthetic_cases.py).")
    c16 = GSTAPoBCase.model_validate(
        json.loads((SYN_CASES_DIR / "CASE-16-missing_consent_letter.json").read_text(encoding="utf-8"))
    )
    items16 = evaluate_document_checklist(c16)
    missing16 = {i.document_type for i in items16 if i.mandatory_status == "mandatory_hypothesis" and not i.satisfied}
    assert "consent_letter" in missing16

    c29 = GSTAPoBCase.model_validate(
        json.loads((SYN_CASES_DIR / "CASE-29-unregistered_lease_no_lessor_id.json").read_text(encoding="utf-8"))
    )
    items29 = evaluate_document_checklist(c29)
    missing29 = {
        i.document_type
        for i in items29
        if i.mandatory_status in {"mandatory_hypothesis", "conditional_mandatory_hypothesis"}
        and not i.satisfied
    }
    assert "lessor_id_proof" in missing29


@pytest.mark.unit
def test_voice_critical_identifier_extraction_and_self_correction() -> None:
    res = extract_critical_identifiers("PIN 410501 — नाही नाही, sorry, 410502 आहे. Plot 12.")
    assert res.pin_codes == ["410501", "410502"]
    assert res.plot_numbers == ["12"]
    assert res.self_correction_detected is True
    assert res.has_ambiguity is True
    assert res.confirmation_required is True
    assert "Is that correct?" in res.readback_prompt_en
    assert "बरोबर आहे का?" in res.readback_prompt_mr


@pytest.mark.unit
def test_legal_unit_chunker_preserves_parent_reference() -> None:
    chunker = LegalUnitChunker(chunk_size=500, chunk_overlap=50)
    text = (
        "Rule 19 Amendment of Registration\n\n"
        "(1) Submit FORM GST REG-14 within fifteen days.\n\n"
        "Provided that APoB additions stand amended after online validation."
    )
    chunks, _ = chunker.chunk_text(text, page_number=2)
    assert len(chunks) == 3
    assert chunks[1].metadata["unit_type"] == "sub_rule"
    assert chunks[1].metadata["parent_reference"] == "Rule 19 Amendment of Registration"
    assert chunks[2].metadata["unit_type"] == "proviso_or_explanation"


@pytest.mark.integration
def test_domain_registry_loads_gst_pack_and_persists_mock_artifacts(tmp_path: Path) -> None:
    reg = DomainPackRegistry(REPO_ROOT / "domain_packs")
    loaded = reg.discover_and_load(["gst"])
    assert loaded == ["gst"]
    pack = reg.get("gst")
    assert isinstance(pack, GSTDomainPack)
    assert pack.manifest.status == "active"
    assert "gst_review_pack" in {o.output_id for o in pack.manifest.outputs}

    if not SYN_CASES_DIR.exists():
        pytest.skip("data/gst/synthetic_cases/ not present yet; registry contract verified.")
    clean = GSTAPoBCase.model_validate(
        json.loads((SYN_CASES_DIR / "CASE-01-clean_registered_lease.json").read_text(encoding="utf-8"))
    )
    summary, review_pack = pack.generate_review_pack(clean)
    assert summary.overall_decision == RuleOutcome.PASS
    assert MOCK_BANNER in render_review_pack_markdown(review_pack)

    conflict = GSTAPoBCase.model_validate(
        json.loads((SYN_CASES_DIR / "CASE-14-mr_en_self_correction.json").read_text(encoding="utf-8"))
    )
    c_summary, handoff_pack = pack.generate_handoff_pack(conflict)
    assert c_summary.overall_decision == RuleOutcome.HANDOFF
    assert MOCK_BANNER in render_handoff_pack_markdown(handoff_pack)

    # Persist via Layer A GeneratedArtifact on SQLite
    engine = build_engine(Settings(database_url=f"sqlite:///{(tmp_path / 'gst.db').as_posix()}"))
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    with unit_of_work(sf) as session:
        org = Organization(name="Test Org", slug="test-org-gst")
        session.add(org)
        session.flush()
        case_row = Case(organization_id=org.id, domain="gst", title="APoB Case")
        session.add(case_row)
        session.flush()
        art = persist_output_artifact(session, organization_id=org.id, case_id=case_row.id, pack=review_pack)
        saved = session.get(GeneratedArtifact, art.id)
        assert saved is not None
        assert saved.artifact_type == "gst_review_pack"
        assert saved.content_json["banner"] == MOCK_BANNER
    engine.dispose()


@pytest.mark.integration
def test_rag_supersession_and_review_status_filtering_and_cited_only(tmp_path: Path) -> None:
    engine = build_engine(Settings(database_url=f"sqlite:///{(tmp_path / 'rag_gst.db').as_posix()}"))
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    emb = MockEmbeddingProvider(dimension=384)
    pipe = KnowledgeIngestionPipeline(chunker=LegalUnitChunker())
    with unit_of_work(sf) as session:
        pipe.ingest_text(
            session,
            emb,
            domain="gst",
            title="Old Rule 19",
            version="pre-2026",
            effective_from=date(2017, 7, 1),
            effective_to=date(2026, 10, 31),
            content="Rule 19 old text requiring officer approval for APoB.",
            metadata={"review_status": "superseded", "is_superseded": True},
        )
        pipe.ingest_text(
            session,
            emb,
            domain="gst",
            title="New Rule 19",
            version="2026",
            effective_from=date(2026, 11, 1),
            content="Rule 19 new text for APoB online validation.",
            metadata={"review_status": "pending_expert_review", "is_superseded": False},
        )
        store = SQLAlchemyVectorStore(session)
        qvec = emb.embed_query("Rule 19 APoB")
        cur = store.hybrid_search("Rule 19 APoB", qvec, RetrievalFilters(domain="gst"), top_k=5)
        assert [c.source_title for c in cur] == ["New Rule 19"]

        hist = store.hybrid_search(
            "Rule 19 APoB",
            qvec,
            RetrievalFilters(domain="gst", include_superseded=True, effective_on=date(2026, 5, 1)),
            top_k=5,
        )
        assert [c.source_title for c in hist] == ["Old Rule 19"]

        approved_only = store.hybrid_search(
            "Rule 19 APoB",
            qvec,
            RetrievalFilters(domain="gst", exclude_unreviewed=True),
            top_k=5,
        )
        assert approved_only == []

        assert filter_cited_chunks("No markers here.", cur) == []
        assert len(filter_cited_chunks("Per [S1], online validation applies.", cur)) == 1
    engine.dispose()
