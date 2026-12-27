"""Case management service enforcing organization-level isolation and resumability."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import AuditService
from app.core.exceptions import NotFoundError
from app.core.interfaces import WorkflowDefinition
from app.core.schemas import CaseStatus
from app.infrastructure.database.models import (
    Case,
    Citation,
    Conversation,
    Document,
    ExtractedFact,
    GeneratedArtifact,
    Organization,
)
from app.workflows import GENERIC_WORKFLOW, WorkflowEngine


class CaseService:
    def __init__(self, workflow_engine: WorkflowEngine | None = None) -> None:
        self._workflows = workflow_engine or WorkflowEngine()

    def create_case(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        domain: str,
        title: str,
        description: str | None = None,
        created_by_user_id: uuid.UUID | None = None,
        workflow_definition: WorkflowDefinition | None = None,
        actor: str = "system",
        metadata: dict[str, Any] | None = None,
    ) -> Case:
        org = session.get(Organization, organization_id)
        if org is None:
            raise NotFoundError(f"Organization {organization_id} not found")

        case = Case(
            organization_id=organization_id,
            created_by_user_id=created_by_user_id,
            domain=domain,
            title=title,
            description=description,
            status=CaseStatus.OPEN,
            metadata_json=metadata or {},
        )
        session.add(case)
        session.flush()

        wf_def = workflow_definition or GENERIC_WORKFLOW
        self._workflows.initialize_for_case(
            session,
            organization_id=organization_id,
            case_id=case.id,
            domain=domain,
            definition=wf_def,
        )
        AuditService.record(
            session,
            event_type="case.created",
            actor=actor,
            organization_id=organization_id,
            case_id=case.id,
            entity_type="case",
            entity_id=str(case.id),
            payload={"domain": domain, "title": title, "workflow_id": wf_def.workflow_id},
        )
        return case

    def get_case(
        self,
        session: Session,
        *,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> Case:
        case = session.execute(
            select(Case).where(
                Case.id == case_id,
                Case.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if case is None:
            raise NotFoundError(f"Case {case_id} not found")
        return case

    def list_cases(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        domain: str | None = None,
        limit: int = 50,
    ) -> list[Case]:
        stmt = select(Case).where(Case.organization_id == organization_id)
        if domain:
            stmt = stmt.where(Case.domain == domain)
        stmt = stmt.order_by(Case.updated_at.desc()).limit(limit)
        return list(session.execute(stmt).scalars().all())

    def get_resumable_snapshot(
        self,
        session: Session,
        *,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> dict[str, Any]:
        """Return full resumable state of a case including docs, facts, chats, citations."""
        case = self.get_case(session, case_id=case_id, organization_id=organization_id)
        conversations = list(
            session.execute(
                select(Conversation)
                .where(
                    Conversation.case_id == case_id,
                    Conversation.organization_id == organization_id,
                )
                .order_by(Conversation.created_at.asc())
            )
            .scalars()
            .all()
        )
        documents = list(
            session.execute(
                select(Document)
                .where(
                    Document.case_id == case_id,
                    Document.organization_id == organization_id,
                )
                .order_by(Document.created_at.asc())
            )
            .scalars()
            .all()
        )
        facts = list(
            session.execute(
                select(ExtractedFact)
                .where(
                    ExtractedFact.case_id == case_id,
                    ExtractedFact.organization_id == organization_id,
                )
                .order_by(ExtractedFact.created_at.asc())
            )
            .scalars()
            .all()
        )
        citations = list(
            session.execute(
                select(Citation)
                .where(
                    Citation.case_id == case_id,
                    Citation.organization_id == organization_id,
                )
                .order_by(Citation.created_at.asc())
            )
            .scalars()
            .all()
        )
        artifacts = list(
            session.execute(
                select(GeneratedArtifact)
                .where(
                    GeneratedArtifact.case_id == case_id,
                    GeneratedArtifact.organization_id == organization_id,
                )
                .order_by(GeneratedArtifact.created_at.asc())
            )
            .scalars()
            .all()
        )
        audit_events = AuditService.list_for_case(
            session, case_id=case_id, organization_id=organization_id
        )
        return {
            "case": case,
            "workflow_state": case.workflow_state,
            "conversations": conversations,
            "documents": documents,
            "facts": facts,
            "citations": citations,
            "artifacts": artifacts,
            "audit_events": audit_events,
        }
