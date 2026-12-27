"""GST domain pack integrating schemas, deterministic rules, address checks, and outputs."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel

from app.core.interfaces import DomainManifest, DomainPack, ValidatorFn, WorkflowDefinition
from domain_packs.gst.outputs import (
    HandoffPackOutput,
    ReviewPackOutput,
    build_handoff_pack,
    build_review_pack,
)
from domain_packs.gst.prompts import GST_PROMPTS
from domain_packs.gst.rules import RuleEvaluationSummary, evaluate_gst_apob_case, validate_gst_facts
from domain_packs.gst.schemas import GSTAPoBCase, GSTFactSchema
from domain_packs.gst.workflows import GST_APOB_WORKFLOW

_MANIFEST_PATH = Path(__file__).parent / "manifest.yaml"


class GSTDomainPack(DomainPack):
    """Production-structured Maharashtra GST APoB domain pack (MOCK outputs only)."""

    def __init__(self) -> None:
        raw = yaml.safe_load(_MANIFEST_PATH.read_text(encoding="utf-8"))
        self.manifest = DomainManifest.model_validate(raw)

    def get_fact_schema(self) -> type[BaseModel]:
        return GSTFactSchema

    def get_workflow_definition(self) -> WorkflowDefinition:
        return GST_APOB_WORKFLOW

    def get_prompts(self) -> dict[str, str]:
        return dict(GST_PROMPTS)

    def get_validators(self) -> list[ValidatorFn]:
        return [validate_gst_facts]

    def evaluate_case(self, case: GSTAPoBCase) -> RuleEvaluationSummary:
        return evaluate_gst_apob_case(case)

    def generate_review_pack(
        self, case: GSTAPoBCase, *, citations=None
    ) -> tuple[RuleEvaluationSummary, ReviewPackOutput]:
        summary = self.evaluate_case(case)
        return summary, build_review_pack(case, summary, citations=citations)

    def generate_handoff_pack(
        self, case: GSTAPoBCase, *, unresolved_legal_questions=None
    ) -> tuple[RuleEvaluationSummary, HandoffPackOutput]:
        summary = self.evaluate_case(case)
        return summary, build_handoff_pack(
            case, summary, unresolved_legal_questions=unresolved_legal_questions
        )


def get_domain_pack() -> DomainPack:
    """Entrypoint discovered by `DomainPackRegistry`."""
    return GSTDomainPack()
