"""Core provider interfaces (dependency inversion boundary).

Application services MUST depend on these protocols/data structures rather than
vendor SDKs directly.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from app.core.schemas import (
    ParsedDocument,
    ProviderHealth,
    ProviderMetadata,
    RetrievedChunk,
    UsageMetadata,
)


@dataclass(frozen=True, slots=True)
class LLMMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    metadata: ProviderMetadata
    usage: UsageMetadata = field(default_factory=UsageMetadata)
    finish_reason: str | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    vectors: list[list[float]]
    model_name: str
    model_version: str
    dimension: int
    metadata: ProviderMetadata
    usage: UsageMetadata = field(default_factory=UsageMetadata)


@dataclass(frozen=True, slots=True)
class STTResult:
    text: str
    language: str | None
    language_confidence: float | None
    duration_seconds: float | None
    processing_time_ms: float
    metadata: ProviderMetadata


@dataclass(frozen=True, slots=True)
class TTSResult:
    audio_bytes: bytes
    language: str
    voice: str
    audio_format: str
    status: str
    processing_time_ms: float
    metadata: ProviderMetadata


@dataclass(frozen=True, slots=True)
class OCRResult:
    text: str
    confidence: float | None
    language: str | None
    processing_time_ms: float
    metadata: ProviderMetadata


@dataclass(frozen=True, slots=True)
class RetrievalFilters:
    domain: str
    organization_id: uuid.UUID | None = None
    jurisdiction: str | None = None
    source_authority: str | None = None
    document_type: str | None = None
    version: str | None = None
    effective_on: date | None = None
    source_ids: list[uuid.UUID] | None = None
    include_superseded: bool = False
    exclude_unreviewed: bool = False
    allowed_review_statuses: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class ChunkIndexRecord:
    chunk_id: uuid.UUID
    source_id: uuid.UUID
    chunk_index: int
    content: str
    embedding: list[float]
    page_number: int | None = None
    section: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class LLMProvider(Protocol):
    provider_name: str
    model_name: str
    is_mock: bool

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> LLMResponse: ...

    def health_check(self) -> ProviderHealth: ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    provider_name: str
    model_name: str
    model_version: str
    dimension: int
    is_mock: bool

    def embed_texts(self, texts: list[str]) -> EmbeddingResult: ...

    def embed_query(self, query: str) -> list[float]: ...

    def health_check(self) -> ProviderHealth: ...


@runtime_checkable
class STTProvider(Protocol):
    provider_name: str
    is_mock: bool

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language_hint: str | None = None,
    ) -> STTResult: ...

    def health_check(self) -> ProviderHealth: ...


@runtime_checkable
class TTSProvider(Protocol):
    provider_name: str
    is_mock: bool

    def synthesize(
        self,
        text: str,
        *,
        language: str = "en",
        voice: str | None = None,
        audio_format: str = "wav",
    ) -> TTSResult: ...

    def health_check(self) -> ProviderHealth: ...


@runtime_checkable
class OCRProvider(Protocol):
    provider_name: str
    is_mock: bool

    def extract_text(
        self,
        image_bytes: bytes,
        *,
        language: str = "eng+mar",
    ) -> OCRResult: ...

    def health_check(self) -> ProviderHealth: ...


@runtime_checkable
class DocumentParser(Protocol):
    parser_name: str
    supported_extensions: frozenset[str]
    supported_mime_types: frozenset[str]

    def parse(self, content: bytes, *, filename: str) -> ParsedDocument: ...


@runtime_checkable
class FileStorageProvider(Protocol):
    def save(self, category: str, relative_key: str, content: bytes) -> str: ...

    def read(self, storage_key: str) -> bytes: ...

    def delete(self, storage_key: str) -> bool: ...

    def exists(self, storage_key: str) -> bool: ...

    def resolve_safe_path(self, storage_key: str) -> Path: ...


@runtime_checkable
class VectorStoreProvider(Protocol):
    def upsert_knowledge_chunks(
        self,
        *,
        source_id: uuid.UUID,
        records: list[ChunkIndexRecord],
        model_name: str,
        model_version: str,
        dimension: int,
    ) -> int: ...

    def similarity_search(
        self,
        query_embedding: list[float],
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
    ) -> list[RetrievedChunk]: ...

    def keyword_search(
        self,
        query_text: str,
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
    ) -> list[RetrievedChunk]: ...

    def hybrid_search(
        self,
        query_text: str,
        query_embedding: list[float],
        filters: RetrievalFilters,
        *,
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> list[RetrievedChunk]: ...

    def delete_by_source(self, source_id: uuid.UUID) -> int: ...
