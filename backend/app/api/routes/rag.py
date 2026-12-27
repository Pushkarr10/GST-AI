"""Hybrid RAG search and grounded Q&A endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import (
    RAGAnswerRequest,
    RAGAnswerResponse,
    RAGSearchRequest,
    RAGSearchResponse,
)
from app.core.interfaces import LLMMessage, RetrievalFilters
from app.core.security import AuthContext
from app.dependencies import AppContainer, get_auth_context, get_container, get_db

router = APIRouter(prefix="/rag", tags=["RAG"])


@router.post("/search", response_model=RAGSearchResponse)
def rag_search(
    payload: RAGSearchRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
) -> RAGSearchResponse:
    org_id = payload.organization_id or auth.organization_id
    filters = RetrievalFilters(
        domain=payload.domain,
        organization_id=org_id,
        jurisdiction=payload.jurisdiction,
        source_authority=payload.source_authority,
        document_type=payload.document_type,
        version=payload.version,
        effective_on=payload.effective_on,
    )
    results = container.rag_service.search(
        db,
        query=payload.query,
        filters=filters,
        top_k=payload.top_k,
        rrf_k=payload.rrf_k,
    )
    return RAGSearchResponse(
        query=payload.query,
        domain=payload.domain,
        total_results=len(results),
        results=results,
    )


@router.post("/answer", response_model=RAGAnswerResponse)
def rag_answer(
    payload: RAGAnswerRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
) -> RAGAnswerResponse:
    org_id = payload.organization_id or auth.organization_id
    filters = RetrievalFilters(
        domain=payload.domain,
        organization_id=org_id,
        jurisdiction=payload.jurisdiction,
        source_authority=payload.source_authority,
        document_type=payload.document_type,
        version=payload.version,
        effective_on=payload.effective_on,
    )
    pack = container.domains.get(payload.domain)
    system_prompt = pack.get_prompts().get("rag_system") if pack else None

    history: list[LLMMessage] = []
    if payload.conversation_id is not None and org_id is not None:
        msgs = container.conversation_service.list_messages(
            db, conversation_id=payload.conversation_id, organization_id=org_id
        )
        history = [LLMMessage(role=m.role, content=m.content) for m in msgs[-8:]]

    if payload.record_interaction and org_id is not None:
        result = container.orchestrator.answer_and_record(
            db,
            organization_id=org_id,
            case_id=payload.case_id,
            conversation_id=payload.conversation_id,
            query=payload.query,
            filters=filters,
            conversation_history=history,
            system_prompt=system_prompt,
            top_k=payload.top_k,
        )
    else:
        result = container.rag_service.answer(
            db,
            query=payload.query,
            filters=filters,
            conversation_history=history,
            system_prompt=system_prompt,
            top_k=payload.top_k,
            rrf_k=payload.rrf_k,
        )

    return RAGAnswerResponse(
        query=result.query,
        answer=result.answer,
        insufficient_evidence=result.insufficient_evidence,
        citations=result.citations,
        provider_name=result.provider_name,
        model_name=result.model_name,
        is_mock=result.is_mock,
        metadata=result.metadata,
    )
