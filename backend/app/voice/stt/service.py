"""Speech-to-text service decoupled from TTS."""

from __future__ import annotations

from app.core.interfaces import STTProvider, STTResult
from app.voice.language import detect_script_language


class STTService:
    def __init__(self, provider: STTProvider) -> None:
        self._provider = provider

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language_hint: str | None = None,
    ) -> STTResult:
        result = self._provider.transcribe(
            audio_bytes, filename=filename, language_hint=language_hint
        )
        # If provider returned no language, infer script hint from text
        if result.language is None and result.text and not result.metadata.is_mock:
            detected = detect_script_language(result.text)
            return STTResult(
                text=result.text,
                language=detected.language,
                language_confidence=detected.confidence,
                duration_seconds=result.duration_seconds,
                processing_time_ms=result.processing_time_ms,
                metadata=result.metadata,
            )
        return result
