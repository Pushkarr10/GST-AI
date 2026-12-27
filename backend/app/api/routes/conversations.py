"""Conversation and message persistence endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas import (
    ConversationCreate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
)
from app.core.security import AuthContext
from app.dependencies import (
    AppContainer,
    get_auth_context,
    get_container,
    get_db,
    require_org_id,
)

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.conversation_service.create_conversation(
        db,
        organization_id=org_id,
        case_id=payload.case_id,
        title=payload.title,
        language=payload.language,
    )


@router.get("/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.conversation_service.get_conversation(
        db, conversation_id=conversation_id, organization_id=org_id
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.conversation_service.add_message(
        db,
        conversation_id=conversation_id,
        organization_id=org_id,
        role=payload.role,
        content=payload.content,
        language=payload.language,
        metadata=payload.metadata,
    )


@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
def list_messages(
    conversation_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.conversation_service.list_messages(
        db, conversation_id=conversation_id, organization_id=org_id
    )
