"""Transparent Reciprocal Rank Fusion (RRF) score-fusion implementation.

RRF(d) = sum(1 / (k + rank_i(d))) across available ranking lists.
Preserves individual channel ranks and raw scores for explainability.
"""

from __future__ import annotations

import uuid

from app.core.schemas import RetrievedChunk


def reciprocal_rank_fusion(
    vector_results: list[RetrievedChunk],
    keyword_results: list[RetrievedChunk],
    *,
    rrf_k: int = 60,
    top_k: int = 5,
    vector_weight: float = 1.0,
    keyword_weight: float = 1.0,
) -> list[RetrievedChunk]:
    """Fuse vector and keyword ranked lists into a single transparent ranking."""
    if rrf_k <= 0:
        raise ValueError("rrf_k must be positive")
    if top_k <= 0:
        return []

    fused: dict[uuid.UUID, RetrievedChunk] = {}
    scores: dict[uuid.UUID, float] = {}

    for rank, item in enumerate(vector_results, start=1):
        cid = item.chunk_id
        scores[cid] = scores.get(cid, 0.0) + vector_weight * (1.0 / (rrf_k + rank))
        if cid not in fused:
            fused[cid] = item.model_copy(update={"vector_rank": rank})
        else:
            fused[cid] = fused[cid].model_copy(
                update={"vector_score": item.vector_score, "vector_rank": rank}
            )

    for rank, item in enumerate(keyword_results, start=1):
        cid = item.chunk_id
        scores[cid] = scores.get(cid, 0.0) + keyword_weight * (1.0 / (rrf_k + rank))
        if cid not in fused:
            fused[cid] = item.model_copy(update={"keyword_rank": rank})
        else:
            fused[cid] = fused[cid].model_copy(
                update={"keyword_score": item.keyword_score, "keyword_rank": rank}
            )

    ranked_ids = sorted(
        scores.keys(),
        key=lambda cid: (scores[cid], fused[cid].vector_score or 0.0),
        reverse=True,
    )[:top_k]

    return [
        fused[cid].model_copy(update={"rrf_score": round(scores[cid], 8)}) for cid in ranked_ids
    ]
