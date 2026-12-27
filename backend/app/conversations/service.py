"""Multi-turn conversation persistence service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.schemas import MessageRole
from app.infrastructure.database.models import Case, Conversation, Message


class ConversationService:
    def create_conversation(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        case_id: uuid.UUID,
        title: str | None = None,
        language: str = "en",
        metadata: dict[str, Any] | None = None,
    ) -> Conversation:
        case = session.get(Case, case_id)
        if case is None or case.organization_id != organization_id:
            raise NotFoundError(f"Case {case_id} not found")

        conv = Conversation(
            organization_id=organization_id,
            case_id=case_id,
            domain=case.domain,
            title=title or f"Conversation for {case.title}",
            language=language,
            metadata_json=metadata or {},
        )
        session.add(conv)
        session.flush()
        return conv

    def get_conversation(
        self,
        session: Session,
        *,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> Conversation:
        conv = session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.organization_id == organization_id,
            )
        ).scalar_one_or_none()
        if conv is None:
            raise NotFoundError(f"Conversation {conversation_id} not found")
        return conv

    def add_message(
        self,
        session: Session,
        *,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
        role: MessageRole,
        content: str,
        language: str | None = None,
        provider_name: str | None = None,
        is_mock: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        # Enforce organization isolation
        self.get_conversation(
            session, conversation_id=conversation_id, organization_id=organization_id
        )
        msg = Message(
            conversation_id=conversation_id,
            organization_id=organization_id,
            role=role,
            content=content,
            language=language,
            provider_name=provider_name,
            is_mock=is_mock,
            metadata_json=metadata or {},
        )
        session.add(msg)
        session.flush()
        return msg

    def list_messages(
        self,
        session: Session,
        *,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> list[Message]:
        self.get_conversation(
            session, conversation_id=conversation_id, organization_id=organization_id
        )
        stmt = (
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.organization_id == organization_id,
            )
            .order_by(Message.created_at.asc())
        )
        return list(session.execute(stmt).scalars().all())
