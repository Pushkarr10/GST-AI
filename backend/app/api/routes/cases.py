"""Case management endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas import (
    CaseCreate,
    CaseResponse,
    CaseResumeResponse,
    ConversationResponse,
    DocumentResponse,
    ExtractedFactResponse,
    WorkflowStateResponse,
)
from app.core.security import AuthContext
from app.dependencies import (
    AppContainer,
    get_auth_context,
    get_container,
    get_db,
    require_org_id,
)

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreate,
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(payload.organization_id, auth)
    wf_def = container.domains.get_workflow_or_default(payload.domain)
    return container.case_service.create_case(
        db,
        organization_id=org_id,
        domain=payload.domain,
        title=payload.title,
        description=payload.description,
        created_by_user_id=auth.user_id,
        workflow_definition=wf_def,
        actor=auth.actor_label,
        metadata=payload.metadata,
    )


@router.get("", response_model=list[CaseResponse])
def list_cases(
    organization_id: uuid.UUID | None = Query(default=None),
    domain: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.case_service.list_cases(db, organization_id=org_id, domain=domain, limit=limit)


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.case_service.get_case(db, case_id=case_id, organization_id=org_id)


@router.get("/{case_id}/resume", response_model=CaseResumeResponse)
def resume_case(
    case_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
) -> CaseResumeResponse:
    org_id = require_org_id(organization_id, auth)
    snap = container.case_service.get_resumable_snapshot(
        db, case_id=case_id, organization_id=org_id
    )
    return CaseResumeResponse(
        case=CaseResponse.model_validate(snap["case"]),
        workflow_state=(
            WorkflowStateResponse.model_validate(snap["workflow_state"])
            if snap["workflow_state"]
            else None
        ),
        conversations=[ConversationResponse.model_validate(c) for c in snap["conversations"]],
        documents=[DocumentResponse.model_validate(d) for d in snap["documents"]],
        facts=[ExtractedFactResponse.model_validate(f) for f in snap["facts"]],
        citations=[
            {
                "id": str(c.id),
                "source_id": str(c.source_id),
                "chunk_id": str(c.chunk_id),
                "source_title": c.source_title,
                "source_url": c.source_url,
                "page_number": c.page_number,
                "section": c.section,
                "version": c.version,
                "excerpt": c.excerpt,
                "score": c.score,
            }
            for c in snap["citations"]
        ],
        audit_events=[
            {
                "id": str(a.id),
                "event_type": a.event_type,
                "actor": a.actor,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "created_at": a.created_at.isoformat(),
                "payload": a.payload_json,
            }
            for a in snap["audit_events"]
        ],
    )
