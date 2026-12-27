"""Document upload and processing status endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.schemas import DocumentResponse
from app.audit import AuditService
from app.core.security import AuthContext
from app.dependencies import (
    AppContainer,
    get_auth_context,
    get_container,
    get_db,
    require_org_id,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    organization_id: uuid.UUID = Form(...),
    domain: str = Form(...),
    case_id: uuid.UUID | None = Form(default=None),
    document_type: str | None = Form(default=None),
    create_chunks: bool = Form(default=True),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    # Verify case belongs to same organization when supplied
    if case_id is not None:
        container.case_service.get_case(db, case_id=case_id, organization_id=org_id)

    content = await file.read()
    document = container.document_pipeline.ingest_upload(
        db,
        organization_id=org_id,
        domain=domain,
        case_id=case_id,
        filename=file.filename or "upload.bin",
        content=content,
        content_type=file.content_type,
        document_type_override=document_type,
        embedding_provider=container.embedding_service.provider if create_chunks else None,
        create_chunks=create_chunks,
    )
    AuditService.record(
        db,
        event_type="document.uploaded",
        actor=auth.actor_label,
        organization_id=org_id,
        case_id=case_id,
        entity_type="document",
        entity_id=str(document.id),
        payload={
            "filename": document.original_filename,
            "checksum_sha256": document.checksum_sha256,
            "processing_status": document.processing_status,
            "page_count": document.page_count,
        },
    )
    return document


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.document_pipeline.get_document(db, document_id, organization_id=org_id)
