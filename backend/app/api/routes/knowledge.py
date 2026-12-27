"""Knowledge-source ingestion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.schemas import KnowledgeIngestRequest, KnowledgeSourceResponse
from app.core.exceptions import SecurityError, ValidationError
from app.core.security import AuthContext
from app.dependencies import AppContainer, get_auth_context, get_container, get_db

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


@router.post("/ingest", response_model=KnowledgeSourceResponse, status_code=status.HTTP_201_CREATED)
def ingest_knowledge_source(
    payload: KnowledgeIngestRequest,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
) -> KnowledgeSourceResponse:
    org_id = payload.organization_id or auth.organization_id
    if (
        payload.organization_id is not None
        and auth.organization_id is not None
        and payload.organization_id != auth.organization_id
    ):
        raise SecurityError("Cross-organization access denied")

    emb_provider = container.embedding_service.provider
    if payload.source_document_id is not None:
        if org_id is None:
            raise ValidationError("organization_id is required when ingesting from a document")
        source, count = container.knowledge_ingestion.ingest_from_document(
            db,
            emb_provider,
            document_id=payload.source_document_id,
            organization_id=org_id,
            title=payload.title,
            source_url=payload.source_url,
            jurisdiction=payload.jurisdiction,
            source_authority=payload.source_authority,
            version=payload.version,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
        )
    else:
        source, count = container.knowledge_ingestion.ingest_text(
            db,
            emb_provider,
            domain=payload.domain,
            title=payload.title,
            content=payload.content,
            organization_id=org_id,
            source_url=payload.source_url,
            jurisdiction=payload.jurisdiction,
            source_authority=payload.source_authority,
            document_type=payload.document_type,
            version=payload.version,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
            metadata=payload.metadata,
        )

    return KnowledgeSourceResponse(
        id=source.id,
        domain=source.domain,
        title=source.title,
        source_url=source.source_url,
        jurisdiction=source.jurisdiction,
        source_authority=source.source_authority,
        document_type=source.document_type,
        version=source.version,
        effective_from=source.effective_from,
        effective_to=source.effective_to,
        chunks_indexed=count,
        checksum_sha256=source.checksum_sha256,
        embedding_model=emb_provider.model_name,
        embedding_dimension=emb_provider.dimension,
    )
