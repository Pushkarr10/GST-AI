"""Explicit, validated workflow state engine (LLM is never the sole authority)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, WorkflowTransitionError
from app.core.interfaces import WorkflowDefinition, WorkflowTransition
from app.infrastructure.database.models import ExtractedFact, WorkflowState

# Default generic workflow used when a domain pack does not specify its own
GENERIC_WORKFLOW = WorkflowDefinition(
    workflow_id="generic_compliance_v1",
    name="Generic Compliance Intake",
    initial_state="intake",
    states=["intake", "collecting_documents", "under_review", "completed"],
    terminal_states=["completed"],
    transitions=[
        WorkflowTransition(
            from_state="intake",
            to_state="collecting_documents",
            event="start_document_collection",
            description="Begin collecting supporting compliance documents.",
        ),
        WorkflowTransition(
            from_state="collecting_documents",
            to_state="under_review",
            event="submit_for_review",
            description="Submit collected facts and documents for review.",
        ),
        WorkflowTransition(
            from_state="under_review",
            to_state="collecting_documents",
            event="request_more_info",
            description="Return to document collection when facts are incomplete or conflicting.",
        ),
        WorkflowTransition(
            from_state="under_review",
            to_state="completed",
            event="complete_case",
            description="Mark the compliance workflow complete.",
        ),
    ],
)


class WorkflowEngine:
    def initialize_for_case(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        case_id: uuid.UUID,
        domain: str,
        definition: WorkflowDefinition,
    ) -> WorkflowState:
        existing = session.execute(
            select(WorkflowState).where(WorkflowState.case_id == case_id)
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        state = WorkflowState(
            organization_id=organization_id,
            case_id=case_id,
            domain=domain,
            workflow_id=definition.workflow_id,
            current_state=definition.initial_state,
            previous_state=None,
            state_version=1,
            history_json={
                "entries": [
                    {
                        "event": "initialized",
                        "from_state": None,
                        "to_state": definition.initial_state,
                        "actor": "system",
                        "timestamp": datetime.now(UTC).isoformat(),
                    }
                ]
            },
            context_json={},
        )
        session.add(state)
        session.flush()
        return state

    def get_state(
        self,
        session: Session,
        *,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> WorkflowState:
        state = session.execute(
            select(WorkflowState).where(
                WorkflowState.case_id == case_id,
                WorkflowState.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if state is None:
            raise NotFoundError(f"Workflow state not found for case {case_id}")
        return state

    def transition(
        self,
        session: Session,
        *,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
        event: str,
        definition: WorkflowDefinition,
        actor: str = "system",
        context_update: dict[str, Any] | None = None,
    ) -> WorkflowState:
        state = self.get_state(session, case_id=case_id, organization_id=organization_id)
        allowed = [
            t
            for t in definition.transitions
            if t.from_state == state.current_state and t.event == event
        ]
        if not allowed:
            raise WorkflowTransitionError(
                f"Transition event '{event}' is not permitted from state '{state.current_state}' "
                f"in workflow '{definition.workflow_id}'",
                details={
                    "current_state": state.current_state,
                    "event": event,
                    "allowed_events": [
                        t.event
                        for t in definition.transitions
                        if t.from_state == state.current_state
                    ],
                },
            )
        chosen = allowed[0]

        if chosen.required_facts:
            present_keys = {
                f.fact_key
                for f in session.execute(
                    select(ExtractedFact).where(
                        ExtractedFact.case_id == case_id,
                        ExtractedFact.organization_id == organization_id,
                    )
                )
                .scalars()
                .all()
                if f.status in {"user_confirmed", "document_supported"}
            }
            missing = [k for k in chosen.required_facts if k not in present_keys]
            if missing:
                raise WorkflowTransitionError(
                    f"Cannot execute '{event}': missing confirmed/supported facts {missing}",
                    details={"missing_facts": missing},
                )

        prev_state = state.current_state
        state.previous_state = prev_state
        state.current_state = chosen.to_state
        state.state_version += 1

        history = dict(state.history_json or {})
        entries = list(history.get("entries", []))
        entries.append(
            {
                "event": event,
                "from_state": prev_state,
                "to_state": chosen.to_state,
                "actor": actor,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
        history["entries"] = entries
        state.history_json = history

        if context_update:
            ctx = dict(state.context_json or {})
            ctx.update(context_update)
            state.context_json = ctx

        session.flush()
        return state
