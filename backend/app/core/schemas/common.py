"""Shared Pydantic v2 schemas and enums used across Layer A and Layer B."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CaseStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    NEEDS_INFO = "needs_info"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class DocumentStatus(StrEnum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class FactStatus(StrEnum):
    """Explicit epistemic status for extracted facts.

    Never silently promote UNVERIFIED_CLAIM or CONFLICTING to USER_CONFIRMED.
    """

    USER_CONFIRMED = "user_confirmed"
    DOCUMENT_SUPPORTED = "document_supported"
    UNVERIFIED_CLAIM = "unverified_claim"
    CONFLICTING = "conflicting"


class SourceType(StrEnum):
    DOCUMENT = "document"
    CONVERSATION = "conversation"
    KNOWLEDGE_SOURCE = "knowledge_source"
    MANUAL = "manual"


class UsageMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: float | None = None
    cost_usd: float | None = None


class ProviderMetadata(BaseModel):
    provider: str
    model: str | None = None
    version: str | None = None
    is_mock: bool = False
    extra: dict[str, Any] = Field(default_factory=dict)


class ProviderHealth(BaseModel):
    name: str
    provider: str
    available: bool
    is_mock: bool = False
    status: str  # "healthy" | "unavailable" | "degraded"
    detail: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    database: dict[str, Any]
    providers: dict[str, ProviderHealth] = Field(default_factory=dict)
    loaded_domains: list[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ErrorResponse(BaseModel):
    error_code: str
    category: str
    message: str
    request_id: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class PageText(BaseModel):
    page_number: int = Field(ge=1)
    text: str
    needs_ocr: bool = False
    ocr_applied: bool = False
    ocr_confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ParsedDocument(BaseModel):
    pages: list[PageText]
    full_text: str
    page_count: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    parser_name: str


class RetrievedChunk(BaseModel):
    chunk_id: uuid.UUID
    source_id: uuid.UUID
    source_title: str
    source_url: str | None = None
    domain: str
    jurisdiction: str | None = None
    source_authority: str | None = None
    document_type: str | None = None
    version: str | None = None
    page_number: int | None = None
    section: str | None = None
    content: str
    vector_score: float | None = None
    keyword_score: float | None = None
    vector_rank: int | None = None
    keyword_rank: int | None = None
    rrf_score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CitationDTO(BaseModel):
    citation_id: uuid.UUID | None = None
    source_id: uuid.UUID
    source_title: str
    source_url: str | None = None
    page_number: int | None = None
    section: str | None = None
    version: str | None = None
    chunk_id: uuid.UUID
    excerpt: str
    score: float | None = None
