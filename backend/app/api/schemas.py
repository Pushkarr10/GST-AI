"""API request and response Pydantic v2 schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.schemas import CitationDTO, FactStatus, MessageRole, RetrievedChunk, SourceType


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9-]+$")
    metadata: dict[str, Any] = Field(default_factory=dict)


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime


class CaseCreate(BaseModel):
    organization_id: uuid.UUID
    domain: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    domain: str
    title: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class WorkflowStateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: uuid.UUID
    domain: str
    workflow_id: str
    current_state: str
    previous_state: str | None
    state_version: int
    history_json: dict[str, Any]
    context_json: dict[str, Any]
    updated_at: datetime


class WorkflowTransitionRequest(BaseModel):
    event: str = Field(min_length=1, max_length=120)
    context_update: dict[str, Any] | None = None


class ConversationCreate(BaseModel):
    case_id: uuid.UUID
    title: str | None = None
    language: str = "en"


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID
    domain: str
    title: str | None
    language: str
    created_at: datetime


class MessageCreate(BaseModel):
    role: MessageRole = MessageRole.USER
    content: str = Field(min_length=1)
    language: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    language: str | None
    provider_name: str | None
    is_mock: bool
    metadata_json: dict[str, Any]
    created_at: datetime


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID | None
    domain: str
    original_filename: str
    storage_key: str
    processed_text_key: str | None
    mime_type: str
    file_size_bytes: int
    checksum_sha256: str
    document_type: str | None
    processing_status: str
    page_count: int | None
    extracted_text: str | None
    page_metadata_json: dict[str, Any]
    extraction_metadata_json: dict[str, Any]
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class KnowledgeIngestRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=512)
    content: str | None = None
    source_document_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    source_url: str | None = None
    jurisdiction: str | None = None
    source_authority: str | None = None
    document_type: str | None = None
    version: str = "1.0"
    effective_from: date | None = None
    effective_to: date | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeSourceResponse(BaseModel):
    id: uuid.UUID
    domain: str
    title: str
    source_url: str | None
    jurisdiction: str | None
    source_authority: str | None
    document_type: str | None
    version: str
    effective_from: date | None
    effective_to: date | None
    chunks_indexed: int
    checksum_sha256: str | None
    embedding_model: str
    embedding_dimension: int


class RAGSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    domain: str = Field(min_length=1, max_length=100)
    organization_id: uuid.UUID | None = None
    jurisdiction: str | None = None
    source_authority: str | None = None
    document_type: str | None = None
    version: str | None = None
    effective_on: date | None = None
    top_k: int = Field(default=5, ge=1, le=50)
    rrf_k: int = Field(default=60, ge=1, le=200)


class RAGSearchResponse(BaseModel):
    query: str
    domain: str
    total_results: int
    results: list[RetrievedChunk]


class RAGAnswerRequest(RAGSearchRequest):
    case_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None
    record_interaction: bool = False


class RAGAnswerResponse(BaseModel):
    query: str
    answer: str
    insufficient_evidence: bool
    citations: list[CitationDTO]
    provider_name: str
    model_name: str | None
    is_mock: bool
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExtractionRequest(BaseModel):
    case_id: uuid.UUID
    organization_id: uuid.UUID
    domain: str = Field(min_length=1, max_length=100)
    source_text: str = Field(min_length=1)
    source_type: SourceType = SourceType.DOCUMENT
    source_document_id: uuid.UUID | None = None
    source_message_id: uuid.UUID | None = None
    user_confirmed: bool = False
    use_domain_schema: bool = True


class FactCreateRequest(BaseModel):
    case_id: uuid.UUID
    organization_id: uuid.UUID
    domain: str
    fact_key: str = Field(min_length=1, max_length=160)
    raw_value: str | None = None
    normalized_value: Any = None
    status: FactStatus | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    source_type: SourceType = SourceType.MANUAL
    source_document_id: uuid.UUID | None = None
    source_message_id: uuid.UUID | None = None
    evidence_excerpt: str | None = None
    user_confirmed: bool = False


class ExtractedFactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    domain: str
    fact_key: str
    raw_value: str | None
    normalized_value_json: dict[str, Any]
    status: str
    confidence: float
    source_type: str
    source_document_id: uuid.UUID | None
    source_message_id: uuid.UUID | None
    evidence_excerpt: str | None
    conflict_group: str | None
    created_at: datetime


class ExtractionResponse(BaseModel):
    is_mock: bool
    facts_persisted: list[ExtractedFactResponse]
    note: str | None = None


class CaseResumeResponse(BaseModel):
    case: CaseResponse
    workflow_state: WorkflowStateResponse | None
    conversations: list[ConversationResponse]
    documents: list[DocumentResponse]
    facts: list[ExtractedFactResponse]
    citations: list[dict[str, Any]]
    audit_events: list[dict[str, Any]]


class TTSSynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str = "en"
    voice: str | None = None
    audio_format: str = "wav"
