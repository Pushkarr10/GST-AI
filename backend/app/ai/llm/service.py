"""Thin LLM service wrapper adding structured logging and timing."""

from __future__ import annotations

import time

from app.core.interfaces import LLMMessage, LLMProvider, LLMResponse
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class LLMService:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return self._provider.provider_name

    @property
    def is_mock(self) -> bool:
        return self._provider.is_mock

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> LLMResponse:
        start = time.perf_counter()
        response = self._provider.generate(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.info(
            "llm.generate completed",
            extra={
                "provider": response.metadata.provider,
                "model": response.metadata.model,
                "is_mock": response.metadata.is_mock,
                "latency_ms": elapsed_ms,
                "total_tokens": response.usage.total_tokens,
            },
        )
        return response
