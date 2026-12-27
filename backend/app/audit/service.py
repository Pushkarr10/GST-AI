"""Append-only audit event recording service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import AuditEvent
from app.infrastructure.logging import get_request_id, redact_sensitive


class AuditService:
    @staticmethod
    def record(
        session: Session,
        *,
        event_type: str,
        actor: str = "system",
        organization_id: uuid.UUID | None = None,
        case_id: uuid.UUID | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            organization_id=organization_id,
            case_id=case_id,
            actor=actor,
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=get_request_id(),
            payload_json=redact_sensitive(payload or {}),
        )
        session.add(event)
        session.flush()
        return event

    @staticmethod
    def list_for_case(
        session: Session,
        *,
        case_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(
                AuditEvent.case_id == case_id,
                AuditEvent.organization_id == organization_id,
            )
            .order_by(AuditEvent.created_at.asc())
        )
        return list(session.execute(stmt).scalars().all())
