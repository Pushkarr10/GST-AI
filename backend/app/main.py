"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.ai.embeddings import EmbeddingService
from app.ai.extraction import StructuredExtractionService
from app.ai.llm import LLMService
from app.ai.orchestration import ComplianceOrchestrator
from app.api.middleware import RequestContextMiddleware, register_exception_handlers
from app.api.routes import api_router
from app.cases import CaseService
from app.config import Settings, get_settings
from app.conversations import ConversationService
from app.dependencies import AppContainer, build_ocr_service
from app.documents.processing import DocumentProcessingPipeline
from app.domain_registry import DomainPackRegistry
from app.infrastructure.database import build_engine, create_session_factory, init_sqlite_schema
from app.infrastructure.logging import configure_logging, get_logger
from app.infrastructure.providers import build_provider_bundle
from app.rag.chunking import TextChunker
from app.rag.ingestion import KnowledgeIngestionPipeline
from app.rag.retrieval import HybridRAGService
from app.voice.stt import STTService
from app.voice.tts import TTSService
from app.workflows import WorkflowEngine

logger = get_logger(__name__)


def build_container(settings: Settings) -> AppContainer:
    engine = build_engine(settings)
    if not settings.is_postgres:
        # Convenience for offline SQLite test runs; PostgreSQL uses Alembic migrations.
        init_sqlite_schema(engine)

    session_factory = create_session_factory(engine)
    providers = build_provider_bundle(settings)

    domains = DomainPackRegistry(settings.domain_packs_dir)
    loaded = domains.discover_and_load(settings.enabled_domain_packs)
    logger.info("startup.domains_loaded", extra={"domains": loaded})

    llm_service = LLMService(providers.llm)
    embedding_service = EmbeddingService(providers.embeddings)
    ocr_service = build_ocr_service(settings, providers)
    chunker = TextChunker(
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
    )
    doc_pipeline = DocumentProcessingPipeline(
        settings=settings,
        storage=providers.storage,
        ocr_service=ocr_service,
        chunker=chunker,
    )
    knowledge_ingestion = KnowledgeIngestionPipeline(chunker=chunker)
    rag_service = HybridRAGService(
        embedding_service=embedding_service,
        llm_service=llm_service,
        default_top_k=settings.rag_top_k,
        default_rrf_k=settings.rag_rrf_k,
        min_relevance_score=settings.rag_min_relevance_score,
    )
    orchestrator = ComplianceOrchestrator(rag_service)
    extraction_service = StructuredExtractionService(llm_service)
    workflow_engine = WorkflowEngine()
    case_service = CaseService(workflow_engine)
    conversation_service = ConversationService()
    stt_service = STTService(providers.stt)
    tts_service = TTSService(providers.tts)

    return AppContainer(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        providers=providers,
        domains=domains,
        llm_service=llm_service,
        embedding_service=embedding_service,
        document_pipeline=doc_pipeline,
        knowledge_ingestion=knowledge_ingestion,
        rag_service=rag_service,
        orchestrator=orchestrator,
        extraction_service=extraction_service,
        case_service=case_service,
        conversation_service=conversation_service,
        workflow_engine=workflow_engine,
        stt_service=stt_service,
        tts_service=tts_service,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, json_logs=cfg.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "app.starting",
            extra={
                "app_env": cfg.app_env,
                "llm_provider": cfg.llm_provider,
                "embedding_provider": cfg.embedding_provider,
                "db_dialect": "postgresql" if cfg.is_postgres else "sqlite",
            },
        )
        yield
        container: AppContainer = app.state.container
        container.engine.dispose()
        logger.info("app.stopped")

    app = FastAPI(
        title=cfg.app_name,
        version=__version__,
        description=(
            "Modular foundational AI infrastructure for voice-first Indian MSME "
            "government compliance navigation."
        ),
        debug=cfg.app_debug,
        lifespan=lifespan,
    )
    app.state.container = build_container(cfg)

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=cfg.api_v1_prefix)
    return app


app = create_app()
