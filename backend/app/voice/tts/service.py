"""Independent TTS service supporting per-language provider routing."""

from __future__ import annotations

from app.core.interfaces import TTSProvider, TTSResult


class TTSService:
    """Routes synthesis requests to a language-specific TTSProvider when registered."""

    def __init__(
        self,
        default_provider: TTSProvider,
        *,
        language_providers: dict[str, TTSProvider] | None = None,
    ) -> None:
        self._default_provider = default_provider
        self._language_providers: dict[str, TTSProvider] = {
            k.lower(): v for k, v in (language_providers or {}).items()
        }

    def register_language_provider(self, language: str, provider: TTSProvider) -> None:
        self._language_providers[language.lower()] = provider

    def get_provider_for_language(self, language: str) -> TTSProvider:
        lang = language.lower()
        if lang in self._language_providers:
            return self._language_providers[lang]
        base_lang = lang.split("-", 1)[0]
        if base_lang in self._language_providers:
            return self._language_providers[base_lang]
        return self._default_provider

    def synthesize(
        self,
        text: str,
        *,
        language: str = "en",
        voice: str | None = None,
        audio_format: str = "wav",
    ) -> TTSResult:
        provider = self.get_provider_for_language(language)
        return provider.synthesize(
            text,
            language=language,
            voice=voice,
            audio_format=audio_format,
        )
