"""GST deterministic address comparison & Marathi-English alias helpers."""

from domain_packs.gst.address.aliases import AddressAliasTable, load_address_aliases
from domain_packs.gst.address.comparator import (
    AddressComparisonReport,
    FieldComparisonResult,
    FieldMatchStatus,
    addresses_effectively_same,
    compare_addresses,
)

__all__ = [
    "AddressAliasTable",
    "AddressComparisonReport",
    "FieldComparisonResult",
    "FieldMatchStatus",
    "addresses_effectively_same",
    "compare_addresses",
    "load_address_aliases",
]
