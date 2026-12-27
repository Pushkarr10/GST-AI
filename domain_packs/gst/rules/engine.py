"""Deterministic, LLM-free GST APoB rule engine.

Every rule:
- Evaluates pure structured data (`GSTAPoBCase`).
- Returns `pass`, `ask`, or `handoff`.
- Explicitly labels `rule_basis` and `review_status` so provisional legal
  assumptions are NEVER disguised as confirmed legal rules.
- Records triggering facts/evidence and follow-up questions.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from domain_packs.gst.address import (
    AddressComparisonReport,
    FieldMatchStatus,
    addresses_effectively_same,
    compare_addresses,
    load_address_aliases,
)
from domain_packs.gst.document_requirements import (
    DocumentChecklistItem,
    evaluate_document_checklist,
)
from domain_packs.gst.schemas import (
    GSTAPoBCase,
    PossessionType,
    RegistrationStatus,
    RegistrationType,
    ReviewStatus,
)

_NORM_NAME_RE = re.compile(r"[^a-z0-9\u0900-\u097f]+")
_LEGAL_SUFFIXES = frozenset(
    {"pvt", "private", "ltd", "limited", "llp", "co", "company", "shri", "smt", "mr", "mrs", "ms"}
)


class RuleOutcome(StrEnum):
    PASS = "pass"
    ASK = "ask"
    HANDOFF = "handoff"


class RuleBasis(StrEnum):
    CONFIRMED_LEGAL_REQUIREMENT = "confirmed_legal_requirement"
    PROVISIONAL_INTERPRETATION = "provisional_interpretation"
    ENGINEERING_SAFETY_RULE = "engineering_safety_rule"
    UNRESOLVED_LEGAL_QUESTION = "unresolved_legal_question"


class RuleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order: int
    rule_id: str
    name: str
    description: str
    rule_basis: RuleBasis
    input_fields: list[str]
    result: RuleOutcome
    reason: str
    evidence: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    source_references: list[str] = Field(default_factory=list)
    effective_from: str | None = None
    review_status: ReviewStatus = ReviewStatus.PENDING_EXPERT_REVIEW


class RuleEvaluationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    overall_decision: RuleOutcome
    applicable_pathway: str
    pathway_review_status: ReviewStatus
    rule_results: list[RuleResult] = Field(default_factory=list)
    handoff_reasons: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    triggering_rule_ids: list[str] = Field(default_factory=list)
    address_comparisons: list[AddressComparisonReport] = Field(default_factory=list)
    document_checklist: list[DocumentChecklistItem] = Field(default_factory=list)
    provisional_legal_warnings: list[str] = Field(default_factory=list)


def _normalize_person_name(name: str | None) -> str:
    if not name:
        return ""
    tokens = [t for t in _NORM_NAME_RE.split(name.strip().lower()) if t and t not in _LEGAL_SUFFIXES]
    return " ".join(tokens)


def _is_maharashtra_state(state: str | None) -> bool | None:
    if not state or not state.strip():
        return None
    alias_table = load_address_aliases()
    cleaned = state.strip().lower()
    canon = alias_table.state_map.get(cleaned, cleaned)
    return canon == "maharashtra"


def _evaluate_check_1_registration(case: GSTAPoBCase) -> list[RuleResult]:
    reg = case.registration
    out: list[RuleResult] = []

    # GST-REG-001: Active Regular Registration
    if reg.registration_status is None:
        out.append(
            RuleResult(
                order=10,
                rule_id="GST-REG-001",
                name="Active Regular Registration Check",
                description="Initial scope requires one active, regular GST registration.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.registration_status", "registration.registration_type"],
                result=RuleOutcome.ASK,
                reason="Registration status is missing; cannot verify active regular status.",
                follow_up_questions=[
                    "Please confirm whether the existing Maharashtra GST registration is currently Active (and provide the GST registration certificate REG-06)."
                ],
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    elif reg.registration_status != RegistrationStatus.ACTIVE:
        out.append(
            RuleResult(
                order=10,
                rule_id="GST-REG-001",
                name="Active Regular Registration Check",
                description="Initial scope requires one active, regular GST registration.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.registration_status"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"Existing GST registration status is '{reg.registration_status.value}', "
                    "not 'active'. Inactive/suspended/cancelled registrations are out of scope."
                ),
                evidence=[f"registration.registration_status={reg.registration_status.value}"],
                follow_up_questions=[
                    "Why is the registration not active, and is revocation/re-registration pending with a practitioner?"
                ],
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    elif reg.registration_type is None:
        out.append(
            RuleResult(
                order=10,
                rule_id="GST-REG-001",
                name="Active Regular Registration Check",
                description="Initial scope requires one active, regular GST registration.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.registration_type"],
                result=RuleOutcome.ASK,
                reason="Registration taxpayer type is missing.",
                follow_up_questions=[
                    "Please confirm whether your GST registration type is Regular taxpayer."
                ],
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    elif reg.registration_type != RegistrationType.REGULAR:
        out.append(
            RuleResult(
                order=10,
                rule_id="GST-REG-001",
                name="Active Regular Registration Check",
                description="Initial scope requires one active, regular GST registration.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.registration_type"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"Registration type '{reg.registration_type.value}' is outside the frozen "
                    "regular-taxpayer scope and requires human handoff."
                ),
                evidence=[f"registration.registration_type={reg.registration_type.value}"],
                source_references=["SRC-CGST-ACT-2017-S25", "SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=10,
                rule_id="GST-REG-001",
                name="Active Regular Registration Check",
                description="Initial scope requires one active, regular GST registration.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.registration_status", "registration.registration_type"],
                result=RuleOutcome.PASS,
                reason="Existing registration is Active and Regular.",
                evidence=[
                    "registration.registration_status=active",
                    "registration.registration_type=regular",
                ],
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-REG-002: Special Regimes (SEZ, Rule 14A, Rule 14B)
    special_hits: list[str] = []
    if reg.special_regime_flags:
        special_hits.extend(reg.special_regime_flags)
    if case.warehouse.is_inside_sez:
        special_hits.append("warehouse_inside_sez")
    if case.warehouse.is_eco_warehouse_interstate:
        special_hits.append("eco_warehouse_interstate_rule_14b_candidate")
    if reg.registration_type in {
        RegistrationType.SEZ_UNIT,
        RegistrationType.SEZ_DEVELOPER,
        RegistrationType.RULE_14A,
        RegistrationType.RULE_14B,
    }:
        special_hits.append(reg.registration_type.value)

    if special_hits:
        uniq = sorted(set(special_hits))
        out.append(
            RuleResult(
                order=20,
                rule_id="GST-REG-002",
                name="Special Regime / Excluded Category Check (SEZ, Rule 14A, Rule 14B)",
                description=(
                    "SEZ units/developers require separate registration (Section 25(1) second "
                    "proviso). Rule 14A and Rule 14B cases are excluded pending legal review."
                ),
                rule_basis=RuleBasis.CONFIRMED_LEGAL_REQUIREMENT,
                input_fields=[
                    "registration.special_regime_flags",
                    "warehouse.is_inside_sez",
                    "warehouse.is_eco_warehouse_interstate",
                ],
                result=RuleOutcome.HANDOFF,
                reason=f"Special/excluded regime detected: {', '.join(uniq)}.",
                evidence=[f"special_regime={flag}" for flag in uniq],
                follow_up_questions=[
                    "Does this business operate inside an SEZ, under Rule 14A (≤₹2.5L B2B), or through an ECO warehouse in another state (Rule 14B)?"
                ],
                source_references=[
                    "SRC-CGST-ACT-2017-S25",
                    "SRC-CBIC-NOTIF-18-2025-CT",
                    "SRC-CBIC-NOTIF-05-2026-CT",
                ],
                effective_from="2019-02-01",
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=20,
                rule_id="GST-REG-002",
                name="Special Regime / Excluded Category Check (SEZ, Rule 14A, Rule 14B)",
                description="No SEZ, Rule 14A, or Rule 14B indicators detected.",
                rule_basis=RuleBasis.CONFIRMED_LEGAL_REQUIREMENT,
                input_fields=[
                    "registration.special_regime_flags",
                    "warehouse.is_inside_sez",
                    "warehouse.is_eco_warehouse_interstate",
                ],
                result=RuleOutcome.PASS,
                reason="No SEZ, Rule 14A, or Rule 14B special-regime flags detected.",
                source_references=[
                    "SRC-CGST-ACT-2017-S25",
                    "SRC-CBIC-NOTIF-18-2025-CT",
                    "SRC-CBIC-NOTIF-05-2026-CT",
                ],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )

    # GST-REG-003: Single Warehouse & Pending Amendment Guard
    if case.warehouse.warehouse_count_requested > 1 or reg.pending_amendment_arn:
        reasons = []
        ev = []
        if case.warehouse.warehouse_count_requested > 1:
            reasons.append(
                f"requested {case.warehouse.warehouse_count_requested} warehouses (initial scope allows 1)"
            )
            ev.append(f"warehouse_count_requested={case.warehouse.warehouse_count_requested}")
        if reg.pending_amendment_arn:
            reasons.append("an existing amendment ARN is already pending on the GST portal")
            ev.append("registration.pending_amendment_arn=true")
        out.append(
            RuleResult(
                order=30,
                rule_id="GST-REG-003",
                name="Single-Warehouse Scope & Pending Amendment Guard",
                description="Initial workflow handles one warehouse at a time and no pending ARN.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.warehouse_count_requested", "registration.pending_amendment_arn"],
                result=RuleOutcome.HANDOFF,
                reason="; ".join(reasons).capitalize() + ".",
                evidence=ev,
                source_references=["SRC-GST-PORTAL-MAN-AMEND-CORE"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=30,
                rule_id="GST-REG-003",
                name="Single-Warehouse Scope & Pending Amendment Guard",
                description="Single proposed warehouse and no pending amendment ARN.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.warehouse_count_requested", "registration.pending_amendment_arn"],
                result=RuleOutcome.PASS,
                reason="One warehouse requested and no pending amendment ARN reported.",
                source_references=["SRC-GST-PORTAL-MAN-AMEND-CORE"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    return out


def _evaluate_check_2_state(case: GSTAPoBCase) -> list[RuleResult]:
    out: list[RuleResult] = []
    prefix = case.registration.gstin_state_prefix()
    if prefix is None:
        out.append(
            RuleResult(
                order=40,
                rule_id="GST-STA-001",
                name="Maharashtra GSTIN State Code Check (Prefix 27)",
                description="GSTIN must begin with Maharashtra state code '27'.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.gstin"],
                result=RuleOutcome.ASK,
                reason="GSTIN is missing; cannot verify Maharashtra state code '27'.",
                follow_up_questions=["Please provide the existing GSTIN (or upload REG-06 certificate)."],
                source_references=["SRC-CGST-ACT-2017-S25"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    elif prefix != "27":
        out.append(
            RuleResult(
                order=40,
                rule_id="GST-STA-001",
                name="Maharashtra GSTIN State Code Check (Prefix 27)",
                description="GSTIN must begin with Maharashtra state code '27'.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.gstin"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"GSTIN state prefix is '{prefix}', not Maharashtra ('27'). "
                    "Only Maharashtra registrations are in initial scope."
                ),
                evidence=[f"registration.gstin_prefix={prefix}"],
                source_references=["SRC-CGST-ACT-2017-S25"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=40,
                rule_id="GST-STA-001",
                name="Maharashtra GSTIN State Code Check (Prefix 27)",
                description="GSTIN begins with Maharashtra state code '27'.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["registration.gstin"],
                result=RuleOutcome.PASS,
                reason="GSTIN prefix is '27' (Maharashtra).",
                evidence=["registration.gstin_prefix=27"],
                source_references=["SRC-CGST-ACT-2017-S25"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-STA-002: Warehouse state MUST be independently verified (never inferred from PIN!)
    wh_state_mh = _is_maharashtra_state(case.warehouse.address.state)
    if wh_state_mh is None:
        out.append(
            RuleResult(
                order=50,
                rule_id="GST-STA-002",
                name="Warehouse State Verification (Never Infer from PIN Alone)",
                description=(
                    "Warehouse state must be explicitly established from state/district/document "
                    "evidence — PIN codes beginning with '4' cover multiple states (e.g. MH, GA, MP)."
                ),
                rule_basis=RuleBasis.CONFIRMED_LEGAL_REQUIREMENT,
                input_fields=["warehouse.address.state", "warehouse.address.district"],
                result=RuleOutcome.ASK,
                reason=(
                    "Warehouse state is missing. System refuses to infer Maharashtra from PIN code alone."
                ),
                evidence=[f"warehouse.address.pin_code={case.warehouse.address.pin_code or 'missing'}"],
                follow_up_questions=[
                    "Please confirm the State and District of the proposed warehouse from official address documents (PIN alone cannot establish the State)."
                ],
                source_references=["SRC-CGST-ACT-2017-S25", "SRC-CGST-ACT-2017-S2"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    elif wh_state_mh is False:
        out.append(
            RuleResult(
                order=50,
                rule_id="GST-STA-002",
                name="Warehouse State Verification (Never Infer from PIN Alone)",
                description="Interstate warehouse requires separate state GST registration, not APoB.",
                rule_basis=RuleBasis.CONFIRMED_LEGAL_REQUIREMENT,
                input_fields=["warehouse.address.state"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"Proposed warehouse state is '{case.warehouse.address.state}', outside Maharashtra. "
                    "An interstate warehouse cannot be added as an APoB under a Maharashtra GSTIN."
                ),
                evidence=[f"warehouse.address.state={case.warehouse.address.state}"],
                follow_up_questions=[
                    "Are you planning a fresh GST registration in that State (or evaluating Rule 14B if using an ECO warehouse)?"
                ],
                source_references=["SRC-CGST-ACT-2017-S25", "SRC-CGST-ACT-2017-S2"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=50,
                rule_id="GST-STA-002",
                name="Warehouse State Verification (Never Infer from PIN Alone)",
                description="Proposed warehouse is verified in Maharashtra.",
                rule_basis=RuleBasis.CONFIRMED_LEGAL_REQUIREMENT,
                input_fields=["warehouse.address.state", "warehouse.address.district"],
                result=RuleOutcome.PASS,
                reason=f"Warehouse state explicitly recorded as '{case.warehouse.address.state}' (Maharashtra).",
                evidence=[f"warehouse.address.state={case.warehouse.address.state}"],
                source_references=["SRC-CGST-ACT-2017-S25"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    return out


def _evaluate_check_3_location(case: GSTAPoBCase) -> list[RuleResult]:
    out: list[RuleResult] = []
    if case.warehouse.is_replacing_principal_place:
        out.append(
            RuleResult(
                order=60,
                rule_id="GST-LOC-001",
                name="Principal Place Replacement Exclusion",
                description=(
                    "Replacing the Principal Place of Business follows a different approval "
                    "pathway (proper officer scrutiny under Rule 19) than adding an APoB."
                ),
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["warehouse.is_replacing_principal_place"],
                result=RuleOutcome.HANDOFF,
                reason="Proposed warehouse is marked as replacing the Principal Place of Business (PPoB).",
                evidence=["warehouse.is_replacing_principal_place=true"],
                follow_up_questions=[
                    "Are you closing/shifting your existing Principal Place of Business, or keeping it active and only adding this warehouse?"
                ],
                source_references=["SRC-CBIC-NOTIF-05-2026-CT", "SRC-GSTN-ADV-686-2026"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=60,
                rule_id="GST-LOC-001",
                name="Principal Place Replacement Exclusion",
                description="Confirms proposed location is an Additional Place, not a PPoB replacement.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["warehouse.is_replacing_principal_place"],
                result=RuleOutcome.PASS,
                reason="Proposed location is an APoB addition, not a PPoB replacement.",
                source_references=["SRC-CBIC-NOTIF-05-2026-CT", "SRC-GSTN-ADV-686-2026"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )

    # GST-LOC-002: Duplicate of PPoB or existing APoB
    dup_match: str | None = None
    if case.registration.principal_address and addresses_effectively_same(
        case.warehouse.address, case.registration.principal_address
    ):
        dup_match = "existing Principal Place of Business"
    else:
        for idx, apob in enumerate(case.registration.existing_apobs, start=1):
            if addresses_effectively_same(case.warehouse.address, apob):
                dup_match = f"existing APoB #{idx}"
                break

    if dup_match:
        out.append(
            RuleResult(
                order=70,
                rule_id="GST-LOC-002",
                name="Duplicate Location Check (PPoB / Existing APoB)",
                description="Proposed warehouse must not already be registered as PPoB or an APoB.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=[
                    "warehouse.address",
                    "registration.principal_address",
                    "registration.existing_apobs",
                ],
                result=RuleOutcome.HANDOFF,
                reason=f"Proposed warehouse appears to match {dup_match}.",
                evidence=[f"duplicate_of={dup_match}"],
                follow_up_questions=[
                    "Is this a separate building/gala at the same industrial plot, or is it already listed on your GST certificate?"
                ],
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=70,
                rule_id="GST-LOC-002",
                name="Duplicate Location Check (PPoB / Existing APoB)",
                description="Proposed warehouse is distinct from existing registered places.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=[
                    "warehouse.address",
                    "registration.principal_address",
                    "registration.existing_apobs",
                ],
                result=RuleOutcome.PASS,
                reason="No duplicate match found with PPoB or existing APoBs.",
                source_references=["SRC-CGST-ACT-2017-S28"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    return out


def _evaluate_check_4_conflicts_and_address(
    case: GSTAPoBCase,
) -> tuple[list[RuleResult], list[AddressComparisonReport]]:
    out: list[RuleResult] = []
    comparisons: list[AddressComparisonReport] = []

    # GST-CON-001: Unresolved explicit fact conflicts
    unresolved = [c for c in case.conflicts if c.resolution_status != "resolved_by_human"]
    if unresolved:
        out.append(
            RuleResult(
                order=80,
                rule_id="GST-CON-001",
                name="Unresolved Spoken/Document Fact Conflicts",
                description="Unresolved contradictions between sources must never be silently merged.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["conflicts"],
                result=RuleOutcome.HANDOFF,
                reason=f"{len(unresolved)} unresolved fact conflict(s) detected: "
                + "; ".join(c.field_path for c in unresolved),
                evidence=[f"{c.conflict_id}: {c.summary}" for c in unresolved],
                follow_up_questions=[
                    f"Please clarify conflict '{c.field_path}': {c.summary}" for c in unresolved
                ],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=80,
                rule_id="GST-CON-001",
                name="Unresolved Spoken/Document Fact Conflicts",
                description="No unresolved explicit conflicts recorded.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["conflicts"],
                result=RuleOutcome.PASS,
                reason="Zero unresolved explicit fact conflicts.",
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-ADD-001: Warehouse address completeness
    addr = case.warehouse.address
    required_attrs = (
        ("building_or_plot", addr.building_or_plot),
        ("survey_gat_number", addr.survey_gat_number),
        ("street", addr.street),
        ("locality", addr.locality),
        ("taluka", addr.taluka),
        ("district", addr.district),
        ("state", addr.state),
        ("pin_code", addr.pin_code),
    )
    missing = [name for name, val in required_attrs if not val or not str(val).strip()]
    if missing:
        out.append(
            RuleResult(
                order=90,
                rule_id="GST-ADD-001",
                name="Warehouse Address Completeness",
                description="All required granular address fields must be present for APoB filing.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=[f"warehouse.address.{m}" for m in missing],
                result=RuleOutcome.ASK,
                reason=f"Missing required warehouse address field(s): {', '.join(missing)}.",
                evidence=[f"missing_field={m}" for m in missing],
                follow_up_questions=[
                    f"Please provide the missing warehouse address field: {m.replace('_', ' ')}."
                    for m in missing
                ],
                source_references=["SRC-GST-FORM-REG-14", "SRC-GST-PORTAL-FAQ-REG-AMEND"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=90,
                rule_id="GST-ADD-001",
                name="Warehouse Address Completeness",
                description="All granular warehouse address fields are populated.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.address"],
                result=RuleOutcome.PASS,
                reason="All required warehouse address fields are present.",
                source_references=["SRC-GST-FORM-REG-14"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-ADD-002: Cross-document address consistency
    alias_table = load_address_aliases()
    doc_conflicts: list[str] = []
    protected_conflicts: list[str] = []
    non_id_conflicts: list[str] = []
    doc_missing: list[str] = []
    variant_notes: list[str] = []

    for doc in case.premises.supporting_evidence:
        if doc.extracted_address is None:
            continue
        rep = compare_addresses(
            case.warehouse.address,
            doc.extracted_address,
            left_label="warehouse_input",
            right_label=f"{doc.document_id} ({doc.filename})",
            alias_table=alias_table,
        )
        comparisons.append(rep)
        if rep.conflicts:
            doc_conflicts.append(f"{doc.filename}: {', '.join(rep.conflicts)}")
            for f in rep.fields:
                if f.status == FieldMatchStatus.CONFLICT:
                    if f.is_protected_identifier:
                        protected_conflicts.append(
                            f"{f.field_name} ('{f.left_raw}' vs '{f.right_raw}' in {doc.filename})"
                        )
                    else:
                        non_id_conflicts.append(
                            f"{f.field_name} ('{f.left_raw}' vs '{f.right_raw}' in {doc.filename})"
                        )
        if rep.spelling_variants:
            variant_notes.append(f"{doc.filename}: {', '.join(rep.spelling_variants)}")
        if rep.missing_fields:
            doc_missing.append(f"{doc.filename}: {', '.join(rep.missing_fields)}")

    if protected_conflicts:
        out.append(
            RuleResult(
                order=100,
                rule_id="GST-ADD-002",
                name="Cross-Document Address Consistency",
                description="Protected identifier conflicts (plot/Gat/PIN) across evidence require handoff.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.address", "premises.supporting_evidence[].extracted_address"],
                result=RuleOutcome.HANDOFF,
                reason="Conflicting critical address identifiers across sources: "
                + "; ".join(protected_conflicts),
                evidence=doc_conflicts,
                follow_up_questions=[
                    f"Please verify which value is legally accurate for {pc}."
                    for pc in protected_conflicts
                ],
                source_references=["SRC-GST-FORM-REG-14"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    elif non_id_conflicts:
        out.append(
            RuleResult(
                order=100,
                rule_id="GST-ADD-002",
                name="Cross-Document Address Consistency",
                description="Non-identifier address differences require user clarification.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.address", "premises.supporting_evidence[].extracted_address"],
                result=RuleOutcome.ASK,
                reason="Unmapped address wording/locality differences found: "
                + "; ".join(non_id_conflicts),
                evidence=doc_conflicts,
                follow_up_questions=[
                    f"Please clarify the address difference: {nc}." for nc in non_id_conflicts
                ],
                source_references=["SRC-GST-FORM-REG-14"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        reason = "All document addresses align with the proposed warehouse address."
        if variant_notes:
            reason += f" Acceptable alias/spelling variants noted ({'; '.join(variant_notes)})."
        out.append(
            RuleResult(
                order=100,
                rule_id="GST-ADD-002",
                name="Cross-Document Address Consistency",
                description="Warehouse address checked field-by-field against supporting documents.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["warehouse.address", "premises.supporting_evidence[].extracted_address"],
                result=RuleOutcome.PASS,
                reason=reason,
                evidence=variant_notes or ["all_matched"],
                source_references=["SRC-GST-FORM-REG-14"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    return out, comparisons


def _evaluate_check_5_premises(
    case: GSTAPoBCase, checklist: list[DocumentChecklistItem]
) -> list[RuleResult]:
    out: list[RuleResult] = []
    prem = case.premises

    # GST-PRM-001: Possession type clarity & coworking
    if prem.possession_type in {PossessionType.UNCLEAR, PossessionType.SHARED}:
        out.append(
            RuleResult(
                order=110,
                rule_id="GST-PRM-001",
                name="Possession Type & Coworking Review",
                description="Possession arrangement must be clearly established.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.possession_type"],
                result=RuleOutcome.ASK,
                reason=(
                    f"Possession arrangement is '{prem.possession_type.value}'. Cannot finalize "
                    "supporting document requirements without clarifying legal occupancy."
                ),
                follow_up_questions=[
                    "Is the warehouse owned, under a registered lease, under an unregistered lease, used with owner's consent, or coworking/shared?"
                ],
                source_references=["SRC-GST-FORM-REG-01", "SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    elif prem.possession_type == PossessionType.COWORKING:
        out.append(
            RuleResult(
                order=110,
                rule_id="GST-PRM-001",
                name="Possession Type & Coworking Review",
                description="Coworking / multi-tier operator arrangements require expert scrutiny (LQ-10).",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.possession_type"],
                result=RuleOutcome.HANDOFF,
                reason="Coworking/sub-lease warehouse arrangement flagged for human review (LQ-10).",
                evidence=["premises.possession_type=coworking"],
                follow_up_questions=[
                    "Can the operator supply a complete NOC/ownership chain confirming manufacturing warehouse use?"
                ],
                source_references=["SRC-GST-PORTAL-FAQ-REG-AMEND"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=110,
                rule_id="GST-PRM-001",
                name="Possession Type & Coworking Review",
                description="Possession type is clearly identified.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.possession_type"],
                result=RuleOutcome.PASS,
                reason=f"Possession type clearly specified as '{prem.possession_type.value}'.",
                evidence=[f"premises.possession_type={prem.possession_type.value}"],
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )

    # GST-PRM-002: Lease validity window
    is_leased = prem.possession_type in {
        PossessionType.REGISTERED_LEASE,
        PossessionType.UNREGISTERED_LEASE,
    }
    if is_leased and prem.lease_end_date and prem.lease_end_date < case.as_of_date:
        out.append(
            RuleResult(
                order=120,
                rule_id="GST-PRM-002",
                name="Lease Validity Window Check (Expired / Future Start)",
                description="Expired lease cannot establish active lawful possession without renewal.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["premises.lease_end_date", "as_of_date"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"Lease expired on {prem.lease_end_date.isoformat()} "
                    f"(as-of review date: {case.as_of_date.isoformat()})."
                ),
                evidence=[
                    f"lease_end_date={prem.lease_end_date.isoformat()}",
                    f"as_of_date={case.as_of_date.isoformat()}",
                ],
                follow_up_questions=[
                    "Has the lease been renewed? If yes, please provide the renewed agreement."
                ],
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    elif is_leased and prem.lease_start_date and prem.lease_start_date > case.as_of_date:
        out.append(
            RuleResult(
                order=120,
                rule_id="GST-PRM-002",
                name="Lease Validity Window Check (Expired / Future Start)",
                description="Future-dated lease start requires clarifying actual filing date & use commencement.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.lease_start_date", "as_of_date"],
                result=RuleOutcome.ASK,
                reason=(
                    f"Lease starts in the future ({prem.lease_start_date.isoformat()}), after "
                    f"review date {case.as_of_date.isoformat()}. Confirm when actual occupancy/use begins."
                ),
                evidence=[f"lease_start_date={prem.lease_start_date.isoformat()}"],
                follow_up_questions=[
                    "Are goods already stored at the premises, or will occupancy start on the future lease start date?"
                ],
                source_references=["SRC-CBIC-NOTIF-05-2026-CT"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    elif is_leased and (prem.lease_start_date is None or prem.lease_end_date is None):
        out.append(
            RuleResult(
                order=120,
                rule_id="GST-PRM-002",
                name="Lease Validity Window Check (Expired / Future Start)",
                description="Lease start and end dates are needed to confirm active occupancy rights.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["premises.lease_start_date", "premises.lease_end_date"],
                result=RuleOutcome.ASK,
                reason="Lease start date or end date is missing.",
                follow_up_questions=["Please provide both the lease start date and lease end date."],
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=120,
                rule_id="GST-PRM-002",
                name="Lease Validity Window Check (Expired / Future Start)",
                description="Lease window is active (or premises are non-leased).",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["premises.lease_start_date", "premises.lease_end_date"],
                result=RuleOutcome.PASS,
                reason="Lease dates are valid/active as of review date (or premises not leased).",
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-PRM-003: Owner / lessor identity consistency
    # Ignore taxpayer registration certificates (`gst_certificate` / `form_gst_reg_06`),
    # which identify the applicant taxpayer rather than the warehouse landlord/owner.
    _non_premises_doc_types = {"gst_certificate", "form_gst_reg_06"}
    doc_owners: list[tuple[str, str]] = [
        (d.filename, d.extracted_owner_or_lessor_name)
        for d in prem.supporting_evidence
        if d.extracted_owner_or_lessor_name
        and d.document_type.lower() not in _non_premises_doc_types
    ]
    owner_mismatch_details: list[str] = []
    if prem.owner_name:
        expected_norm = _normalize_person_name(prem.owner_name)
        for fname, doc_owner in doc_owners:
            if _normalize_person_name(doc_owner) != expected_norm:
                owner_mismatch_details.append(
                    f"'{prem.owner_name}' (stated) vs '{doc_owner}' ({fname})"
                )
    elif len({_normalize_person_name(o) for _, o in doc_owners}) > 1:
        owner_mismatch_details.append(
            "Multiple differing owner names across documents: "
            + ", ".join(f"{o} ({fn})" for fn, o in doc_owners)
        )

    if owner_mismatch_details:
        out.append(
            RuleResult(
                order=130,
                rule_id="GST-PRM-003",
                name="Owner / Lessor Identity Consistency",
                description="Owner/lessor identity must be consistent across lease, consent, and utility/ownership proof.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["premises.owner_name", "premises.supporting_evidence[].extracted_owner_or_lessor_name"],
                result=RuleOutcome.HANDOFF,
                reason="Owner/lessor name mismatch detected: " + "; ".join(owner_mismatch_details),
                evidence=owner_mismatch_details,
                follow_up_questions=[
                    "Why does the owner/lessor name differ across documents (e.g., legal heir, property sale, pending utility name transfer)?"
                ],
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )
    else:
        out.append(
            RuleResult(
                order=130,
                rule_id="GST-PRM-003",
                name="Owner / Lessor Identity Consistency",
                description="Owner/lessor identity is consistent across available evidence.",
                rule_basis=RuleBasis.ENGINEERING_SAFETY_RULE,
                input_fields=["premises.owner_name"],
                result=RuleOutcome.PASS,
                reason="No owner/lessor name contradictions detected.",
                source_references=["SRC-CBIC-INSTR-03-2025-GST"],
                review_status=ReviewStatus.MACHINE_RESEARCHED,
            )
        )

    # GST-PRM-004: Supporting premises evidence presence
    missing_mandatory = [
        item
        for item in checklist
        if item.mandatory_status in {"mandatory_hypothesis", "conditional_mandatory_hypothesis"}
        and not item.satisfied
    ]
    if missing_mandatory:
        types = [m.document_type for m in missing_mandatory]
        out.append(
            RuleResult(
                order=140,
                rule_id="GST-PRM-004",
                name="Supporting Premises Evidence Presence",
                description="Checks required supporting documents against the provisional document matrix.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.supporting_evidence", "premises.possession_type"],
                result=RuleOutcome.ASK,
                reason=f"Missing provisional supporting document(s): {', '.join(types)}.",
                evidence=[f"missing_req={m.req_id} ({m.document_type})" for m in missing_mandatory],
                follow_up_questions=[
                    f"Please upload supporting document for '{m.document_type}' (provisional basis: {m.source_id})."
                    for m in missing_mandatory
                ],
                source_references=[
                    "SRC-CBIC-INSTR-03-2025-GST",
                    "SRC-GST-FORM-REG-01",
                    "SRC-GST-PORTAL-FAQ-REG-AMEND",
                ],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    else:
        out.append(
            RuleResult(
                order=140,
                rule_id="GST-PRM-004",
                name="Supporting Premises Evidence Presence",
                description="All applicable provisional supporting documents appear present.",
                rule_basis=RuleBasis.PROVISIONAL_INTERPRETATION,
                input_fields=["premises.supporting_evidence"],
                result=RuleOutcome.PASS,
                reason="Provisional document checklist requirements satisfied (subject to expert review of matrix).",
                source_references=["SRC-CBIC-INSTR-03-2025-GST", "SRC-GST-PORTAL-FAQ-REG-AMEND"],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        )
    return out


def _evaluate_check_6_timing(case: GSTAPoBCase) -> list[RuleResult]:
    wh = case.warehouse
    if wh.change_date_unclear or wh.date_of_starting_use is None:
        return [
            RuleResult(
                order=150,
                rule_id="GST-TIM-001",
                name="15-Day Amendment Timeline & Change Date Check",
                description=(
                    "Rule 19(1) specifies a 15-day window to file REG-14, but the exact legal "
                    "triggering event (execution vs lease start vs actual use) is pending expert review (LQ-03)."
                ),
                rule_basis=RuleBasis.UNRESOLVED_LEGAL_QUESTION,
                input_fields=["warehouse.date_of_starting_use", "warehouse.change_date_unclear"],
                result=RuleOutcome.ASK,
                reason="Date of starting use / occurrence of change is missing or unclear.",
                follow_up_questions=[
                    "Please confirm the exact date possession/storage commenced (and the lease execution date) so a practitioner can verify the 15-day timeline."
                ],
                source_references=[
                    "SRC-CBIC-NOTIF-05-2026-CT",
                    "SRC-CGST-RULES-2017-R19-PRE2026",
                ],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        ]

    elapsed_days = (case.as_of_date - wh.date_of_starting_use).days
    if elapsed_days > 15:
        return [
            RuleResult(
                order=150,
                rule_id="GST-TIM-001",
                name="15-Day Amendment Timeline & Change Date Check",
                description=(
                    "Apparent delay beyond 15 days triggers human review — it is NOT "
                    "automatically declared legally invalid (LQ-03, LQ-04)."
                ),
                rule_basis=RuleBasis.UNRESOLVED_LEGAL_QUESTION,
                input_fields=["warehouse.date_of_starting_use", "as_of_date"],
                result=RuleOutcome.HANDOFF,
                reason=(
                    f"{elapsed_days} days elapsed since stated starting-use date "
                    f"({wh.date_of_starting_use.isoformat()}). Exceeds 15-day Rule 19(1) window "
                    "(provisional check — pending expert review; NOT declared legally invalid)."
                ),
                evidence=[
                    f"date_of_starting_use={wh.date_of_starting_use.isoformat()}",
                    f"elapsed_days={elapsed_days}",
                ],
                follow_up_questions=[
                    "Has any GST return, e-way bill, or tax invoice already referenced this warehouse address? A practitioner must advise on delayed REG-14 filing."
                ],
                source_references=[
                    "SRC-CBIC-NOTIF-05-2026-CT",
                    "SRC-CGST-RULES-2017-R19-PRE2026",
                ],
                review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
            )
        ]

    return [
        RuleResult(
            order=150,
            rule_id="GST-TIM-001",
            name="15-Day Amendment Timeline & Change Date Check",
            description="Stated date of starting use is within the 15-day provisional window.",
            rule_basis=RuleBasis.UNRESOLVED_LEGAL_QUESTION,
            input_fields=["warehouse.date_of_starting_use", "as_of_date"],
            result=RuleOutcome.PASS,
            reason=(
                f"{max(elapsed_days, 0)} day(s) elapsed since stated starting-use date "
                f"({wh.date_of_starting_use.isoformat()}). Still subject to LQ-03 expert verification "
                "of the exact statutory triggering event."
            ),
            evidence=[f"elapsed_days={elapsed_days}"],
            source_references=["SRC-CBIC-NOTIF-05-2026-CT", "SRC-CGST-RULES-2017-R19-PRE2026"],
            review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
        )
    ]


def evaluate_gst_apob_case(case: GSTAPoBCase) -> RuleEvaluationSummary:
    """Run all ordered deterministic GST APoB rules against a structured case."""
    checklist = evaluate_document_checklist(case)
    results: list[RuleResult] = []
    results.extend(_evaluate_check_1_registration(case))
    results.extend(_evaluate_check_2_state(case))
    results.extend(_evaluate_check_3_location(case))
    addr_results, addr_comparisons = _evaluate_check_4_conflicts_and_address(case)
    results.extend(addr_results)
    results.extend(_evaluate_check_5_premises(case, checklist))
    results.extend(_evaluate_check_6_timing(case))
    results.sort(key=lambda r: r.order)

    handoff_rules = [r for r in results if r.result == RuleOutcome.HANDOFF]
    ask_rules = [r for r in results if r.result == RuleOutcome.ASK]

    if handoff_rules:
        overall = RuleOutcome.HANDOFF
        pathway = "HUMAN_HANDOFF_REQUIRED — Out-of-scope, conflicting, or legally sensitive case."
        triggering = [r.rule_id for r in handoff_rules]
    elif ask_rules:
        overall = RuleOutcome.ASK
        pathway = "CLARIFICATION_REQUIRED — Collect missing facts/documents before review pack."
        triggering = [r.rule_id for r in ask_rules]
    else:
        overall = RuleOutcome.PASS
        pathway = (
            "PROVISIONAL_APOB_AMENDMENT_FORM_GST_REG_14 (Same-state Maharashtra warehouse addition; "
            "post-Nov-2026 auto-amendment / 3-day OTP workflow pending primary Gazette verification)."
        )
        triggering = []

    open_questions: list[str] = []
    for r in results:
        for q in r.follow_up_questions:
            if q not in open_questions:
                open_questions.append(q)

    warnings = [
        "All legal rules referencing Notification No. 05/2026-CT, GSTN Advisory No. 686, and CBIC Instruction No. 03/2025-GST remain pending_expert_review until raw official PDFs are verified.",
        "MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION.",
    ]

    return RuleEvaluationSummary(
        case_id=case.case_id,
        overall_decision=overall,
        applicable_pathway=pathway,
        pathway_review_status=ReviewStatus.PENDING_EXPERT_REVIEW,
        rule_results=results,
        handoff_reasons=[f"{r.rule_id}: {r.reason}" for r in handoff_rules],
        open_questions=open_questions,
        triggering_rule_ids=triggering,
        address_comparisons=addr_comparisons,
        document_checklist=checklist,
        provisional_legal_warnings=warnings,
    )


def validate_gst_facts(facts: dict[str, Any]) -> list[str]:
    """DomainPack `ValidatorFn` adapter checking basic structural validity."""
    errors: list[str] = []
    turnover = facts.get("annual_turnover_inr")
    if turnover is not None and turnover < 0:
        errors.append("annual_turnover_inr cannot be negative")
    pin = facts.get("pin_code")
    if pin is not None and (not isinstance(pin, str) or not re.match(r"^\d{6}$", pin.strip())):
        errors.append("pin_code must be a 6-digit string")
    return errors
