"""Deterministic field-by-field GST address comparison.

Safety invariants:
1. NEVER auto-correct or alias-match plot/building numbers, survey/Gat numbers,
   or PIN codes — only whitespace/case punctuation normalization is permitted on
   those identifiers, and any substantive difference is reported as `conflict`.
2. Preserve original raw values verbatim alongside comparison values.
3. Never assume two unmapped localities are identical.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from domain_packs.gst.address.aliases import AddressAliasTable, load_address_aliases
from domain_packs.gst.schemas import GSTAddress

_PUNCT_SPACE_RE = re.compile(r"[,.;:/()\-]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_IDENTIFIER_LABEL_PREFIX_RE = re.compile(
    r"^(?:plot|gala|unit|shop|shed|building|bldg|gat|survey|s\.?no\.?|cts)\s*(?:no\.?|number|#)?\s*",
    re.IGNORECASE,
)


class FieldMatchStatus(StrEnum):
    MATCH = "match"
    SPELLING_VARIANT = "spelling_variant"
    MISSING = "missing"
    CONFLICT = "conflict"


class FieldComparisonResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_name: str
    status: FieldMatchStatus
    left_raw: str | None = None
    right_raw: str | None = None
    left_normalized: str | None = None
    right_normalized: str | None = None
    reason: str
    is_protected_identifier: bool = False


class AddressComparisonReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    left_label: str
    right_label: str
    overall_status: str  # "match" | "spelling_variant" | "missing" | "conflict"
    recommended_action: str  # "pass" | "ask" | "handoff"
    alias_version: str
    fields: list[FieldComparisonResult] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    spelling_variants: list[str] = Field(default_factory=list)


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = _MULTI_SPACE_RE.sub(" ", _PUNCT_SPACE_RE.sub(" ", value.strip())).strip().lower()
    return stripped or None


def _normalize_identifier(value: str | None, *, strip_label: bool = False) -> str | None:
    """Strictly preserve digits/letters of identifiers without fuzzy correction."""
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    compact = _MULTI_SPACE_RE.sub(" ", raw).strip()
    if strip_label:
        compact = _IDENTIFIER_LABEL_PREFIX_RE.sub("", compact).strip()
    # Keep alphanumeric tokens + slashes (e.g. 12/A, 45/2/B) lowercased, collapse spaces around /
    compact = re.sub(r"\s*/\s*", "/", compact)
    compact = re.sub(r"[,.;]+$", "", compact).strip().lower()
    return compact or None


def _normalize_street(value: str | None, table: AddressAliasTable) -> str | None:
    cleaned = _clean_text(value)
    if not cleaned:
        return None
    tokens = [table.street_token_aliases.get(tok, tok) for tok in cleaned.split()]
    return " ".join(tokens)


def _normalize_via_map(value: str | None, mapping: dict[str, str]) -> str | None:
    cleaned = _clean_text(value)
    if not cleaned:
        return None
    return mapping.get(cleaned, cleaned)


def _compare_pair(
    *,
    field_name: str,
    left_raw: str | None,
    right_raw: str | None,
    left_norm: str | None,
    right_norm: str | None,
    is_protected: bool,
    allow_alias_variant: bool,
) -> FieldComparisonResult:
    l_present = bool(left_raw and left_raw.strip())
    r_present = bool(right_raw and right_raw.strip())

    if not l_present and not r_present:
        return FieldComparisonResult(
            field_name=field_name,
            status=FieldMatchStatus.MISSING,
            left_raw=left_raw,
            right_raw=right_raw,
            left_normalized=left_norm,
            right_normalized=right_norm,
            reason=f"{field_name} is missing on both sources.",
            is_protected_identifier=is_protected,
        )
    if not l_present or not r_present:
        missing_side = "left" if not l_present else "right"
        return FieldComparisonResult(
            field_name=field_name,
            status=FieldMatchStatus.MISSING,
            left_raw=left_raw,
            right_raw=right_raw,
            left_normalized=left_norm,
            right_normalized=right_norm,
            reason=f"{field_name} is missing on {missing_side} source.",
            is_protected_identifier=is_protected,
        )

    assert left_raw is not None and right_raw is not None
    if left_raw.strip().lower() == right_raw.strip().lower():
        return FieldComparisonResult(
            field_name=field_name,
            status=FieldMatchStatus.MATCH,
            left_raw=left_raw,
            right_raw=right_raw,
            left_normalized=left_norm,
            right_normalized=right_norm,
            reason="Exact match (case-insensitive).",
            is_protected_identifier=is_protected,
        )

    if left_norm == right_norm:
        if is_protected:
            # Formatting/label-only difference on an identifier (e.g. "Plot 12" vs "Plot No. 12"):
            # still report as spelling_variant rather than silently confirming exact match.
            return FieldComparisonResult(
                field_name=field_name,
                status=FieldMatchStatus.SPELLING_VARIANT,
                left_raw=left_raw,
                right_raw=right_raw,
                left_normalized=left_norm,
                right_normalized=right_norm,
                reason="Identifier value identical after prefix/whitespace cleanup; confirm raw text.",
                is_protected_identifier=True,
            )
        if allow_alias_variant:
            return FieldComparisonResult(
                field_name=field_name,
                status=FieldMatchStatus.SPELLING_VARIANT,
                left_raw=left_raw,
                right_raw=right_raw,
                left_normalized=left_norm,
                right_normalized=right_norm,
                reason="Matched via configured Marathi-English alias/abbreviation table.",
                is_protected_identifier=False,
            )

    return FieldComparisonResult(
        field_name=field_name,
        status=FieldMatchStatus.CONFLICT,
        left_raw=left_raw,
        right_raw=right_raw,
        left_normalized=left_norm,
        right_normalized=right_norm,
        reason=(
            f"Protected identifier mismatch: '{left_raw}' != '{right_raw}'."
            if is_protected
            else f"Values differ and no alias equivalence exists: '{left_raw}' != '{right_raw}'."
        ),
        is_protected_identifier=is_protected,
    )


def compare_addresses(
    left: GSTAddress,
    right: GSTAddress,
    *,
    left_label: str = "primary",
    right_label: str = "document",
    alias_table: AddressAliasTable | None = None,
    required_fields: tuple[str, ...] = (
        "building_or_plot",
        "survey_gat_number",
        "street",
        "locality",
        "taluka",
        "district",
        "pin_code",
    ),
) -> AddressComparisonReport:
    """Compare two structured GST addresses field-by-field without auto-correcting identifiers."""
    table = alias_table or load_address_aliases()

    results = [
        _compare_pair(
            field_name="building_or_plot",
            left_raw=left.building_or_plot,
            right_raw=right.building_or_plot,
            left_norm=_normalize_identifier(left.building_or_plot, strip_label=True),
            right_norm=_normalize_identifier(right.building_or_plot, strip_label=True),
            is_protected=True,
            allow_alias_variant=False,
        ),
        _compare_pair(
            field_name="survey_gat_number",
            left_raw=left.survey_gat_number,
            right_raw=right.survey_gat_number,
            left_norm=_normalize_identifier(left.survey_gat_number, strip_label=True),
            right_norm=_normalize_identifier(right.survey_gat_number, strip_label=True),
            is_protected=True,
            allow_alias_variant=False,
        ),
        _compare_pair(
            field_name="street",
            left_raw=left.street,
            right_raw=right.street,
            left_norm=_normalize_street(left.street, table),
            right_norm=_normalize_street(right.street, table),
            is_protected=False,
            allow_alias_variant=True,
        ),
        _compare_pair(
            field_name="locality",
            left_raw=left.locality,
            right_raw=right.locality,
            left_norm=_normalize_via_map(left.locality, table.locality_map),
            right_norm=_normalize_via_map(right.locality, table.locality_map),
            is_protected=False,
            allow_alias_variant=True,
        ),
        _compare_pair(
            field_name="taluka",
            left_raw=left.taluka,
            right_raw=right.taluka,
            left_norm=_normalize_via_map(left.taluka, table.taluka_map),
            right_norm=_normalize_via_map(right.taluka, table.taluka_map),
            is_protected=False,
            allow_alias_variant=True,
        ),
        _compare_pair(
            field_name="district",
            left_raw=left.district,
            right_raw=right.district,
            left_norm=_normalize_via_map(left.district, table.district_map),
            right_norm=_normalize_via_map(right.district, table.district_map),
            is_protected=False,
            allow_alias_variant=True,
        ),
        _compare_pair(
            field_name="state",
            left_raw=left.state,
            right_raw=right.state,
            left_norm=_normalize_via_map(left.state, table.state_map),
            right_norm=_normalize_via_map(right.state, table.state_map),
            is_protected=False,
            allow_alias_variant=True,
        ),
        _compare_pair(
            field_name="pin_code",
            left_raw=left.pin_code,
            right_raw=right.pin_code,
            left_norm=_normalize_identifier(left.pin_code, strip_label=False),
            right_norm=_normalize_identifier(right.pin_code, strip_label=False),
            is_protected=True,
            allow_alias_variant=False,
        ),
    ]

    conflicts = [r.field_name for r in results if r.status == FieldMatchStatus.CONFLICT]
    missing_fields = [
        r.field_name
        for r in results
        if r.status == FieldMatchStatus.MISSING and r.field_name in required_fields
    ]
    spelling_variants = [
        r.field_name for r in results if r.status == FieldMatchStatus.SPELLING_VARIANT
    ]

    if conflicts:
        overall = "conflict"
        # Protected identifier conflicts warrant handoff; non-identifier conflicts need clarification
        has_protected_conflict = any(
            r.status == FieldMatchStatus.CONFLICT and r.is_protected_identifier for r in results
        )
        action = "handoff" if has_protected_conflict else "ask"
    elif missing_fields:
        overall = "missing"
        action = "ask"
    elif spelling_variants:
        overall = "spelling_variant"
        action = "pass"
    else:
        overall = "match"
        action = "pass"

    return AddressComparisonReport(
        left_label=left_label,
        right_label=right_label,
        overall_status=overall,
        recommended_action=action,
        alias_version=table.version,
        fields=results,
        conflicts=conflicts,
        missing_fields=missing_fields,
        spelling_variants=spelling_variants,
    )


def addresses_effectively_same(
    left: GSTAddress, right: GSTAddress, *, alias_table: AddressAliasTable | None = None
) -> bool:
    """Return True only when plot/building, locality/district, and PIN all align cleanly."""
    report = compare_addresses(left, right, alias_table=alias_table)
    by_field = {f.field_name: f.status for f in report.fields}
    required_ok = ("building_or_plot", "pin_code", "district")
    if any(by_field.get(k) not in {FieldMatchStatus.MATCH, FieldMatchStatus.SPELLING_VARIANT} for k in required_ok):
        return False
    if by_field.get("locality") == FieldMatchStatus.CONFLICT:
        return False
    if by_field.get("survey_gat_number") == FieldMatchStatus.CONFLICT:
        return False
    return True
