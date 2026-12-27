"""Lightweight internal event bus for audit and lifecycle hooks."""

from app.core.events.bus import DomainEvent, EventBus

__all__ = ["DomainEvent", "EventBus"]
