"""Deterministic GST APoB rule engine."""

from domain_packs.gst.rules.engine import (
    RuleBasis,
    RuleEvaluationSummary,
    RuleOutcome,
    RuleResult,
    evaluate_gst_apob_case,
    validate_gst_facts,
)

# Keep backwards-compatible alias for any callers referencing the scaffold name
validate_gst_scaffold_facts = validate_gst_facts

__all__ = [
    "RuleBasis",
    "RuleEvaluationSummary",
    "RuleOutcome",
    "RuleResult",
    "evaluate_gst_apob_case",
    "validate_gst_facts",
    "validate_gst_scaffold_facts",
]
