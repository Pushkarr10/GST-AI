"""Configurable alias loader for Marathi-English address normalization."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ALIAS_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "gst"
    / "structured_rules"
    / "address_aliases.json"
)


@dataclass(frozen=True, slots=True)
class AddressAliasTable:
    """Loaded alias mappings kept separate from comparison logic."""

    version: str
    street_token_aliases: dict[str, str] = field(default_factory=dict)
    locality_map: dict[str, str] = field(default_factory=dict)
    taluka_map: dict[str, str] = field(default_factory=dict)
    district_map: dict[str, str] = field(default_factory=dict)
    state_map: dict[str, str] = field(default_factory=dict)


def _invert_alias_groups(groups: dict[str, list[str]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for canonical, variants in groups.items():
        canon_key = canonical.strip().lower()
        mapping[canon_key] = canon_key
        for variant in variants:
            mapping[variant.strip().lower()] = canon_key
    return mapping


def load_address_aliases(path: Path | None = None) -> AddressAliasTable:
    """Load configurable alias definitions from JSON."""
    alias_path = path or DEFAULT_ALIAS_PATH
    raw = json.loads(alias_path.read_text(encoding="utf-8"))
    return AddressAliasTable(
        version=str(raw.get("version", "1.0.0")),
        street_token_aliases={
            k.strip().lower(): v.strip().lower()
            for k, v in (raw.get("street_token_aliases") or {}).items()
        },
        locality_map=_invert_alias_groups(raw.get("locality_aliases") or {}),
        taluka_map=_invert_alias_groups(raw.get("taluka_aliases") or {}),
        district_map=_invert_alias_groups(raw.get("district_aliases") or {}),
        state_map=_invert_alias_groups(raw.get("state_aliases") or {}),
    )
