"""Structured Pydantic v2 fact schemas for the GST APoB domain pack.

Design principles:
- Raw values are ALWAYS preserved verbatim alongside any normalized comparison value.
- Spoken facts remain distinguishable from document-extracted facts via `source_type`
  and explicit provenance (`document_id` + `page_number` vs `conversation_turn`).
- Conflicting facts are recorded side-by-side (`FactConflict`), never silently merged.
- Synthetic test identifiers are flagged via `is_synthetic_test_data` and must never
  represent real taxpayer credentials.
"""

from __future__ import annotations

import re
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_GSTIN_FORMAT_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_SYNTHETIC_GSTIN_RE = re.compile(r"^\d{2}TEST[A-Z]\d{4}[A-Z]\dZ\d$")
_PIN_RE = re.compile(r"^\d{6}$")


class RegistrationType(StrEnum):
    REGULAR = "regular"
    COMPOSITION = "composition"
    CASUAL = "casual_taxable_person"
    NRTP = "non_resident_taxable_person"
    ISD = "input_service_distributor"
    TDS = "tds_deductor"
    TCS = "tcs_collector"
    OIDAR = "oidar"
    SEZ_UNIT = "sez_unit"
    SEZ_DEVELOPER = "sez_developer"
    RULE_14A = "rule_14a_simplified"
    RULE_14B = "rule_14b_eco_warehouse"
    UIN = "uin_holder"
    OTHER = "other"


class RegistrationStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    PROVISIONAL = "provisional"
    INACTIVE = "inactive"
    UNKNOWN = "unknown"


class PossessionType(StrEnum):
    OWNED = "owned"
    REGISTERED_LEASE = "registered_lease"
    UNREGISTERED_LEASE = "unregistered_lease"
    CONSENT = "consent"
    COWORKING = "coworking"
    SHARED = "shared"
    UNCLEAR = "unclear"


class FactSourceType(StrEnum):
    SPOKEN_TRANSCRIPT = "spoken_transcript"
    TYPED_USER_INPUT = "typed_user_input"
    DOCUMENT_TEXT = "document_text"
    DOCUMENT_OCR = "document_ocr"
    SYSTEM_DERIVED = "system_derived"
    MANUAL_REVIEWER = "manual_reviewer"


class FactVerificationStatus(StrEnum):
    UNVERIFIED_CLAIM = "unverified_claim"
    DOCUMENT_SUPPORTED = "document_supported"
    USER_CONFIRMED = "user_confirmed"
    CONFLICTING = "conflicting"
    NEEDS_READBACK_CONFIRMATION = "needs_readback_confirmation"
    REVIEWER_OVERRIDDEN = "reviewer_overridden"


class ReviewStatus(StrEnum):
    MACHINE_RESEARCHED = "machine_researched"
    PENDING_EXPERT_REVIEW = "pending_expert_review"
    EXPERT_APPROVED = "expert_approved"
    DISPUTED = "disputed"
    SUPERSEDED = "superseded"


class EvidenceReference(BaseModel):
    """Exact source reference anchoring a fact or document."""

    model_config = ConfigDict(extra="forbid")

    source_type: FactSourceType
    source_id: str = Field(min_length=1, description="Document ID, transcript ID, or message ID.")
    source_label: str = Field(min_length=1, description="Human-readable file name or turn label.")
    page_number: int | None = Field(default=None, ge=1)
    conversation_turn: int | None = Field(default=None, ge=1)
    excerpt: str | None = None
    language: str | None = Field(default=None, description="e.g. en, mr, mr-en")
    extraction_method: str | None = Field(default=None, description="e.g. pdf_text, ocr, manual")


class FactProvenance(BaseModel):
    """Complete provenance record wrapping any single extracted/asserted fact."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str = Field(min_length=1)
    field_path: str = Field(min_length=1, description="e.g. warehouse.address.pin_code")
    raw_value: Any = Field(description="Original verbatim value — never overwritten.")
    normalized_value: Any = Field(
        default=None,
        description="Separate comparison value; never replaces raw_value.",
    )
    evidence: EvidenceReference
    extraction_confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    verification_status: FactVerificationStatus = FactVerificationStatus.UNVERIFIED_CLAIM
    user_confirmed: bool = False
    reviewer_correction: str | None = None
    reviewer_note: str | None = None
    conflict_group: str | None = None


class GSTAddress(BaseModel):
    """Structured Indian GST premises address preserving field granularity."""

    model_config = ConfigDict(extra="forbid")

    building_or_plot: str | None = Field(
        default=None, description="Plot number, building, gala, or unit identifier."
    )
    survey_gat_number: str | None = Field(
        default=None, description="Survey number / Gat number / CTS number where applicable."
    )
    street: str | None = None
    locality: str | None = None
    taluka: str | None = None
    district: str | None = None
    state: str | None = Field(
        default=None,
        description="Must be established independently — NEVER inferred solely from PIN code.",
    )
    pin_code: str | None = Field(default=None, description="6-digit Indian PIN code (raw string).")

    @field_validator("pin_code")
    @classmethod
    def validate_pin_format(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _PIN_RE.match(cleaned):
            # Do NOT silently repair PIN codes; fail explicit validation
            raise ValueError(f"PIN code must be exactly 6 digits, got '{value}'")
        return cleaned

    def format_one_line(self) -> str:
        parts = [
            self.building_or_plot,
            f"Gat/Survey {self.survey_gat_number}" if self.survey_gat_number else None,
            self.street,
            self.locality,
            f"Tal. {self.taluka}" if self.taluka else None,
            f"Dist. {self.district}" if self.district else None,
            self.state,
            self.pin_code,
        ]
        return ", ".join(p.strip() for p in parts if p and p.strip())


class RegistrationFacts(BaseModel):
    """Existing GST registration facts."""

    model_config = ConfigDict(extra="forbid")

    gstin: str | None = None
    is_synthetic_test_data: bool = Field(
        default=True,
        description="Must remain True for all synthetic cases (never use real taxpayer IDs).",
    )
    legal_name: str | None = None
    trade_name: str | None = None
    state: str | None = None
    state_code: str | None = Field(
        default=None, description="Derived strictly from GSTIN first 2 digits when GSTIN present."
    )
    registration_type: RegistrationType | None = None
    registration_status: RegistrationStatus | None = None
    principal_address: GSTAddress | None = None
    existing_apobs: list[GSTAddress] = Field(default_factory=list)
    special_regime_flags: list[str] = Field(
        default_factory=list,
        description="e.g. sez_unit, rule_14a, rule_14b, pending_core_amendment",
    )
    pending_amendment_arn: bool = False

    @field_validator("gstin")
    @classmethod
    def validate_gstin_preserve_upper(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned:
            return None
        if len(cleaned) != 15:
            raise ValueError(f"GSTIN must be 15 characters, got length {len(cleaned)}")
        return cleaned

    def is_valid_gstin_pattern(self) -> bool:
        if not self.gstin:
            return False
        return bool(_GSTIN_FORMAT_RE.match(self.gstin) or _SYNTHETIC_GSTIN_RE.match(self.gstin))

    def gstin_state_prefix(self) -> str | None:
        if self.gstin and len(self.gstin) >= 2 and self.gstin[:2].isdigit():
            return self.gstin[:2]
        return self.state_code


class WarehouseFacts(BaseModel):
    """Proposed Additional Place of Business (warehouse) facts."""

    model_config = ConfigDict(extra="forbid")

    address: GSTAddress = Field(default_factory=GSTAddress)
    date_of_starting_use: date | None = None
    change_date_unclear: bool = False
    nature_of_activity: str = "warehouse_or_godown"
    is_replacing_principal_place: bool = False
    is_inside_sez: bool = False
    is_eco_warehouse_interstate: bool = False
    warehouse_count_requested: int = Field(default=1, ge=1)


class SupportingDocumentEvidence(BaseModel):
    """Metadata for a single supporting document supplied for a case."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    document_type: str = Field(
        min_length=1,
        description=(
            "e.g. gst_certificate, registered_lease, unregistered_lease, electricity_bill, "
            "ownership_deed, property_tax_receipt, consent_letter, lessor_id_proof, "
            "coworking_agreement"
        ),
    )
    filename: str = Field(min_length=1)
    page_count: int = Field(default=1, ge=1)
    extracted_address: GSTAddress | None = None
    extracted_owner_or_lessor_name: str | None = None
    extracted_lessee_name: str | None = None
    lease_start_date: date | None = None
    lease_end_date: date | None = None
    is_registered_deed: bool | None = None
    utility_bill_in_applicant_name: bool | None = None
    raw_text_excerpt: str | None = None
    notes: str | None = None


class PremisesFacts(BaseModel):
    """Right-to-premises and possession details for the proposed warehouse."""

    model_config = ConfigDict(extra="forbid")

    possession_type: PossessionType = PossessionType.UNCLEAR
    owner_name: str | None = None
    lease_start_date: date | None = None
    lease_end_date: date | None = None
    agreement_execution_date: date | None = None
    has_consent_letter: bool | None = None
    has_ownership_evidence: bool | None = None
    has_lessor_id_proof: bool | None = None
    utility_bill_in_applicant_name: bool | None = None
    supporting_evidence: list[SupportingDocumentEvidence] = Field(default_factory=list)


class FactConflict(BaseModel):
    """Explicit record of two or more conflicting values (never silently merged)."""

    model_config = ConfigDict(extra="forbid")

    conflict_id: str = Field(min_length=1)
    field_path: str = Field(min_length=1)
    values: list[FactProvenance] = Field(min_length=2)
    summary: str
    resolution_status: str = "unresolved"  # "unresolved" | "resolved_by_human"


class GSTAPoBCase(BaseModel):
    """Complete structured input packet for one Maharashtra warehouse APoB review."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    as_of_date: date = Field(default_factory=date.today)
    business_profile_summary: str = ""
    preferred_language: str = "en"
    registration: RegistrationFacts = Field(default_factory=RegistrationFacts)
    warehouse: WarehouseFacts = Field(default_factory=WarehouseFacts)
    premises: PremisesFacts = Field(default_factory=PremisesFacts)
    fact_provenance: list[FactProvenance] = Field(default_factory=list)
    conflicts: list[FactConflict] = Field(default_factory=list)
    is_synthetic_test_data: bool = True
    notes: str | None = None


class GSTFactSchema(BaseModel):
    """Top-level typed fact schema exposed through `DomainPack.get_fact_schema()`.

    Retains backwards compatibility with the original scaffold field names while
    exposing the complete structured Maharashtra APoB fact model.
    """

    legal_business_name: str | None = Field(
        default=None, description="Legal name of the MSME entity."
    )
    trade_name: str | None = Field(default=None, description="Optional trade name.")
    constitution_of_business: str | None = Field(
        default=None, description="e.g. proprietorship, partnership, private_limited."
    )
    state_jurisdiction: str | None = Field(
        default=None, description="State/UT of principal place of business."
    )
    principal_address: str | None = Field(
        default=None, description="Address with supporting provenance."
    )
    annual_turnover_inr: float | None = Field(
        default=None, ge=0, description="Reported approximate annual turnover in INR."
    )
    gstin: str | None = Field(default=None, description="15-character GSTIN (synthetic for tests).")
    registration_type: RegistrationType | None = None
    registration_status: RegistrationStatus | None = None
    warehouse_address: GSTAddress | None = None
    warehouse_date_of_starting_use: date | None = None
    possession_type: PossessionType | None = None
    owner_or_lessor_name: str | None = None
    lease_start_date: date | None = None
    lease_end_date: date | None = None
    provenance: list[FactProvenance] = Field(default_factory=list)
