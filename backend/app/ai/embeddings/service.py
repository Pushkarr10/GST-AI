"""Embedding service wrapper enforcing dimension consistency."""

from __future__ import annotations

from app.core.exceptions import EmbeddingDimensionMismatchError
from app.core.interfaces import EmbeddingProvider, EmbeddingResult


class EmbeddingService:
    def __init__(self, provider: EmbeddingProvider) -> None:
        self._provider = provider

    @property
    def provider(self) -> EmbeddingProvider:
        return self._provider

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        result = self._provider.embed_texts(texts)
        for idx, vec in enumerate(result.vectors):
            if len(vec) != self._provider.dimension:
                raise EmbeddingDimensionMismatchError(
                    f"Provider returned vector of length {len(vec)} for index {idx}, "
                    f"expected {self._provider.dimension}"
                )
        return result

    def embed_query(self, query: str) -> list[float]:
        vec = self._provider.embed_query(query)
        if len(vec) != self._provider.dimension:
            raise EmbeddingDimensionMismatchError(
                f"Provider returned query vector of length {len(vec)}, "
                f"expected {self._provider.dimension}"
            )
        return vec
