"""Shared retry helper for transient external provider errors."""

from __future__ import annotations

from collections.abc import Callable

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

_TRANSIENT_HTTP_ERRORS = (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError)


def call_with_retry[T](fn: Callable[[], T], *, max_retries: int = 2) -> T:
    """Execute a provider HTTP call with bounded exponential backoff on transient failures."""
    attempts = max(1, max_retries + 1)

    @retry(
        reraise=True,
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4.0),
        retry=retry_if_exception_type(_TRANSIENT_HTTP_ERRORS),
    )
    def _wrapped() -> T:
        return fn()

    return _wrapped()
