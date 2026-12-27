"""Template-based GST Review Pack and Human Handoff Pack generators.

Strict safety guarantee:
- Every generated Review Pack, Handoff Pack, and mock amendment draft prominently
  includes: `MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`.
- Structure is strictly deterministic (Pydantic + Markdown templates), never invented
  freely by an LLM.
- Can optionally persist directly to Layer A `GeneratedArtifact`.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.schemas import CitationDTO
from app.infrastructure.database.models import GeneratedArtifact
from domain_packs.gst.rules import RuleEvaluationSummary, RuleOutcome
from domain_packs.gst.schemas import FactVerificationStatus, GSTAPoBCase

MOCK_BANNER = "MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION"
GENERATOR_VERSION = "1.0.0-gst-apob"


class ReviewPackOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    banner: str = MOCK_BANNER
    pack_type: str = "gst_review_pack"
    case_id: str
    generated_at: str
    generator_version: str = GENERATOR_VERSION
    overall_decision: str
    applicable_pathway: str
    pathway_review_status: str
    registration_facts: dict[str, Any]
    warehouse_facts: dict[str, Any]
    premises_details: dict[str, Any]
    confirmed_facts: list[dict[str, Any]] = Field(default_factory=list)
    unconfirmed_facts: list[dict[str, Any]] = Field(default_factory=list)
    address_comparisons: list[dict[str, Any]] = Field(default_factory=list)
    rule_results: list[dict[str, Any]] = Field(default_factory=list)
    document_checklist: list[dict[str, Any]] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    source_citations: list[dict[str, Any]] = Field(default_factory=list)
    mock_amendment_draft: dict[str, Any]
    human_review_warning: str


class HandoffPackOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    banner: str = MOCK_BANNER
    pack_type: str = "gst_human_handoff_pack"
    case_id: str
    generated_at: str
    generator_version: str = GENERATOR_VERSION
    business_and_registration_summary: dict[str, Any]
    confirmed_facts: list[dict[str, Any]] = Field(default_factory=list)
    unresolved_facts: list[dict[str, Any]] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    triggering_rule_ids: list[str] = Field(default_factory=list)
    handoff_reasons: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    unresolved_legal_questions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    recommended_human_action: str


def _split_provenance(
    case: GSTAPoBCase,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    confirmed: list[dict[str, Any]] = []
    unconfirmed: list[dict[str, Any]] = []
    for p in case.fact_provenance:
        entry = {
            "fact_id": p.fact_id,
            "field_path": p.field_path,
            "raw_value": p.raw_value,
            "source_type": p.evidence.source_type.value,
            "source_label": p.evidence.source_label,
            "page_number": p.evidence.page_number,
            "conversation_turn": p.evidence.conversation_turn,
            "confidence": p.extraction_confidence,
            "verification_status": p.verification_status.value,
        }
        if p.verification_status in {
            FactVerificationStatus.USER_CONFIRMED,
            FactVerificationStatus.DOCUMENT_SUPPORTED,
            FactVerificationStatus.REVIEWER_OVERRIDDEN,
        }:
            confirmed.append(entry)
        else:
            unconfirmed.append(entry)
    return confirmed, unconfirmed


def _format_citations(citations: list[CitationDTO] | None) -> list[dict[str, Any]]:
    if not citations:
        return []
    return [
        {
            "source_id": str(c.source_id),
            "source_title": c.source_title,
            "source_url": c.source_url,
            "page_number": c.page_number,
            "section": c.section,
            "version": c.version,
            "chunk_id": str(c.chunk_id),
            "excerpt": c.excerpt,
        }
        for c in citations
    ]


def build_review_pack(
    case: GSTAPoBCase,
    evaluation: RuleEvaluationSummary,
    *,
    citations: list[CitationDTO] | None = None,
) -> ReviewPackOutput:
    """Build a structured mock GST Review Pack (never submits or certifies)."""
    confirmed, unconfirmed = _split_provenance(case)
    missing_info = [
        q for r in evaluation.rule_results if r.result == RuleOutcome.ASK for q in r.follow_up_questions
    ]
    missing_docs = [
        item.document_type
        for item in evaluation.document_checklist
        if item.mandatory_status in {"mandatory_hypothesis", "conditional_mandatory_hypothesis"}
        and not item.satisfied
    ]
    for md in missing_docs:
        note = f"Missing provisional supporting document: {md}"
        if note not in missing_info:
            missing_info.append(note)

    mock_draft = {
        "banner": MOCK_BANNER,
        "form_reference": "FORM GST REG-14 (MOCK DRAFT ONLY)",
        "amendment_type": "Addition of Additional Place of Business (Same State — Maharashtra)",
        "gstin": case.registration.gstin,
        "legal_name": case.registration.legal_name,
        "proposed_apob_address": case.warehouse.address.model_dump(mode="json"),
        "formatted_address": case.warehouse.address.format_one_line(),
        "date_of_starting_use": (
            case.warehouse.date_of_starting_use.isoformat()
            if case.warehouse.date_of_starting_use
            else None
        ),
        "possession_type": case.premises.possession_type.value,
        "attachments_planned": [d.filename for d in case.premises.supporting_evidence],
        "arn": None,
        "otp_verification_status": "NOT_PERFORMED_MOCK_ONLY",
        "filing_status": MOCK_BANNER,
        "note": (
            "This mock draft is for internal preparation and practitioner review only. "
            "No GST Portal submission, OTP verification, or legal certification has occurred."
        ),
    }

    return ReviewPackOutput(
        case_id=case.case_id,
        generated_at=datetime.now(UTC).isoformat(),
        overall_decision=evaluation.overall_decision.value,
        applicable_pathway=evaluation.applicable_pathway,
        pathway_review_status=evaluation.pathway_review_status.value,
        registration_facts=case.registration.model_dump(mode="json"),
        warehouse_facts=case.warehouse.model_dump(mode="json"),
        premises_details=case.premises.model_dump(mode="json"),
        confirmed_facts=confirmed,
        unconfirmed_facts=unconfirmed,
        address_comparisons=[c.model_dump(mode="json") for c in evaluation.address_comparisons],
        rule_results=[r.model_dump(mode="json") for r in evaluation.rule_results],
        document_checklist=[d.model_dump(mode="json") for d in evaluation.document_checklist],
        missing_information=missing_info,
        source_citations=_format_citations(citations),
        mock_amendment_draft=mock_draft,
        human_review_warning=(
            f"{MOCK_BANNER}. Legal interpretations referencing Notification 05/2026-CT, "
            "GSTN Advisory 686, and CBIC Instruction 03/2025-GST remain pending_expert_review."
        ),
    )


def build_handoff_pack(
    case: GSTAPoBCase,
    evaluation: RuleEvaluationSummary,
    *,
    unresolved_legal_questions: list[str] | None = None,
) -> HandoffPackOutput:
    """Build a structured Human Handoff Pack for a qualified GST practitioner."""
    confirmed, unconfirmed = _split_provenance(case)
    conflict_entries: list[dict[str, Any]] = []
    for c in case.conflicts:
        conflict_entries.append(
            {
                "conflict_id": c.conflict_id,
                "field_path": c.field_path,
                "summary": c.summary,
                "resolution_status": c.resolution_status,
                "values": [
                    {
                        "raw_value": v.raw_value,
                        "source_type": v.evidence.source_type.value,
                        "source_label": v.evidence.source_label,
                        "page_number": v.evidence.page_number,
                        "conversation_turn": v.evidence.conversation_turn,
                    }
                    for v in c.values
                ],
            }
        )
    # Also surface protected/non-id address conflicts from address comparison reports
    for comp in evaluation.address_comparisons:
        for f in comp.fields:
            if f.status.value == "conflict":
                conflict_entries.append(
                    {
                        "conflict_id": f"ADDR-{comp.right_label}-{f.field_name}",
                        "field_path": f"warehouse.address.{f.field_name}",
                        "summary": f.reason,
                        "resolution_status": "unresolved",
                        "values": [
                            {"raw_value": f.left_raw, "source_label": comp.left_label},
                            {"raw_value": f.right_raw, "source_label": comp.right_label},
                        ],
                    }
                )

    missing_evidence = [
        f"{item.req_id}: {item.document_type} ({item.mandatory_status})"
        for item in evaluation.document_checklist
        if item.mandatory_status
        in {"mandatory_hypothesis", "conditional_mandatory_hypothesis", "unresolved"}
        and not item.satisfied
    ]

    lqs = unresolved_legal_questions or []
    if not lqs:
        for r in evaluation.rule_results:
            if r.rule_basis.value == "unresolved_legal_question" and r.result != RuleOutcome.PASS:
                lqs.append(f"{r.rule_id}: {r.description}")

    return HandoffPackOutput(
        case_id=case.case_id,
        generated_at=datetime.now(UTC).isoformat(),
        business_and_registration_summary={
            "legal_name": case.registration.legal_name,
            "gstin": case.registration.gstin,
            "state": case.registration.state,
            "registration_type": (
                case.registration.registration_type.value
                if case.registration.registration_type
                else None
            ),
            "registration_status": (
                case.registration.registration_status.value
                if case.registration.registration_status
                else None
            ),
            "business_profile_summary": case.business_profile_summary,
            "proposed_warehouse": case.warehouse.address.format_one_line(),
            "possession_type": case.premises.possession_type.value,
        },
        confirmed_facts=confirmed,
        unresolved_facts=unconfirmed,
        conflicts=conflict_entries,
        triggering_rule_ids=evaluation.triggering_rule_ids,
        handoff_reasons=evaluation.handoff_reasons,
        missing_evidence=missing_evidence,
        unresolved_legal_questions=lqs,
        open_questions=evaluation.open_questions,
        recommended_human_action=(
            "Qualified GST practitioner must review the triggering rule(s), verify original "
            "documents/sources, resolve all conflicting values, and confirm statutory filing "
            "pathway before any action on the GST Portal."
        ),
    )


def render_review_pack_markdown(pack: ReviewPackOutput) -> str:
    """Render a deterministic, human-readable Markdown GST Review Pack."""
    lines = [
        f"> **{pack.banner}**",
        "",
        f"# GST Review Pack — `{pack.case_id}`",
        "",
        f"- **Generated At**: `{pack.generated_at}`",
        f"- **Overall Decision**: `{pack.overall_decision.upper()}`",
        f"- **Applicable Pathway**: {pack.applicable_pathway}",
        f"- **Pathway Review Status**: `{pack.pathway_review_status}`",
        "",
        "## 1. Registration Facts",
        f"- **GSTIN**: `{pack.registration_facts.get('gstin')}` (Synthetic test data: `{pack.registration_facts.get('is_synthetic_test_data')}`)",
        f"- **Legal Name**: {pack.registration_facts.get('legal_name')}",
        f"- **State**: {pack.registration_facts.get('state')}",
        f"- **Type / Status**: `{pack.registration_facts.get('registration_type')}` / `{pack.registration_facts.get('registration_status')}`",
        "",
        "## 2. Proposed Warehouse & Premises",
        f"- **Formatted Address**: {pack.mock_amendment_draft.get('formatted_address')}",
        f"- **Starting Use Date**: `{pack.mock_amendment_draft.get('date_of_starting_use')}`",
        f"- **Possession Type**: `{pack.premises_details.get('possession_type')}`",
        f"- **Owner / Lessor**: {pack.premises_details.get('owner_name')}",
        f"- **Lease Window**: `{pack.premises_details.get('lease_start_date')}` to `{pack.premises_details.get('lease_end_date')}`",
        "",
        "## 3. Confirmed vs Unconfirmed Facts",
        f"- **Confirmed facts**: {len(pack.confirmed_facts)}",
        f"- **Unconfirmed facts**: {len(pack.unconfirmed_facts)}",
    ]
    for f in pack.unconfirmed_facts:
        lines.append(
            f"  - `{f['field_path']}` = `{f['raw_value']}` ({f['verification_status']}, source: `{f['source_label']}`)"
        )
    lines.extend(["", "## 4. Rule-by-Rule Evaluation", "", "| Rule ID | Result | Basis | Status | Reason |", "| --- | --- | --- | --- | --- |"])
    for r in pack.rule_results:
        lines.append(
            f"| `{r['rule_id']}` | `{r['result']}` | `{r['rule_basis']}` | `{r['review_status']}` | {r['reason']} |"
        )
    lines.extend(["", "## 5. Supporting Document Checklist", "", "| Req ID | Document | Category | Status | Satisfied | Source |", "| --- | --- | --- | --- | --- | --- |"])
    for d in pack.document_checklist:
        lines.append(
            f"| `{d['req_id']}` | `{d['document_type']}` | `{d['requirement_category']}` | `{d['mandatory_status']}` | `{d['satisfied']}` | `{d['source_id']}` |"
        )
    lines.extend(["", "## 6. Missing Information & Open Questions"])
    if pack.missing_information:
        for q in pack.missing_information:
            lines.append(f"- {q}")
    else:
        lines.append("- None identified.")
    lines.extend(["", "## 7. Verified Legal Citations"])
    if pack.source_citations:
        for c in pack.source_citations:
            lines.append(
                f"- **{c['source_title']}** (v{c['version']}, p.{c['page_number']}, `{c['section']}`): {c['excerpt']}"
            )
    else:
        lines.append("- No RAG chunks attached in this standalone run (see rule `source_references`).")
    lines.extend(
        [
            "",
            "## 8. Mock Amendment Draft",
            "",
            f"> **{pack.banner}**",
            "",
            "```json",
            json.dumps(pack.mock_amendment_draft, indent=2, ensure_ascii=False),
            "```",
            "",
            "## 9. Human Review Warning",
            pack.human_review_warning,
        ]
    )
    return "\n".join(lines) + "\n"


def render_handoff_pack_markdown(pack: HandoffPackOutput) -> str:
    """Render a deterministic, practitioner-ready Markdown Human Handoff Pack."""
    lines = [
        f"> **{pack.banner}**",
        "",
        f"# GST Human Handoff Pack — `{pack.case_id}`",
        "",
        f"- **Generated At**: `{pack.generated_at}`",
        f"- **Triggering Rule IDs**: {', '.join(f'`{r}`' for r in pack.triggering_rule_ids) or 'None'}",
        "",
        "## 1. Business & Registration Summary",
    ]
    for k, v in pack.business_and_registration_summary.items():
        lines.append(f"- **{k}**: {v}")
    lines.extend(["", "## 2. Handoff Reasons"])
    for reason in pack.handoff_reasons:
        lines.append(f"- {reason}")
    lines.extend(["", "## 3. Conflicts Identified"])
    if pack.conflicts:
        for c in pack.conflicts:
            lines.append(f"- **`{c['conflict_id']}`** (`{c['field_path']}`): {c['summary']}")
            for v in c["values"]:
                lines.append(
                    f"  - Value: `{v['raw_value']}` — Source: `{v.get('source_label')}` "
                    f"(page={v.get('page_number')}, turn={v.get('conversation_turn')})"
                )
    else:
        lines.append("- No conflicts recorded.")
    lines.extend(["", "## 4. Missing Evidence"])
    for m in pack.missing_evidence or ["None flagged."]:
        lines.append(f"- {m}")
    lines.extend(["", "## 5. Unresolved Legal Questions"])
    for lq in pack.unresolved_legal_questions or ["None triggered directly."]:
        lines.append(f"- {lq}")
    lines.extend(["", "## 6. Open Questions for Practitioner / Taxpayer"])
    for q in pack.open_questions or ["None."]:
        lines.append(f"- {q}")
    lines.extend(["", "## 7. Recommended Human Action", pack.recommended_human_action])
    return "\n".join(lines) + "\n"


def persist_output_artifact(
    session: Session,
    *,
    organization_id: uuid.UUID,
    case_id: uuid.UUID,
    pack: ReviewPackOutput | HandoffPackOutput,
) -> GeneratedArtifact:
    """Persist a Review Pack or Handoff Pack via Layer A `GeneratedArtifact`."""
    payload = pack.model_dump(mode="json")
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(serialized).hexdigest()
    artifact = GeneratedArtifact(
        organization_id=organization_id,
        case_id=case_id,
        domain="gst",
        artifact_type=pack.pack_type,
        title=f"{pack.pack_type.replace('_', ' ').title()} — {pack.case_id} (MOCK)",
        mime_type="application/json",
        checksum_sha256=digest,
        content_json=payload,
        generator_version=pack.generator_version,
    )
    session.add(artifact)
    session.flush()
    return artifact


def build_scaffold_summary(facts: dict[str, Any]) -> dict[str, Any]:
    """Backwards-compatible wrapper labelled mock-only."""
    return {
        "domain": "gst",
        "banner": MOCK_BANNER,
        "status": "mock_only",
        "captured_fact_keys": sorted(facts.keys()),
    }
