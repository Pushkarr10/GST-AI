"""Versioned, source-linked GST APoB document requirement matrix evaluator."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from domain_packs.gst.schemas import GSTAPoBCase, PossessionType

DEFAULT_MATRIX_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "gst"
    / "structured_rules"
    / "document_requirements"
    / "apob_document_matrix_v1.json"
)


class DocumentRequirementEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    req_id: str
    possession_type: str
    document_type: str
    accepted_examples: list[str] = Field(default_factory=list)
    requirement_category: str
    mandatory_status: str
    applicable_condition: str
    source_id: str
    effective_from: str | None = None
    effective_to: str | None = None
    review_status: str
    notes: str = ""


class DocumentMatrix(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matrix_id: str
    version: str
    effective_from: str | None = None
    domain: str = "gst"
    jurisdiction: str = "IN-MH"
    review_status: str
    warning: str = ""
    requirements: list[DocumentRequirementEntry] = Field(default_factory=list)


class DocumentChecklistItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    req_id: str
    document_type: str
    requirement_category: str
    mandatory_status: str
    satisfied: bool
    matched_document_ids: list[str] = Field(default_factory=list)
    source_id: str
    review_status: str
    applicable_condition: str
    notes: str = ""


def load_document_matrix(path: Path | None = None) -> DocumentMatrix:
    matrix_path = path or DEFAULT_MATRIX_PATH
    raw = json.loads(matrix_path.read_text(encoding="utf-8"))
    return DocumentMatrix.model_validate(raw)


def evaluate_document_checklist(
    case: GSTAPoBCase, *, matrix: DocumentMatrix | None = None
) -> list[DocumentChecklistItem]:
    """Evaluate supporting documents supplied in `case` against the versioned matrix."""
    mat = matrix or load_document_matrix()
    possession = case.premises.possession_type.value
    supplied_docs = case.premises.supporting_evidence
    supplied_types = {d.document_type.lower() for d in supplied_docs}

    items: list[DocumentChecklistItem] = []
    for req in mat.requirements:
        if req.possession_type not in {possession, "all"}:
            continue
        if req.mandatory_status == "disputed":
            # Surface disputed notes explicitly without pretending they are satisfied/missing
            items.append(
                DocumentChecklistItem(
                    req_id=req.req_id,
                    document_type=req.document_type,
                    requirement_category=req.requirement_category,
                    mandatory_status=req.mandatory_status,
                    satisfied=False,
                    matched_document_ids=[],
                    source_id=req.source_id,
                    review_status=req.review_status,
                    applicable_condition=req.applicable_condition,
                    notes=req.notes,
                )
            )
            continue

        # Tenant-name utility bill exception (Instruction 03/2025-GST hypothesis)
        if (
            req.req_id in {"DOC-REGLEASE-02", "DOC-UNREGLEASE-02", "DOC-UNREGLEASE-03"}
            and case.premises.utility_bill_in_applicant_name is True
            and "electricity_bill" in supplied_types
        ):
            matched = [d.document_id for d in supplied_docs if d.document_type == "electricity_bill"]
            items.append(
                DocumentChecklistItem(
                    req_id=req.req_id,
                    document_type=req.document_type,
                    requirement_category=req.requirement_category,
                    mandatory_status="waived_if_tenant_utility_bill_hypothesis",
                    satisfied=True,
                    matched_document_ids=matched,
                    source_id=req.source_id,
                    review_status=req.review_status,
                    applicable_condition=req.applicable_condition,
                    notes=(
                        "Provisional Instruction 03/2025-GST hypothesis: utility bill in "
                        "applicant's name may waive extra lessor docs (pending_expert_review)."
                    ),
                )
            )
            continue

        accepted = {t.lower() for t in req.accepted_examples} | {req.document_type.lower()}
        matched_ids = [
            d.document_id for d in supplied_docs if d.document_type.lower() in accepted
        ]
        # Also honor boolean flags on PremisesFacts when explicitly True
        flag_satisfied = (
            (req.document_type == "consent_letter" and case.premises.has_consent_letter is True)
            or (
                req.document_type == "ownership_evidence"
                and case.premises.has_ownership_evidence is True
            )
            or (
                req.document_type == "lessor_id_proof"
                and case.premises.has_lessor_id_proof is True
            )
        )
        # Note: a boolean flag without a matched document ID is flagged in notes
        satisfied = bool(matched_ids) or flag_satisfied
        notes = req.notes
        if flag_satisfied and not matched_ids:
            notes = f"{notes} [Flagged present without attached document_id — verify evidence.]".strip()

        items.append(
            DocumentChecklistItem(
                req_id=req.req_id,
                document_type=req.document_type,
                requirement_category=req.requirement_category,
                mandatory_status=req.mandatory_status,
                satisfied=satisfied,
                matched_document_ids=matched_ids,
                source_id=req.source_id,
                review_status=req.review_status,
                applicable_condition=req.applicable_condition,
                notes=notes,
            )
        )

    # If possession type is unclear/shared, add an explicit unresolved checklist row
    if case.premises.possession_type in {PossessionType.UNCLEAR, PossessionType.SHARED}:
        items.append(
            DocumentChecklistItem(
                req_id="DOC-UNCLEAR-POSSESSION",
                document_type="possession_clarification",
                requirement_category="unverified_or_disputed",
                mandatory_status="unresolved",
                satisfied=False,
                matched_document_ids=[],
                source_id="SRC-GST-FORM-REG-01",
                review_status="pending_expert_review",
                applicable_condition="Possession type must be clarified before finalizing checklist.",
                notes="Cannot determine applicable document requirements while possession type is unclear or shared.",
            )
        )
    return items
