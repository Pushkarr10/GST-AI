"""Hybrid RAG retrieval and grounded answer generation service."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.ai.embeddings import EmbeddingService
from app.ai.llm import LLMService
from app.ai.prompts import build_rag_messages
from app.core.interfaces import LLMMessage, RetrievalFilters
from app.core.schemas import CitationDTO, RetrievedChunk
from app.infrastructure.database.vector_store import SQLAlchemyVectorStore
from app.rag.citations import build_citations


@dataclass(frozen=True, slots=True)
class RAGAnswerResult:
    query: str
    answer: str
    citations: list[CitationDTO]
    retrieved_chunks: list[RetrievedChunk]
    insufficient_evidence: bool
    provider_name: str
    model_name: str | None
    is_mock: bool
    metadata: dict[str, Any] = field(default_factory=dict)


class HybridRAGService:
    def __init__(
        self,
        *,
        embedding_service: EmbeddingService,
        llm_service: LLMService,
        default_top_k: int = 5,
        default_rrf_k: int = 60,
        min_relevance_score: float = 0.0,
    ) -> None:
        self._embeddings = embedding_service
        self._llm = llm_service
        self._default_top_k = default_top_k
        self._default_rrf_k = default_rrf_k
        self._min_relevance_score = min_relevance_score

    def search(
        self,
        session: Session,
        *,
        query: str,
        filters: RetrievalFilters,
        top_k: int | None = None,
        rrf_k: int | None = None,
    ) -> list[RetrievedChunk]:
        k = top_k or self._default_top_k
        fusion_k = rrf_k or self._default_rrf_k
        query_vec = self._embeddings.embed_query(query)
        store = SQLAlchemyVectorStore(session)
        results = store.hybrid_search(
            query_text=query,
            query_embedding=query_vec,
            filters=filters,
            top_k=k,
            rrf_k=fusion_k,
        )
        if self._min_relevance_score > 0.0:
            results = [r for r in results if (r.rrf_score or 0.0) >= self._min_relevance_score]
        return results

    def answer(
        self,
        session: Session,
        *,
        query: str,
        filters: RetrievalFilters,
        conversation_history: list[LLMMessage] | None = None,
        system_prompt: str | None = None,
        top_k: int | None = None,
        rrf_k: int | None = None,
    ) -> RAGAnswerResult:
        chunks = self.search(
            session,
            query=query,
            filters=filters,
            top_k=top_k,
            rrf_k=rrf_k,
        )
        if not chunks:
            return RAGAnswerResult(
                query=query,
                answer=(
                    "Sufficient evidence is not available in the indexed knowledge base "
                    f"for domain '{filters.domain}' to answer this query reliably."
                ),
                citations=[],
                retrieved_chunks=[],
                insufficient_evidence=True,
                provider_name=self._llm.provider_name,
                model_name=None,
                is_mock=self._llm.is_mock,
                metadata={"domain": filters.domain, "reason": "no_matching_passages"},
            )

        allowed_ids: set[uuid.UUID] = {c.chunk_id for c in chunks}
        citations = build_citations(chunks, allowed_chunk_ids=allowed_ids)
        messages = build_rag_messages(
            query=query,
            passages=chunks,
            conversation_history=conversation_history,
            system_prompt=system_prompt,
        )
        llm_resp = self._llm.generate(messages)
        return RAGAnswerResult(
            query=query,
            answer=llm_resp.content,
            citations=citations,
            retrieved_chunks=chunks,
            insufficient_evidence=False,
            provider_name=llm_resp.metadata.provider,
            model_name=llm_resp.metadata.model,
            is_mock=llm_resp.metadata.is_mock,
            metadata={
                "usage": llm_resp.usage.model_dump(),
                "domain": filters.domain,
            },
        )
