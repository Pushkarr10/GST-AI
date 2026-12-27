"""Domain-independent structured fact extraction service with evidence provenance.

Explicitly distinguishes:
- user_confirmed
- document_supported
- unverified_claim
- conflicting

Never silently promotes unverified or conflicting facts into confirmed facts.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from pydantic import BaseModel, Field
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import LLMService
from app.ai.prompts import build_extraction_messages
from app.core.exceptions import ValidationError
from app.core.schemas import FactStatus, SourceType
from app.infrastructure.database.models import ExtractedFact


class FactCandidate(BaseModel):
    """Single extracted fact candidate prior to persistence."""

    fact_key: str = Field(min_length=1, max_length=160)
    raw_value: str | None = None
    normalized_value: Any = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    evidence_excerpt: str | None = None


class ExtractionEnvelope(BaseModel):
    facts: list[FactCandidate] = Field(default_factory=list)


def normalize_fact_value(value: Any) -> Any:
    """Domain-agnostic whitespace/scalar normalization."""
    if isinstance(value, str):
        return " ".join(value.strip().split())
    return value


def _derive_initial_status(
    source_type: SourceType, confidence: float, user_confirmed: bool
) -> FactStatus:
    if user_confirmed:
        return FactStatus.USER_CONFIRMED
    if source_type == SourceType.DOCUMENT and confidence >= 0.7:
        return FactStatus.DOCUMENT_SUPPORTED
    return FactStatus.UNVERIFIED_CLAIM


class StructuredExtractionService:
    extractor_version = "1.0"

    def __init__(self, llm_service: LLMService) -> None:
        self._llm = llm_service

    def extract_candidates(
        self,
        *,
        source_text: str,
        target_schema: type[BaseModel] | dict[str, Any] | None = None,
        source_label: str = "document",
    ) -> tuple[list[FactCandidate], bool]:
        """Run LLM extraction into validated Pydantic candidates.

        Returns `(candidates, is_mock)`.
        """
        if not source_text.strip():
            return [], self._llm.is_mock

        if isinstance(target_schema, type) and issubclass(target_schema, BaseModel):
            schema_desc = json.dumps(target_schema.model_json_schema(), indent=2)
        elif isinstance(target_schema, dict):
            schema_desc = json.dumps(target_schema, indent=2)
        else:
            schema_desc = "Extract salient key-value facts present in the text."

        messages = build_extraction_messages(
            source_text=source_text,
            schema_description=schema_desc,
            source_label=source_label,
        )
        llm_resp = self._llm.generate(messages, temperature=0.0, json_mode=True)
        try:
            payload = json.loads(llm_resp.content)
            envelope = ExtractionEnvelope.model_validate(payload)
        except (json.JSONDecodeError, PydanticValidationError) as exc:
            raise ValidationError(
                f"LLM extraction output failed schema validation: {type(exc).__name__}"
            ) from exc

        normalized = [
            cand.model_copy(
                update={
                    "raw_value": normalize_fact_value(cand.raw_value)
                    if cand.raw_value is not None
                    else None,
                    "normalized_value": normalize_fact_value(
                        cand.normalized_value
                        if cand.normalized_value is not None
                        else cand.raw_value
                    ),
                }
            )
            for cand in envelope.facts
        ]
        return normalized, llm_resp.metadata.is_mock

    def persist_fact(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        case_id: uuid.UUID,
        domain: str,
        candidate: FactCandidate,
        source_type: SourceType,
        source_document_id: uuid.UUID | None = None,
        source_document_chunk_id: uuid.UUID | None = None,
        source_message_id: uuid.UUID | None = None,
        user_confirmed: bool = False,
        explicit_status: FactStatus | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ExtractedFact:
        """Persist a fact with provenance and automatic conflict detection.

        If an existing fact for `(case_id, fact_key)` has a different normalized value,
        the new fact (and any previously non-conflicting record) is marked `conflicting`
        rather than silently overwriting history.
        """
        norm_val = normalize_fact_value(
            candidate.normalized_value
            if candidate.normalized_value is not None
            else candidate.raw_value
        )
        existing_rows = (
            session.execute(
                select(ExtractedFact).where(
                    ExtractedFact.case_id == case_id,
                    ExtractedFact.organization_id == organization_id,
                    ExtractedFact.fact_key == candidate.fact_key,
                )
            )
            .scalars()
            .all()
        )

        conflict_group: str | None = None
        status = explicit_status or _derive_initial_status(
            source_type, candidate.confidence, user_confirmed
        )

        # Detect value conflicts against existing recorded facts (never silently overwrite!)
        conflicting_existing = [
            row for row in existing_rows if row.normalized_value_json.get("value") != norm_val
        ]
        if conflicting_existing and not user_confirmed:
            conflict_group = (
                conflicting_existing[0].conflict_group or f"{case_id}:{candidate.fact_key}"
            )
            status = FactStatus.CONFLICTING
            for prev in conflicting_existing:
                prev.conflict_group = conflict_group
                if prev.status != FactStatus.USER_CONFIRMED:
                    prev.status = FactStatus.CONFLICTING

        fact = ExtractedFact(
            organization_id=organization_id,
            case_id=case_id,
            domain=domain,
            fact_key=candidate.fact_key,
            raw_value=candidate.raw_value,
            normalized_value_json={"value": norm_val},
            status=status,
            confidence=candidate.confidence,
            source_type=source_type,
            source_document_id=source_document_id,
            source_document_chunk_id=source_document_chunk_id,
            source_message_id=source_message_id,
            evidence_excerpt=candidate.evidence_excerpt,
            conflict_group=conflict_group,
            extractor_version=self.extractor_version,
            metadata_json=metadata or {},
        )
        session.add(fact)
        session.flush()
        return fact
