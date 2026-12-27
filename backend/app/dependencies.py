"""FastAPI dependency injection wired to app.state (zero hidden globals)."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from dataclasses import dataclass

from fastapi import Depends, Header, Request
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.embeddings import EmbeddingService
from app.ai.extraction import StructuredExtractionService
from app.ai.llm import LLMService
from app.ai.orchestration import ComplianceOrchestrator
from app.cases import CaseService
from app.config import Settings
from app.conversations import ConversationService
from app.core.security import AuthContext, resolve_auth_context
from app.documents.ocr import OCRService
from app.documents.processing import DocumentProcessingPipeline
from app.domain_registry import DomainPackRegistry
from app.infrastructure.providers import ProviderBundle
from app.rag.ingestion import KnowledgeIngestionPipeline
from app.rag.retrieval import HybridRAGService
from app.voice.stt import STTService
from app.voice.tts import TTSService
from app.workflows import WorkflowEngine


@dataclass
class AppContainer:
    settings: Settings
    engine: Engine
    session_factory: sessionmaker[Session]
    providers: ProviderBundle
    domains: DomainPackRegistry
    llm_service: LLMService
    embedding_service: EmbeddingService
    document_pipeline: DocumentProcessingPipeline
    knowledge_ingestion: KnowledgeIngestionPipeline
    rag_service: HybridRAGService
    orchestrator: ComplianceOrchestrator
    extraction_service: StructuredExtractionService
    case_service: CaseService
    conversation_service: ConversationService
    workflow_engine: WorkflowEngine
    stt_service: STTService
    tts_service: TTSService


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_db(container: AppContainer = Depends(get_container)) -> Generator[Session, None, None]:
    session = container.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_auth_context(
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> AuthContext:
    return resolve_auth_context(
        organization_id_header=x_organization_id,
        user_id_header=x_user_id,
    )


def require_org_id(
    explicit_org_id: uuid.UUID | None,
    auth: AuthContext,
) -> uuid.UUID:
    """Resolve organization scope consistently from explicit parameter or header."""
    from app.core.exceptions import ValidationError

    org_id = explicit_org_id or auth.organization_id
    if org_id is None:
        raise ValidationError(
            "Organization ID is required via query/body parameter or X-Organization-Id header"
        )
    if (
        explicit_org_id is not None
        and auth.organization_id is not None
        and explicit_org_id != auth.organization_id
    ):
        from app.core.exceptions import SecurityError

        raise SecurityError("Cross-organization access denied")
    return org_id


def build_ocr_service(settings: Settings, providers: ProviderBundle) -> OCRService:
    return OCRService(providers.ocr, default_language=settings.ocr_languages)
