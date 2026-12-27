"""Workflow state retrieval and explicit validated transitions."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.schemas import WorkflowStateResponse, WorkflowTransitionRequest
from app.audit import AuditService
from app.core.security import AuthContext
from app.dependencies import (
    AppContainer,
    get_auth_context,
    get_container,
    get_db,
    require_org_id,
)

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.get("/{case_id}", response_model=WorkflowStateResponse)
def get_workflow_state(
    case_id: uuid.UUID,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    return container.workflow_engine.get_state(db, case_id=case_id, organization_id=org_id)


@router.post("/{case_id}/transition", response_model=WorkflowStateResponse)
def transition_workflow(
    case_id: uuid.UUID,
    payload: WorkflowTransitionRequest,
    organization_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
    container: AppContainer = Depends(get_container),
    auth: AuthContext = Depends(get_auth_context),
):
    org_id = require_org_id(organization_id, auth)
    case = container.case_service.get_case(db, case_id=case_id, organization_id=org_id)
    definition = container.domains.get_workflow_or_default(case.domain)
    state = container.workflow_engine.transition(
        db,
        case_id=case_id,
        organization_id=org_id,
        event=payload.event,
        definition=definition,
        actor=auth.actor_label,
        context_update=payload.context_update,
    )
    AuditService.record(
        db,
        event_type="workflow.transitioned",
        actor=auth.actor_label,
        organization_id=org_id,
        case_id=case_id,
        entity_type="workflow_state",
        entity_id=str(state.id),
        payload={
            "event": payload.event,
            "from_state": state.previous_state,
            "to_state": state.current_state,
        },
    )
    return state
