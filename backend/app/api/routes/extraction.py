"""Structured fact extraction and provenance endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.ai.extraction import FactCandidate
from app.api.schemas import (
    ExtractedFactResponse,
    ExtractionRequest,
    ExtractionResponse,
    FactCreateRequest,
)
from app.core.security import AuthContext
from app.dependencies import (
    AppContainer,
    get_auth_context,
    get_container,
    get_db,
    require_org_id,
)

router = APIRouter(prefix="/extraction", tags=["Extraction"])


@router.post("/extract", response_model=ExtractionResponse)
def extract_facts(
    payload: ExtractionRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
) -> ExtractionResponse:
    org_id = require_org_id(payload.organization_id, auth)
    container.case_service.get_case(db, case_id=payload.case_id, organization_id=org_id)

    schema = None
    if payload.use_domain_schema:
        pack = container.domains.get(payload.domain)
        if pack is not None:
            schema = pack.get_fact_schema()

    candidates, is_mock = container.extraction_service.extract_candidates(
        source_text=payload.source_text,
        target_schema=schema,
        source_label=payload.source_type,
    )
    persisted = [
        container.extraction_service.persist_fact(
            db,
            organization_id=org_id,
            case_id=payload.case_id,
            domain=payload.domain,
            candidate=cand,
            source_type=payload.source_type,
            source_document_id=payload.source_document_id,
            source_message_id=payload.source_message_id,
            user_confirmed=payload.user_confirmed,
        )
        for cand in candidates
    ]
    return ExtractionResponse(
        is_mock=is_mock,
        facts_persisted=[ExtractedFactResponse.model_validate(f) for f in persisted],
        note=("MockLLMProvider active — no real LLM extraction occurred." if is_mock else None),
    )


@router.post("/facts", response_model=ExtractedFactResponse, status_code=status.HTTP_201_CREATED)
def record_fact(
    payload: FactCreateRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(payload.organization_id, auth)
    container.case_service.get_case(db, case_id=payload.case_id, organization_id=org_id)
    cand = FactCandidate(
        fact_key=payload.fact_key,
        raw_value=payload.raw_value,
        normalized_value=payload.normalized_value,
        confidence=payload.confidence,
        evidence_excerpt=payload.evidence_excerpt,
    )
    return container.extraction_service.persist_fact(
        db,
        organization_id=org_id,
        case_id=payload.case_id,
        domain=payload.domain,
        candidate=cand,
        source_type=payload.source_type,
        source_document_id=payload.source_document_id,
        source_message_id=payload.source_message_id,
        user_confirmed=payload.user_confirmed,
        explicit_status=payload.status,
    )
