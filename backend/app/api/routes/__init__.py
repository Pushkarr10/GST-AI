"""API router registry."""

from fastapi import APIRouter

from app.api.routes import (
    cases,
    conversations,
    documents,
    domains,
    extraction,
    health,
    knowledge,
    organizations,
    rag,
    voice,
    workflows,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(organizations.router)
api_router.include_router(cases.router)
api_router.include_router(conversations.router)
api_router.include_router(documents.router)
api_router.include_router(knowledge.router)
api_router.include_router(rag.router)
api_router.include_router(extraction.router)
api_router.include_router(workflows.router)
api_router.include_router(voice.router)
api_router.include_router(domains.router)

__all__ = ["api_router"]
