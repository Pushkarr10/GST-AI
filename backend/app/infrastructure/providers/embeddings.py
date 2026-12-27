"""Embedding providers: mock (deterministic hash vectors), sentence-transformers, hosted API."""

from __future__ import annotations

import hashlib
import math
import re
import time
from typing import Any

import httpx

from app.core.exceptions import ProviderError, ProviderUnavailableError
from app.core.interfaces import EmbeddingProvider, EmbeddingResult
from app.core.schemas import ProviderHealth, ProviderMetadata, UsageMetadata
from app.infrastructure.providers.retry import call_with_retry

_TOKEN_RE = re.compile(r"[a-zA-Z0-9\u0900-\u097F]+")


def _deterministic_text_vector(text: str, dimension: int) -> list[float]:
    """Build a deterministic, normalized bag-of-tokens hash embedding for offline tests.

    Preserves lexical overlap signal (including Devanagari tokens) without any ML model download.
    Clearly labeled `is_mock=True` so it is never confused with semantic embeddings.
    """
    vec = [0.0] * dimension
    tokens = [t.lower() for t in _TOKEN_RE.findall(text)]
    if not tokens:
        return vec
    for token in tokens:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dimension
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


class MockEmbeddingProvider(EmbeddingProvider):
    """Deterministic embedding provider for automated tests and API-key-free dev."""

    def __init__(
        self,
        *,
        model_name: str = "mock-hash-embedding",
        model_version: str = "1.0",
        dimension: int = 384,
    ) -> None:
        self.provider_name = "mock"
        self.model_name = model_name
        self.model_version = model_version
        self.dimension = dimension
        self.is_mock = True

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        start = time.perf_counter()
        vectors = [_deterministic_text_vector(t, self.dimension) for t in texts]
        elapsed_ms = (time.perf_counter() - start) * 1000
        return EmbeddingResult(
            vectors=vectors,
            model_name=self.model_name,
            model_version=self.model_version,
            dimension=self.dimension,
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model=self.model_name,
                version=self.model_version,
                is_mock=True,
                extra={"dimension": self.dimension},
            ),
            usage=UsageMetadata(latency_ms=round(elapsed_ms, 2), cost_usd=0.0),
        )

    def embed_query(self, query: str) -> list[float]:
        return _deterministic_text_vector(query, self.dimension)

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name="embeddings",
            provider=self.provider_name,
            available=True,
            is_mock=True,
            status="healthy",
            detail="Deterministic hash embedding provider active (tests/local dev only).",
            metadata={
                "model": self.model_name,
                "version": self.model_version,
                "dimension": self.dimension,
            },
        )


class SentenceTransformersEmbeddingProvider(EmbeddingProvider):
    """Local multilingual embedding adapter (e.g. multilingual-e5-small or BGE-M3).

    Lazily loads weights on first inference so application startup stays fast and safe.
    """

    def __init__(
        self,
        *,
        model_name: str = "intfloat/multilingual-e5-small",
        model_version: str = "1.0",
        dimension: int = 384,
    ) -> None:
        self.provider_name = "sentence_transformers"
        self.model_name = model_name
        self.model_version = model_version
        self.dimension = dimension
        self.is_mock = False
        self._model: Any = None

    def _is_e5(self) -> bool:
        return "e5" in self.model_name.lower()

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ProviderUnavailableError(
                "sentence-transformers is not installed. Install with pip install '.[embeddings]'"
            ) from exc
        self._model = SentenceTransformer(self.model_name)
        actual_dim = int(self._model.get_sentence_embedding_dimension())
        if actual_dim != self.dimension:
            raise ProviderError(
                f"Configured EMBEDDING_DIMENSION={self.dimension} does not match "
                f"loaded model '{self.model_name}' dimension={actual_dim}"
            )
        return self._model

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        model = self._load_model()
        prepared = [f"passage: {t}" for t in texts] if self._is_e5() else texts
        start = time.perf_counter()
        raw = model.encode(prepared, normalize_embeddings=True)
        vectors = [[float(x) for x in row] for row in raw]
        elapsed_ms = (time.perf_counter() - start) * 1000
        return EmbeddingResult(
            vectors=vectors,
            model_name=self.model_name,
            model_version=self.model_version,
            dimension=self.dimension,
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model=self.model_name,
                version=self.model_version,
                is_mock=False,
                extra={"dimension": self.dimension},
            ),
            usage=UsageMetadata(latency_ms=round(elapsed_ms, 2)),
        )

    def embed_query(self, query: str) -> list[float]:
        model = self._load_model()
        prepared = f"query: {query}" if self._is_e5() else query
        vec = model.encode([prepared], normalize_embeddings=True)[0]
        return [float(x) for x in vec]

    def health_check(self) -> ProviderHealth:
        try:
            import importlib.util

            installed = importlib.util.find_spec("sentence_transformers") is not None
        except Exception:
            installed = False
        if not installed:
            return ProviderHealth(
                name="embeddings",
                provider=self.provider_name,
                available=False,
                is_mock=False,
                status="unavailable",
                detail="sentence-transformers package is not installed.",
                metadata={"model": self.model_name, "dimension": self.dimension},
            )
        return ProviderHealth(
            name="embeddings",
            provider=self.provider_name,
            available=True,
            is_mock=False,
            status="healthy",
            detail="sentence-transformers installed (model weights load lazily on first call).",
            metadata={
                "model": self.model_name,
                "version": self.model_version,
                "dimension": self.dimension,
                "loaded": self._model is not None,
            },
        )


class OpenAICompatibleEmbeddingProvider(EmbeddingProvider):
    """Hosted OpenAI-compatible embeddings adapter."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model_name: str,
        model_version: str = "1.0",
        dimension: int = 384,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.provider_name = "openai_compatible"
        self.model_name = model_name
        self.model_version = model_version
        self.dimension = dimension
        self.is_mock = False
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout_seconds

    def embed_texts(self, texts: list[str]) -> EmbeddingResult:
        if not self._api_key:
            raise ProviderUnavailableError(
                "EMBEDDING_API_KEY is not configured for openai_compatible embeddings"
            )
        start = time.perf_counter()
        try:

            def _post() -> httpx.Response:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(
                        f"{self._base_url}/embeddings",
                        headers={"Authorization": f"Bearer {self._api_key}"},
                        json={"model": self.model_name, "input": texts},
                    )
                    resp.raise_for_status()
                    return resp

            data = call_with_retry(_post).json()
        except httpx.HTTPError as exc:
            raise ProviderError(f"Hosted embedding request failed: {type(exc).__name__}") from exc
        elapsed_ms = (time.perf_counter() - start) * 1000
        vectors = [item["embedding"] for item in sorted(data["data"], key=lambda x: x["index"])]
        if vectors and len(vectors[0]) != self.dimension:
            raise ProviderError(
                f"Hosted embedding dimension {len(vectors[0])} != configured {self.dimension}"
            )
        usage = data.get("usage") or {}
        return EmbeddingResult(
            vectors=vectors,
            model_name=self.model_name,
            model_version=self.model_version,
            dimension=self.dimension,
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model=self.model_name,
                version=self.model_version,
            ),
            usage=UsageMetadata(
                input_tokens=usage.get("prompt_tokens"),
                total_tokens=usage.get("total_tokens"),
                latency_ms=round(elapsed_ms, 2),
            ),
        )

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query]).vectors[0]

    def health_check(self) -> ProviderHealth:
        if not self._api_key:
            return ProviderHealth(
                name="embeddings",
                provider=self.provider_name,
                available=False,
                is_mock=False,
                status="unavailable",
                detail="EMBEDDING_API_KEY is missing.",
                metadata={"model": self.model_name, "dimension": self.dimension},
            )
        return ProviderHealth(
            name="embeddings",
            provider=self.provider_name,
            available=True,
            is_mock=False,
            status="healthy",
            detail="API key configured.",
            metadata={"model": self.model_name, "dimension": self.dimension},
        )
