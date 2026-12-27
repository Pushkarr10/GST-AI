"""Categorized application exceptions."""

from app.core.exceptions.errors import (
    AppError,
    ConflictError,
    DocumentProcessingError,
    DomainPackError,
    EmbeddingDimensionMismatchError,
    NotFoundError,
    ProviderError,
    ProviderUnavailableError,
    SecurityError,
    ValidationError,
    WorkflowTransitionError,
)

__all__ = [
    "AppError",
    "ConflictError",
    "DocumentProcessingError",
    "DomainPackError",
    "EmbeddingDimensionMismatchError",
    "NotFoundError",
    "ProviderError",
    "ProviderUnavailableError",
    "SecurityError",
    "ValidationError",
    "WorkflowTransitionError",
]
