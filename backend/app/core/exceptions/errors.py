"""Categorized exception hierarchy mapped cleanly to HTTP status codes.

Internal tracebacks are logged server-side and never exposed to API clients.
"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application exception with stable error code and HTTP status."""

    error_code: str = "internal_error"
    http_status: int = 500
    category: str = "system"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        http_status: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        if http_status is not None:
            self.http_status = http_status
        self.details = details or {}


class ValidationError(AppError):
    error_code = "validation_error"
    http_status = 422
    category = "validation"


class NotFoundError(AppError):
    error_code = "not_found"
    http_status = 404
    category = "resource"


class ConflictError(AppError):
    error_code = "conflict"
    http_status = 409
    category = "resource"


class SecurityError(AppError):
    error_code = "security_violation"
    http_status = 403
    category = "security"


class ProviderError(AppError):
    error_code = "provider_error"
    http_status = 502
    category = "provider"


class ProviderUnavailableError(ProviderError):
    error_code = "provider_unavailable"
    http_status = 503
    category = "provider"


class EmbeddingDimensionMismatchError(ValidationError):
    error_code = "embedding_dimension_mismatch"
    http_status = 400
    category = "embeddings"


class DocumentProcessingError(AppError):
    error_code = "document_processing_error"
    http_status = 422
    category = "document"


class WorkflowTransitionError(ConflictError):
    error_code = "invalid_workflow_transition"
    http_status = 409
    category = "workflow"


class DomainPackError(AppError):
    error_code = "domain_pack_error"
    http_status = 400
    category = "domain"
