"""LLM providers: mock (deterministic tests), Ollama (local), OpenAI-compatible (hosted)."""

from __future__ import annotations

import json
import time

import httpx

from app.core.exceptions import ProviderError, ProviderUnavailableError
from app.core.interfaces import LLMMessage, LLMProvider, LLMResponse
from app.core.schemas import ProviderHealth, ProviderMetadata, UsageMetadata
from app.infrastructure.providers.retry import call_with_retry


class MockLLMProvider(LLMProvider):
    """Deterministic mock LLM for local dev and automated tests. Always flagged is_mock=True."""

    def __init__(self, model_name: str = "mock-llm-v1") -> None:
        self.provider_name = "mock"
        self.model_name = model_name
        self.is_mock = True

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> LLMResponse:
        start = time.perf_counter()
        user_msg = next((m.content for m in reversed(messages) if m.role == "user"), "")
        if json_mode:
            content = json.dumps(
                {
                    "mock": True,
                    "note": "MockLLMProvider output — no real LLM inference occurred.",
                    "facts": [],
                }
            )
        else:
            snippet = user_msg.strip().splitlines()[0][:240] if user_msg.strip() else ""
            content = (
                "[MOCK RESPONSE — NO REAL LLM INFERENCE OCCURRED] "
                f"Based strictly on the provided context for query: '{snippet}'. "
                "See attached source citations for verified excerpts."
            )
        elapsed_ms = (time.perf_counter() - start) * 1000
        input_tokens = sum(len(m.content.split()) for m in messages)
        output_tokens = len(content.split())
        return LLMResponse(
            content=content,
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model=self.model_name,
                is_mock=True,
                extra={"temperature": temperature, "max_tokens": max_tokens},
            ),
            usage=UsageMetadata(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=input_tokens + output_tokens,
                latency_ms=round(elapsed_ms, 2),
                cost_usd=0.0,
            ),
            finish_reason="stop",
        )

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name="llm",
            provider=self.provider_name,
            available=True,
            is_mock=True,
            status="healthy",
            detail="Deterministic mock LLM active (no external API required).",
            metadata={"model": self.model_name},
        )


class OllamaLLMProvider(LLMProvider):
    """Optional local LLM adapter speaking directly to Ollama's HTTP API."""

    def __init__(
        self,
        *,
        base_url: str,
        model_name: str,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        self.provider_name = "ollama"
        self.model_name = model_name
        self.is_mock = False
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_seconds
        self._max_retries = max_retries

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> LLMResponse:
        payload: dict[str, object] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_mode:
            payload["format"] = "json"

        start = time.perf_counter()
        try:

            def _post() -> httpx.Response:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(f"{self._base_url}/api/chat", json=payload)
                    resp.raise_for_status()
                    return resp

            resp = call_with_retry(_post, max_retries=self._max_retries)
            data = resp.json()
        except httpx.ConnectError as exc:
            raise ProviderUnavailableError(f"Ollama is not reachable at {self._base_url}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama request failed: {type(exc).__name__}") from exc

        elapsed_ms = (time.perf_counter() - start) * 1000
        content = data.get("message", {}).get("content", "")
        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")
        return LLMResponse(
            content=content,
            metadata=ProviderMetadata(provider=self.provider_name, model=self.model_name),
            usage=UsageMetadata(
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=(in_tok + out_tok)
                if in_tok is not None and out_tok is not None
                else None,
                latency_ms=round(elapsed_ms, 2),
            ),
            finish_reason=data.get("done_reason"),
        )

    def health_check(self) -> ProviderHealth:
        try:
            with httpx.Client(timeout=3.0) as client:
                resp = client.get(f"{self._base_url}/api/tags")
                resp.raise_for_status()
                models = [m.get("name") for m in resp.json().get("models", [])]
            return ProviderHealth(
                name="llm",
                provider=self.provider_name,
                available=True,
                is_mock=False,
                status="healthy",
                detail=f"Connected to Ollama at {self._base_url}",
                metadata={"model": self.model_name, "installed_models": models},
            )
        except Exception as exc:
            return ProviderHealth(
                name="llm",
                provider=self.provider_name,
                available=False,
                is_mock=False,
                status="unavailable",
                detail=f"Ollama unreachable at {self._base_url} ({type(exc).__name__})",
                metadata={"model": self.model_name},
            )


class OpenAICompatibleLLMProvider(LLMProvider):
    """Adapter for hosted OpenAI-compatible chat-completion APIs.

    Does NOT crash at startup when the API key is missing; reports unavailable cleanly.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model_name: str,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        self.provider_name = "openai_compatible"
        self.model_name = model_name
        self.is_mock = False
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._max_retries = max_retries

    def _require_key(self) -> str:
        if not self._api_key:
            raise ProviderUnavailableError(
                "LLM_API_KEY is not configured for openai_compatible provider"
            )
        return self._api_key

    def generate(
        self,
        messages: list[LLMMessage],
        *,
        temperature: float = 0.1,
        max_tokens: int = 1024,
        json_mode: bool = False,
    ) -> LLMResponse:
        api_key = self._require_key()
        payload: dict[str, object] = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        start = time.perf_counter()
        try:

            def _post() -> httpx.Response:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(
                        f"{self._base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {api_key}"},
                        json=payload,
                    )
                    resp.raise_for_status()
                    return resp

            resp = call_with_retry(_post, max_retries=self._max_retries)
            data = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError(f"Hosted LLM request failed: {type(exc).__name__}") from exc

        elapsed_ms = (time.perf_counter() - start) * 1000
        choice = data["choices"][0]
        usage = data.get("usage") or {}
        return LLMResponse(
            content=choice["message"]["content"],
            metadata=ProviderMetadata(provider=self.provider_name, model=self.model_name),
            usage=UsageMetadata(
                input_tokens=usage.get("prompt_tokens"),
                output_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
                latency_ms=round(elapsed_ms, 2),
            ),
            finish_reason=choice.get("finish_reason"),
        )

    def health_check(self) -> ProviderHealth:
        if not self._api_key:
            return ProviderHealth(
                name="llm",
                provider=self.provider_name,
                available=False,
                is_mock=False,
                status="unavailable",
                detail="LLM_API_KEY is missing; provider cannot accept live requests.",
                metadata={"model": self.model_name},
            )
        return ProviderHealth(
            name="llm",
            provider=self.provider_name,
            available=True,
            is_mock=False,
            status="healthy",
            detail="API key configured (live connectivity verified on request).",
            metadata={"model": self.model_name, "base_url": self._base_url},
        )
