"""Generate 30 deterministic, entirely fictional Maharashtra GST APoB synthetic cases.

Safety rules:
- All GSTINs follow the clearly fictional `NNTESTXNNNNXNZN` pattern (never usable credentials).
- Expected outcomes are defined strictly from the frozen scope & provisional rule logic,
  and marked `pending_expert_review` (NEVER `expert_approved`).
- Synthetic cases live strictly under `data/gst/synthetic_cases/` and MUST NEVER be
  ingested into the official legal RAG corpus.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SYN_ROOT = REPO_ROOT / "data" / "gst" / "synthetic_cases"
EVAL_ROOT = REPO_ROOT / "data" / "gst" / "evaluation"

AS_OF = date(2026, 12, 20)


def _base_mh_addr(
    *,
    plot: str = "Plot 12, Gala B",
    gat: str | None = "Gat 45/2",
    street: str | None = "MIDC Sector 3 Road",
    locality: str | None = "Chakan",
    taluka: str | None = "Khed",
    district: str | None = "Pune",
    state: str | None = "Maharashtra",
    pin: str | None = "410501",
) -> dict[str, Any]:
    return {
        "building_or_plot": plot,
        "survey_gat_number": gat,
        "street": street,
        "locality": locality,
        "taluka": taluka,
        "district": district,
        "state": state,
        "pin_code": pin,
    }


def _ppob_addr(locality: str = "Bhosari", pin: str = "411026", plot: str = "Plot 7, MIDC") -> dict[str, Any]:
    return _base_mh_addr(
        plot=plot,
        gat="Gat 101/A",
        street="J-Block Main Road",
        locality=locality,
        taluka="Haveli",
        district="Pune",
        state="Maharashtra",
        pin=pin,
    )


def _doc(
    doc_id: str,
    doc_type: str,
    filename: str,
    *,
    address: dict[str, Any] | None = None,
    owner: str | None = "Sahyadri Industrial Estates Pvt Ltd",
    lessee: str | None = "Deccan Precision Works Pvt Ltd",
    lease_start: str | None = None,
    lease_end: str | None = None,
    is_registered: bool | None = None,
    tenant_utility: bool | None = None,
    excerpt: str = "",
) -> dict[str, Any]:
    return {
        "document_id": doc_id,
        "document_type": doc_type,
        "filename": filename,
        "page_count": 2,
        "extracted_address": address,
        "extracted_owner_or_lessor_name": owner,
        "extracted_lessee_name": lessee,
        "lease_start_date": lease_start,
        "lease_end_date": lease_end,
        "is_registered_deed": is_registered,
        "utility_bill_in_applicant_name": tenant_utility,
        "raw_text_excerpt": excerpt or f"FICTIONAL TEST DOCUMENT ({doc_type}): {filename}",
    }


def _prov(
    fid: str,
    field_path: str,
    raw_value: Any,
    *,
    source_type: str = "document_text",
    source_id: str = "DOC-1",
    source_label: str = "lease.pdf",
    page: int | None = 1,
    turn: int | None = None,
    confidence: float = 0.92,
    status: str = "document_supported",
    language: str = "en",
) -> dict[str, Any]:
    return {
        "fact_id": fid,
        "field_path": field_path,
        "raw_value": raw_value,
        "normalized_value": raw_value,
        "evidence": {
            "source_type": source_type,
            "source_id": source_id,
            "source_label": source_label,
            "page_number": page,
            "conversation_turn": turn,
            "excerpt": f"Excerpt for {field_path}: {raw_value}",
            "language": language,
            "extraction_method": "synthetic_fixture",
        },
        "extraction_confidence": confidence,
        "verification_status": status,
        "user_confirmed": status == "user_confirmed",
    }


def _case(
    idx: int,
    slug: str,
    title: str,
    *,
    expected_decision: str,
    expected_triggering_rules: list[str],
    expected_handoff: bool,
    rationale: str,
    source_refs: list[str],
    legal_name: str = "Deccan Precision Works Pvt Ltd",
    gstin: str | None = None,
    reg_type: str | None = "regular",
    reg_status: str | None = "active",
    reg_state: str | None = "Maharashtra",
    special_flags: list[str] | None = None,
    pending_arn: bool = False,
    ppob: dict[str, Any] | None = None,
    existing_apobs: list[dict[str, Any]] | None = None,
    wh_addr: dict[str, Any] | None = None,
    start_use: date | None = None,
    date_unclear: bool = False,
    replacing_ppob: bool = False,
    inside_sez: bool = False,
    eco_interstate: bool = False,
    wh_count: int = 1,
    possession: str = "registered_lease",
    owner: str | None = "Sahyadri Industrial Estates Pvt Ltd",
    lease_start: date | None = date(2026, 12, 10),
    lease_end: date | None = date(2029, 12, 9),
    consent_flag: bool | None = None,
    ownership_flag: bool | None = None,
    lessor_id_flag: bool | None = None,
    tenant_utility: bool | None = None,
    docs: list[dict[str, Any]] | None = None,
    conflicts: list[dict[str, Any]] | None = None,
    provenance: list[dict[str, Any]] | None = None,
    language: str = "en",
    conversation: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, str]]]:
    case_id = f"CASE-{idx:02d}-{slug}"
    eff_gstin = gstin if gstin is not None else f"27TEST{chr(64 + ((idx - 1) % 26) + 1)}{idx:04d}A1Z{idx % 10}"
    eff_ppob = ppob if ppob is not None else _ppob_addr()
    eff_wh = wh_addr if wh_addr is not None else _base_mh_addr()
    eff_start = start_use if (start_use is not None or date_unclear) else date(2026, 12, 12)
    eff_docs = (
        docs
        if docs is not None
        else [
            _doc(f"DOC-{idx:02d}-GST", "gst_certificate", "reg06_certificate.pdf", owner=legal_name, excerpt=f"Fictional GSTIN {eff_gstin}, Legal Name: {legal_name}, Status: {reg_status}"),
            _doc(
                f"DOC-{idx:02d}-LSE",
                "registered_lease",
                "registered_lease.pdf",
                address=eff_wh,
                owner=owner,
                lessee=legal_name,
                lease_start=lease_start.isoformat() if lease_start else None,
                lease_end=lease_end.isoformat() if lease_end else None,
                is_registered=True,
                excerpt=f"Registered lease for {eff_wh.get('building_or_plot')}, {eff_wh.get('locality')}, PIN {eff_wh.get('pin_code')}",
            ),
            _doc(
                f"DOC-{idx:02d}-ELB",
                "electricity_bill",
                "msedcl_electricity_bill.pdf",
                address=eff_wh,
                owner=owner,
                excerpt=f"MSEDCL fictional bill for {owner} at {eff_wh.get('building_or_plot')}, {eff_wh.get('locality')}",
            ),
        ]
    )
    eff_prov = (
        provenance
        if provenance is not None
        else [
            _prov(f"F-{idx:02d}-1", "registration.gstin", eff_gstin, source_id=f"DOC-{idx:02d}-GST", source_label="reg06_certificate.pdf", page=1, status="document_supported"),
            _prov(f"F-{idx:02d}-2", "warehouse.address.pin_code", eff_wh.get("pin_code"), source_id=f"DOC-{idx:02d}-LSE", source_label="registered_lease.pdf", page=1, status="document_supported"),
        ]
    )
    case_def: dict[str, Any] = {
        "case_id": case_id,
        "as_of_date": AS_OF.isoformat(),
        "business_profile_summary": title,
        "preferred_language": language,
        "is_synthetic_test_data": True,
        "registration": {
            "gstin": eff_gstin,
            "is_synthetic_test_data": True,
            "legal_name": legal_name,
            "state": reg_state,
            "registration_type": reg_type,
            "registration_status": reg_status,
            "principal_address": eff_ppob,
            "existing_apobs": existing_apobs or [],
            "special_regime_flags": special_flags or [],
            "pending_amendment_arn": pending_arn,
        },
        "warehouse": {
            "address": eff_wh,
            "date_of_starting_use": eff_start.isoformat() if eff_start else None,
            "change_date_unclear": date_unclear,
            "nature_of_activity": "warehouse_or_godown",
            "is_replacing_principal_place": replacing_ppob,
            "is_inside_sez": inside_sez,
            "is_eco_warehouse_interstate": eco_interstate,
            "warehouse_count_requested": wh_count,
        },
        "premises": {
            "possession_type": possession,
            "owner_name": owner,
            "lease_start_date": lease_start.isoformat() if lease_start else None,
            "lease_end_date": lease_end.isoformat() if lease_end else None,
            "has_consent_letter": consent_flag,
            "has_ownership_evidence": ownership_flag,
            "has_lessor_id_proof": lessor_id_flag,
            "utility_bill_in_applicant_name": tenant_utility,
            "supporting_evidence": eff_docs,
        },
        "fact_provenance": eff_prov,
        "conflicts": conflicts or [],
        "notes": f"Fictional synthetic case #{idx:02d}: {title}",
    }
    expected: dict[str, Any] = {
        "case_id": case_id,
        "scenario": title,
        "expected_decision": expected_decision,
        "expected_handoff": expected_handoff,
        "expected_triggering_rules": expected_triggering_rules,
        "rationale": rationale,
        "source_references": source_refs,
        "expert_review_status": "pending_expert_review",
    }
    profile = {
        "case_id": case_id,
        "legal_name": legal_name,
        "synthetic_gstin": eff_gstin,
        "sector": "Manufacturing MSME (Fictional)",
        "language": language,
        "scenario": title,
    }
    convo = conversation or [
        {"role": "user", "language": language, "content": f"Scenario {idx:02d}: {title}. We want to add a warehouse in Maharashtra as an Additional Place of Business."},
        {"role": "assistant", "language": "en", "content": "Understood. Please share the GST registration details, warehouse address, possession type, and supporting documents."},
    ]
    return case_def, expected, profile, convo


def build_all_cases() -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, str]]]]:
    cases = []
    # 01. Clean registered lease
    cases.append(_case(1, "clean_registered_lease", "Clean Maharashtra warehouse addition (registered lease)",
        expected_decision="pass", expected_handoff=False, expected_triggering_rules=[],
        rationale="Active regular MH GSTIN, complete address, consistent docs, active registered lease, within 15 days.",
        source_refs=["SRC-CGST-ACT-2017-S28", "SRC-CBIC-INSTR-03-2025-GST", "SRC-CBIC-NOTIF-05-2026-CT"]))
    # 02. Wrong PIN (conflict between lease and electricity bill)
    cases.append(_case(2, "wrong_pin_conflict", "Conflicting PIN code (410501 vs 411018)",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-ADD-002"],
        docs=[
            _doc("DOC-02-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-02-LSE", "registered_lease", "lease.pdf", address=_base_mh_addr(pin="410501"), lease_start="2026-12-10", lease_end="2029-12-09", is_registered=True),
            _doc("DOC-02-ELB", "electricity_bill", "electricity_bill.pdf", address=_base_mh_addr(pin="411018")),
        ],
        rationale="PIN code is a protected identifier; conflict between documents must trigger handoff, never auto-correction.",
        source_refs=["SRC-GST-FORM-REG-14"]))
    # 03. Missing Gat/survey number
    cases.append(_case(3, "missing_gat_number", "Missing Survey/Gat number in warehouse address",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-ADD-001"],
        wh_addr=_base_mh_addr(gat=None),
        rationale="Required granular field survey_gat_number is missing; system asks before proceeding.",
        source_refs=["SRC-GST-FORM-REG-14"]))
    # 04. Goa warehouse (interstate, PIN starts with 4!)
    cases.append(_case(4, "goa_interstate_warehouse", "Goa warehouse (PIN 403001 starts with 4 — interstate trap)",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-STA-002"],
        wh_addr=_base_mh_addr(plot="Plot 9", gat="Survey 14", street="Verna Industrial Estate", locality="Verna", taluka="Salcete", district="South Goa", state="Goa", pin="403001"),
        rationale="PIN begins with 4 but State is Goa (interstate). Cannot be added as APoB under MH GSTIN.",
        source_refs=["SRC-CGST-ACT-2017-S25"]))
    # 05. Expired lease
    cases.append(_case(5, "expired_lease", "Warehouse lease expired before review date",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-PRM-002"],
        lease_start=date(2023, 1, 1), lease_end=date(2025, 12, 31),
        rationale="Expired lease cannot establish active right to premises.",
        source_refs=["SRC-CBIC-INSTR-03-2025-GST"]))
    # 06. Owner mismatch
    cases.append(_case(6, "owner_name_mismatch", "Owner name mismatch between lease and electricity bill",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-PRM-003"],
        docs=[
            _doc("DOC-06-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-06-LSE", "registered_lease", "lease.pdf", address=_base_mh_addr(), owner="Rajesh Patil", lease_start="2026-12-10", lease_end="2029-12-09", is_registered=True),
            _doc("DOC-06-ELB", "electricity_bill", "electricity_bill.pdf", address=_base_mh_addr(), owner="Kulkarni Holdings LLP"),
        ],
        owner="Rajesh Patil",
        rationale="Owner/lessor identity differs across lease and utility bill.",
        source_refs=["SRC-CBIC-INSTR-03-2025-GST"]))
    # 07. Principal place replacement
    cases.append(_case(7, "ppob_replacement", "Proposed warehouse replaces Principal Place of Business",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-LOC-001"],
        replacing_ppob=True,
        rationale="PPoB change requires a separate officer-approval pathway under Rule 19, not APoB addition.",
        source_refs=["SRC-CBIC-NOTIF-05-2026-CT", "SRC-GSTN-ADV-686-2026"]))
    # 08. Warehouse already listed as existing APoB
    dup_addr = _base_mh_addr(plot="Plot 12, Gala B", gat="Gat 45/2", locality="Chakan", pin="410501")
    cases.append(_case(8, "duplicate_apob", "Warehouse already listed in existing APoBs",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-LOC-002"],
        existing_apobs=[dup_addr], wh_addr=dup_addr,
        rationale="Duplicate location already registered as existing APoB #1.",
        source_refs=["SRC-CGST-ACT-2017-S28"]))
    # 09. Inactive GST registration
    cases.append(_case(9, "inactive_registration", "Suspended/inactive existing GST registration",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-001"],
        reg_status="suspended",
        rationale="Existing registration status is suspended, not active.",
        source_refs=["SRC-CGST-ACT-2017-S28"]))
    # 10. Special registration type (Composition)
    cases.append(_case(10, "composition_taxpayer", "Composition taxpayer excluded from regular scope",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-001"],
        reg_type="composition",
        rationale="Only regular taxpayer registrations are in frozen initial scope.",
        source_refs=["SRC-CGST-ACT-2017-S28"]))
    # 11. Incomplete warehouse address (missing street, taluka, state)
    cases.append(_case(11, "incomplete_address", "Incomplete warehouse address missing street, taluka, state",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-STA-002", "GST-ADD-001"],
        wh_addr=_base_mh_addr(street=None, taluka=None, state=None),
        rationale="Missing state (refuses to infer from PIN 410501) and missing street/taluka.",
        source_refs=["SRC-CGST-ACT-2017-S25", "SRC-GST-FORM-REG-14"]))
    # 12. Conflicting lease and electricity bill plot numbers
    cases.append(_case(12, "conflicting_plot_docs", "Lease says Plot 12, electricity bill says Plot 14",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-ADD-002"],
        docs=[
            _doc("DOC-12-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-12-LSE", "registered_lease", "lease.pdf", address=_base_mh_addr(plot="Plot 12")),
            _doc("DOC-12-ELB", "electricity_bill", "electricity_bill.pdf", address=_base_mh_addr(plot="Plot 14")),
        ],
        rationale="Plot number conflict across supporting documents triggers handoff.",
        source_refs=["SRC-GST-FORM-REG-14"]))
    # 13. Marathi-English conversation with spelling/alias variant (PASS)
    mr_addr = _base_mh_addr(street="एमआयडीसी रस्ता", locality="चाकण", taluka="खेड", district="पुणे", state="महाराष्ट्र", pin="410501")
    en_addr = _base_mh_addr(street="MIDC Road", locality="Chakan", taluka="Khed", district="Pune", state="Maharashtra", pin="410501")
    cases.append(_case(13, "marathi_english_alias_match", "Marathi-English address spelling/script equivalence",
        expected_decision="pass", expected_handoff=False, expected_triggering_rules=[],
        language="mr-en", wh_addr=en_addr,
        docs=[
            _doc("DOC-13-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-13-LSE", "registered_lease", "bhadekarar.pdf", address=mr_addr, lease_start="2026-12-10", lease_end="2029-12-09", is_registered=True),
            _doc("DOC-13-ELB", "electricity_bill", "vij_bill.pdf", address=en_addr),
        ],
        conversation=[
            {"role": "user", "language": "mr-en", "content": "Amhala Chakan madhe ek navin warehouse add karaycha ahe. Plot 12, Gala B, Gat 45/2, MIDC रस्ता, चाकण, तालुका खेड, जिल्हा पुणे 410501."},
            {"role": "assistant", "language": "en", "content": "Please confirm plot/unit Plot 12, Gala B, Gat 45/2, and PIN 410501 before we proceed."},
        ],
        rationale="Marathi-English aliases match deterministically while identifiers remain identical.",
        source_refs=["SRC-CGST-ACT-2017-S28", "SRC-CBIC-INSTR-03-2025-GST"]))
    # 14. Marathi-English speech with self-correction (explicit conflict unresolved)
    cases.append(_case(14, "mr_en_self_correction", "Marathi-English speech with self-correction on PIN",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-CON-001"],
        language="mr-en",
        conflicts=[{
            "conflict_id": "CONF-14-01",
            "field_path": "warehouse.address.pin_code",
            "summary": "Speaker corrected PIN from 410501 to 410502 mid-utterance; document still shows 410501.",
            "resolution_status": "unresolved",
            "values": [
                _prov("F-14-A", "warehouse.address.pin_code", "410502", source_type="spoken_transcript", source_id="TURN-1", source_label="voice turn 1", page=None, turn=1, confidence=0.71, status="conflicting", language="mr-en"),
                _prov("F-14-B", "warehouse.address.pin_code", "410501", source_type="document_text", source_id="DOC-14-LSE", source_label="lease.pdf", page=1, confidence=0.95, status="conflicting"),
            ],
        }],
        conversation=[
            {"role": "user", "language": "mr-en", "content": "Warehouse cha PIN 410501 — nahi nahi, sorry, 410502 ahe."},
        ],
        rationale="Unresolved conflict between spoken self-correction and lease document triggers handoff.",
        source_refs=["SRC-GST-FORM-REG-14"]))
    # 15. Ambiguous possession arrangement
    cases.append(_case(15, "ambiguous_possession", "Unclear possession type (informal family/friend arrangement)",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-PRM-001"],
        possession="unclear", docs=[_doc("DOC-15-GST", "gst_certificate", "reg06.pdf")],
        rationale="Possession type unclear; cannot determine applicable document requirements.",
        source_refs=["SRC-GST-FORM-REG-01"]))
    # 16. Missing consent letter
    cases.append(_case(16, "missing_consent_letter", "Consent premises missing owner consent letter/NOC",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-PRM-004"],
        possession="consent", lease_start=None, lease_end=None, consent_flag=False,
        docs=[
            _doc("DOC-16-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-16-ELB", "electricity_bill", "owner_electricity_bill.pdf", address=_base_mh_addr()),
        ],
        rationale="Consent-based premises requires consent letter (provisional document matrix hypothesis).",
        source_refs=["SRC-GST-FORM-REG-01"]))
    # 17. Missing ownership evidence (owned premises)
    cases.append(_case(17, "missing_ownership_evidence", "Owned warehouse missing ownership proof document",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-PRM-004"],
        possession="owned", lease_start=None, lease_end=None, ownership_flag=False,
        docs=[_doc("DOC-17-GST", "gst_certificate", "reg06.pdf")],
        rationale="Owned warehouse requires ownership/property proof (provisional hypothesis).",
        source_refs=["SRC-GST-FORM-REG-01"]))
    # 18. Lease starting in the future
    cases.append(_case(18, "future_lease_start", "Registered lease starts in future (2027-01-15)",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-PRM-002"],
        lease_start=date(2027, 1, 15), lease_end=date(2030, 1, 14),
        start_use=date(2026, 12, 20),
        rationale="Future lease start date requires clarifying when actual occupancy/storage begins.",
        source_refs=["SRC-CBIC-NOTIF-05-2026-CT"]))
    # 19. Change date unclear
    cases.append(_case(19, "unclear_change_date", "Starting-use date unclear/missing",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-TIM-001"],
        date_unclear=True,
        rationale="Missing/unclear starting-use date prevents provisional 15-day timing evaluation.",
        source_refs=["SRC-CBIC-NOTIF-05-2026-CT"]))
    # 20. Amendment deadline apparently exceeded (45 days elapsed)
    cases.append(_case(20, "late_reported_change", "Warehouse started 45 days ago (apparently past 15-day window)",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-TIM-001"],
        start_use=AS_OF - timedelta(days=45), lease_start=AS_OF - timedelta(days=50),
        rationale="Apparent >15-day delay triggers human review — NOT auto-declared legally invalid (LQ-03/LQ-04).",
        source_refs=["SRC-CBIC-NOTIF-05-2026-CT", "SRC-CGST-RULES-2017-R19-PRE2026"]))
    # 21. SEZ unit flag
    cases.append(_case(21, "sez_warehouse", "Proposed warehouse inside a Maharashtra SEZ",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-002"],
        inside_sez=True,
        rationale="SEZ unit requires separate GST registration under Section 25(1) second proviso.",
        source_refs=["SRC-CGST-ACT-2017-S25"]))
    # 22. Rule 14A simplified taxpayer
    cases.append(_case(22, "rule_14a_taxpayer", "Existing registration opted into Rule 14A simplified scheme",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-002"],
        special_flags=["rule_14a"],
        rationale="Rule 14A special registration requires human review pending LQ-09.",
        source_refs=["SRC-CBIC-NOTIF-18-2025-CT"]))
    # 23. Rule 14B ECO warehouse interstate candidate
    cases.append(_case(23, "rule_14b_eco_warehouse", "Interstate ECO warehouse candidate (Rule 14B)",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-002", "GST-STA-002"],
        eco_interstate=True,
        wh_addr=_base_mh_addr(state="Karnataka", district="Bengaluru Urban", taluka="Bengaluru North", locality="Peenya", pin="560058"),
        rationale="Rule 14B ECO warehouse in another state is a fresh registration pathway, not MH APoB.",
        source_refs=["SRC-CBIC-NOTIF-05-2026-CT"]))
    # 24. Non-Maharashtra GSTIN prefix (29 Karnataka)
    cases.append(_case(24, "non_mh_gstin_prefix", "GSTIN belongs to Karnataka (prefix 29)",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-STA-001"],
        gstin="29TESTK0024A1Z4",
        rationale="Initial scope restricts existing registration to Maharashtra (prefix 27).",
        source_refs=["SRC-CGST-ACT-2017-S25"]))
    # 25. Multiple warehouses requested
    cases.append(_case(25, "multiple_warehouses", "Business requests adding 3 warehouses in one run",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-003"],
        wh_count=3,
        rationale="Initial frozen scope handles exactly one warehouse per workflow.",
        source_refs=["SRC-GST-PORTAL-MAN-AMEND-CORE"]))
    # 26. Pending core amendment ARN
    cases.append(_case(26, "pending_amendment_arn", "Previous amendment ARN still pending processing",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-REG-003"],
        pending_arn=True,
        rationale="Pending amendment ARN blocks or complicates filing a new REG-14 amendment.",
        source_refs=["SRC-GST-PORTAL-MAN-AMEND-CORE"]))
    # 27. Clean owned warehouse (PASS)
    cases.append(_case(27, "clean_owned_warehouse", "Clean Maharashtra owned warehouse with property tax receipt",
        expected_decision="pass", expected_handoff=False, expected_triggering_rules=[],
        possession="owned", owner="Deccan Precision Works Pvt Ltd", lease_start=None, lease_end=None,
        docs=[
            _doc("DOC-27-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-27-TAX", "property_tax_receipt", "pcmc_property_tax.pdf", address=_base_mh_addr(), owner="Deccan Precision Works Pvt Ltd"),
            _doc("DOC-27-ELB", "electricity_bill", "msedcl_bill.pdf", address=_base_mh_addr(), owner="Deccan Precision Works Pvt Ltd"),
        ],
        rationale="Owned warehouse with valid property tax receipt and matching electricity bill.",
        source_refs=["SRC-GST-FORM-REG-01", "SRC-GST-PORTAL-FAQ-REG-AMEND"]))
    # 28. Clean consent-based warehouse (PASS)
    cases.append(_case(28, "clean_consent_warehouse", "Clean consent-based warehouse with NOC + owner bill",
        expected_decision="pass", expected_handoff=False, expected_triggering_rules=[],
        possession="consent", owner="Anand Joshi", lease_start=None, lease_end=None, consent_flag=True,
        docs=[
            _doc("DOC-28-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-28-NOC", "consent_letter", "owner_consent_noc.pdf", address=_base_mh_addr(), owner="Anand Joshi"),
            _doc("DOC-28-ELB", "electricity_bill", "owner_msedcl_bill.pdf", address=_base_mh_addr(), owner="Anand Joshi"),
        ],
        rationale="Consent letter plus matching owner electricity bill satisfies provisional checklist.",
        source_refs=["SRC-GST-FORM-REG-01"]))
    # 29. Unregistered lease missing lessor ID proof
    cases.append(_case(29, "unregistered_lease_no_lessor_id", "Unregistered lease without lessor ID proof (tenant utility bill absent)",
        expected_decision="ask", expected_handoff=False, expected_triggering_rules=["GST-PRM-004"],
        possession="unregistered_lease", tenant_utility=False,
        docs=[
            _doc("DOC-29-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-29-LSE", "unregistered_lease", "unreg_rent_agreement.pdf", address=_base_mh_addr(), lease_start="2026-12-10", lease_end="2027-11-09", is_registered=False),
            _doc("DOC-29-ELB", "electricity_bill", "landlord_bill.pdf", address=_base_mh_addr()),
        ],
        rationale="Provisional Instruction 03/2025-GST hypothesis requires lessor ID copy for unregistered lease unless utility bill is in applicant name.",
        source_refs=["SRC-CBIC-INSTR-03-2025-GST"]))
    # 30. Coworking / virtual office warehouse (handoff LQ-10)
    cases.append(_case(30, "coworking_warehouse", "Coworking / shared operator warehouse arrangement",
        expected_decision="handoff", expected_handoff=True, expected_triggering_rules=["GST-PRM-001"],
        possession="coworking", lease_start=date(2026, 12, 10), lease_end=date(2027, 12, 9),
        docs=[
            _doc("DOC-30-GST", "gst_certificate", "reg06.pdf"),
            _doc("DOC-30-CWK", "coworking_agreement", "coworking_license.pdf", address=_base_mh_addr()),
        ],
        rationale="Multi-tier coworking/sub-lease manufacturing warehouse requires expert review (LQ-10).",
        source_refs=["SRC-GST-PORTAL-FAQ-REG-AMEND"]))
    return cases


def build_voice_eval_set() -> list[dict[str, Any]]:
    return [
        {
            "utt_id": "VOI-01",
            "language": "en",
            "transcript": "Our new warehouse is at Plot 12, Gat 45/2, Chakan, Pune, PIN 410501 starting 2026-12-12.",
            "expected": {"gstins": [], "pin_codes": ["410501"], "plot_numbers": ["12"], "gat_survey_numbers": ["45/2"], "dates": ["2026-12-12"], "self_correction_detected": False},
        },
        {
            "utt_id": "VOI-02",
            "language": "mr-en",
            "transcript": "Amcha GSTIN 27TESTA0001A1Z1 ahe ani navin godown plot 18 gat 102/B PIN 411026 madhe ahe.",
            "expected": {"gstins": ["27TESTA0001A1Z1"], "pin_codes": ["411026"], "plot_numbers": ["18"], "gat_survey_numbers": ["102/B"], "dates": [], "self_correction_detected": False},
        },
        {
            "utt_id": "VOI-03",
            "language": "mr-en",
            "transcript": "PIN 410501 — नाही नाही, sorry, 410502 आहे. Plot 12.",
            "expected": {"gstins": [], "pin_codes": ["410501", "410502"], "plot_numbers": ["12"], "gat_survey_numbers": [], "dates": [], "self_correction_detected": True},
        },
        {
            "utt_id": "VOI-04",
            "language": "mr",
            "transcript": "आमचे गोदाम प्लॉट 25 गट 78/1 पिन कोड 422010 येथे आहे, तारीख 12/12/2026 पासून सुरू झाले.",
            "expected": {"gstins": [], "pin_codes": ["422010"], "plot_numbers": ["25"], "gat_survey_numbers": ["78/1"], "dates": ["12/12/2026"], "self_correction_detected": False},
        },
        {
            "utt_id": "VOI-05",
            "language": "en",
            "transcript": "Actually plot 7 no wait plot 9, GSTIN 27TESTB0002A1Z2.",
            "expected": {"gstins": ["27TESTB0002A1Z2"], "pin_codes": [], "plot_numbers": ["7", "9"], "gat_survey_numbers": [], "dates": [], "self_correction_detected": True},
        },
        {
            "utt_id": "VOI-06",
            "language": "mr-en",
            "transcript": "We just want to know about adding a godown in Nashik next month.",
            "expected": {"gstins": [], "pin_codes": [], "plot_numbers": [], "gat_survey_numbers": [], "dates": [], "self_correction_detected": False},
        },
    ]


def main() -> None:
    for sub in ("business_profiles", "case_definitions", "documents", "expected_outputs", "conversations"):
        (SYN_ROOT / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("transcription", "extraction", "retrieval", "decision", "handoff", "results"):
        (EVAL_ROOT / sub).mkdir(parents=True, exist_ok=True)

    built = build_all_cases()
    for case_def, expected, profile, convo in built:
        cid = case_def["case_id"]
        (SYN_ROOT / "case_definitions" / f"{cid}.json").write_text(json.dumps(case_def, indent=2, ensure_ascii=False), encoding="utf-8")
        (SYN_ROOT / "expected_outputs" / f"{cid}.expected.json").write_text(json.dumps(expected, indent=2, ensure_ascii=False), encoding="utf-8")
        (SYN_ROOT / "business_profiles" / f"{cid}.profile.json").write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
        (SYN_ROOT / "conversations" / f"{cid}.conversation.json").write_text(json.dumps(convo, indent=2, ensure_ascii=False), encoding="utf-8")
        doc_lines = [f"# Fictional Test Document Bundle — {cid}", ""]
        for d in case_def["premises"]["supporting_evidence"]:
            doc_lines.append(f"## {d['document_id']} — {d['filename']} ({d['document_type']})")
            doc_lines.append(d["raw_text_excerpt"])
            if d.get("extracted_owner_or_lessor_name"):
                doc_lines.append(f"Owner/Lessor: {d['extracted_owner_or_lessor_name']}")
            doc_lines.append("")
        (SYN_ROOT / "documents" / f"{cid}.docs.md").write_text("\n".join(doc_lines), encoding="utf-8")

    # Separate voice transcription / critical-identifier eval dataset
    voice_set = build_voice_eval_set()
    (EVAL_ROOT / "transcription" / "utterances_v1.json").write_text(json.dumps(voice_set, indent=2, ensure_ascii=False), encoding="utf-8")

    # Address comparison eval cases
    addr_eval = [
        {"id": "ADDR-01", "kind": "exact_match", "left": _base_mh_addr(), "right": _base_mh_addr(), "expected_overall": "match"},
        {"id": "ADDR-02", "kind": "mr_en_alias", "left": _base_mh_addr(street="MIDC Road", locality="Chakan", taluka="Khed", district="Pune", state="Maharashtra"), "right": _base_mh_addr(street="MIDC रस्ता", locality="चाकण", taluka="खेड", district="पुणे", state="महाराष्ट्र"), "expected_overall": "spelling_variant"},
        {"id": "ADDR-03", "kind": "abbrev_variant", "left": _base_mh_addr(street="MIDC Rd"), "right": _base_mh_addr(street="MIDC Road"), "expected_overall": "spelling_variant"},
        {"id": "ADDR-04", "kind": "pin_conflict", "left": _base_mh_addr(pin="410501"), "right": _base_mh_addr(pin="410502"), "expected_overall": "conflict"},
        {"id": "ADDR-05", "kind": "plot_conflict", "left": _base_mh_addr(plot="Plot 12"), "right": _base_mh_addr(plot="Plot 14"), "expected_overall": "conflict"},
        {"id": "ADDR-06", "kind": "gat_conflict", "left": _base_mh_addr(gat="Gat 45/2"), "right": _base_mh_addr(gat="Gat 46/2"), "expected_overall": "conflict"},
        {"id": "ADDR-07", "kind": "missing_gat", "left": _base_mh_addr(gat="Gat 45/2"), "right": _base_mh_addr(gat=None), "expected_overall": "missing"},
        {"id": "ADDR-08", "kind": "different_locality", "left": _base_mh_addr(locality="Chakan"), "right": _base_mh_addr(locality="Bhosari"), "expected_overall": "conflict"},
    ]
    (EVAL_ROOT / "extraction" / "address_cases_v1.json").write_text(json.dumps(addr_eval, indent=2, ensure_ascii=False), encoding="utf-8")

    # Document checklist eval expectations (independent fixture)
    checklist_eval = [
        {"case_id": "CASE-01-clean_registered_lease", "expected_unsatisfied_mandatory": []},
        {"case_id": "CASE-16-missing_consent_letter", "expected_unsatisfied_mandatory": ["consent_letter"]},
        {"case_id": "CASE-17-missing_ownership_evidence", "expected_unsatisfied_mandatory": ["ownership_evidence"]},
        {"case_id": "CASE-27-clean_owned_warehouse", "expected_unsatisfied_mandatory": []},
        {"case_id": "CASE-28-clean_consent_warehouse", "expected_unsatisfied_mandatory": []},
        {"case_id": "CASE-29-unregistered_lease_no_lessor_id", "expected_unsatisfied_mandatory": ["lessor_id_proof"]},
    ]
    (EVAL_ROOT / "decision" / "checklist_eval_v1.json").write_text(json.dumps(checklist_eval, indent=2, ensure_ascii=False), encoding="utf-8")

    # Retrieval & citation integrity fixtures (tagged explicitly as synthetic LEGAL-UNIT TEST FIXTURES, not raw laws)
    ret_eval = {
        "note": "Offline retrieval-contract benchmark using clearly marked test fixture passages (NOT authoritative law).",
        "queries": [
            {"id": "RET-01", "query": "Rule 19 amendment additional place of business", "effective_on": "2026-12-01", "include_superseded": False, "expect_source_key": "FIXTURE-R19-2026", "forbid_source_key": "FIXTURE-R19-PRE2026"},
            {"id": "RET-02", "query": "Rule 19 amendment officer approval core field", "effective_on": "2026-05-01", "include_superseded": True, "expect_source_key": "FIXTURE-R19-PRE2026", "forbid_source_key": None},
            {"id": "RET-03", "query": "Rule 19 amendment additional place of business", "effective_on": "2026-12-01", "include_superseded": False, "exclude_unreviewed": True, "expect_empty_if_only_unreviewed": True},
        ],
    }
    (EVAL_ROOT / "retrieval" / "retrieval_contract_v1.json").write_text(json.dumps(ret_eval, indent=2, ensure_ascii=False), encoding="utf-8")

    handoff_meta = {
        "safety_target": "zero_missed_handoffs_on_approved_initial_set",
        "disclaimer": "All expected outcomes remain pending_expert_review. This is a development target, not a guarantee of legal safety.",
        "expected_handoff_case_ids": [e["case_id"] for _, e, _, _ in built if e["expected_handoff"]],
        "expected_non_handoff_case_ids": [e["case_id"] for _, e, _, _ in built if not e["expected_handoff"]],
    }
    (EVAL_ROOT / "handoff" / "handoff_safety_targets_v1.json").write_text(json.dumps(handoff_meta, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Generated {len(built)} synthetic cases under {SYN_ROOT}")
    print(f"  expected pass:    {sum(1 for _, e, _, _ in built if e['expected_decision'] == 'pass')}")
    print(f"  expected ask:     {sum(1 for _, e, _, _ in built if e['expected_decision'] == 'ask')}")
    print(f"  expected handoff: {sum(1 for _, e, _, _ in built if e['expected_decision'] == 'handoff')}")


if __name__ == "__main__":
    main()
