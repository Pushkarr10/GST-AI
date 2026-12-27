"""Synchronous, minimal in-process event bus (no Kafka/Redis required)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class DomainEvent:
    event_type: str
    payload: dict[str, Any]
    organization_id: uuid.UUID | None = None
    case_id: uuid.UUID | None = None
    actor: str = "system"
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


EventHandler = Callable[[DomainEvent], None]


class EventBus:
    """Simple publish/subscribe bus scoped to an application instance."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        for handler in self._handlers.get(event.event_type, ()):
            handler(event)
        for handler in self._handlers.get("*", ()):
            handler(event)
