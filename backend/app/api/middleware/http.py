"""HTTP request-ID/timing middleware and safe global exception handlers."""

from __future__ import annotations

import contextlib
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.exceptions import AppError
from app.core.schemas import ErrorResponse
from app.infrastructure.logging import get_logger, get_request_id, set_request_id

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        token = set_request_id(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            response.headers["X-Request-Id"] = req_id
            response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
            logger.info(
                "http.request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "latency_ms": elapsed_ms,
                },
            )
            return response
        finally:
            # Avoid leaking context across reused tasks
            with contextlib.suppress(Exception):
                set_request_id(token.old_value if isinstance(token.old_value, str) else "-")


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers that never leak internal tracebacks."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "app.error",
            extra={
                "error_code": exc.error_code,
                "category": exc.category,
                "http_status": exc.http_status,
                "error_message": exc.message,
            },
        )
        body = ErrorResponse(
            error_code=exc.error_code,
            category=exc.category,
            message=exc.message,
            request_id=get_request_id(),
            details=exc.details,
        )
        return JSONResponse(status_code=exc.http_status, content=body.model_dump())

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="request_validation_error",
            category="validation",
            message="Request payload failed validation",
            request_id=get_request_id(),
            details={"errors": exc.errors()},
        )
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception) -> JSONResponse:
        # Log full traceback server-side only; return generic error to client.
        logger.exception("unhandled.exception", extra={"exception_type": type(exc).__name__})
        body = ErrorResponse(
            error_code="internal_error",
            category="system",
            message="An internal error occurred. Reference the request_id when contacting support.",
            request_id=get_request_id(),
        )
        return JSONResponse(status_code=500, content=body.model_dump())
