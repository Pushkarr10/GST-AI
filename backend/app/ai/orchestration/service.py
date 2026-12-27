"""Thin orchestration facade coordinating RAG, citations, and persistence."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.interfaces import LLMMessage, RetrievalFilters
from app.core.schemas import MessageRole
from app.infrastructure.database.models import Message
from app.rag.citations import persist_citations
from app.rag.retrieval import HybridRAGService, RAGAnswerResult


class ComplianceOrchestrator:
    """Minimal, testable orchestrator without a heavy agent framework."""

    def __init__(self, rag_service: HybridRAGService) -> None:
        self._rag = rag_service

    def answer_and_record(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        case_id: uuid.UUID | None,
        conversation_id: uuid.UUID | None,
        query: str,
        filters: RetrievalFilters,
        conversation_history: list[LLMMessage] | None = None,
        system_prompt: str | None = None,
        top_k: int | None = None,
    ) -> RAGAnswerResult:
        result = self._rag.answer(
            session,
            query=query,
            filters=filters,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
            top_k=top_k,
        )

        message_id: uuid.UUID | None = None
        if conversation_id is not None:
            user_msg = Message(
                conversation_id=conversation_id,
                organization_id=organization_id,
                role=MessageRole.USER,
                content=query,
                metadata_json={"source": "rag_query"},
            )
            session.add(user_msg)
            assistant_msg = Message(
                conversation_id=conversation_id,
                organization_id=organization_id,
                role=MessageRole.ASSISTANT,
                content=result.answer,
                provider_name=result.provider_name,
                is_mock=result.is_mock,
                metadata_json={
                    "insufficient_evidence": result.insufficient_evidence,
                    **result.metadata,
                },
            )
            session.add(assistant_msg)
            session.flush()
            message_id = assistant_msg.id

        if result.citations:
            persisted = persist_citations(
                session,
                result.citations,
                organization_id=organization_id,
                message_id=message_id,
                case_id=case_id,
            )
            result = RAGAnswerResult(
                query=result.query,
                answer=result.answer,
                citations=persisted,
                retrieved_chunks=result.retrieved_chunks,
                insufficient_evidence=result.insufficient_evidence,
                provider_name=result.provider_name,
                model_name=result.model_name,
                is_mock=result.is_mock,
                metadata={
                    **result.metadata,
                    "assistant_message_id": str(message_id) if message_id else None,
                },
            )
        return result
