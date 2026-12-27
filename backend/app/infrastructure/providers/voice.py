"""Speech providers (STT and TTS kept strictly decoupled)."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

from app.core.exceptions import ProviderError, ProviderUnavailableError
from app.core.interfaces import STTProvider, STTResult, TTSProvider, TTSResult
from app.core.schemas import ProviderHealth, ProviderMetadata


class MockSTTProvider(STTProvider):
    """Mock speech-to-text provider for offline testing. Never claims real ASR ran."""

    def __init__(self) -> None:
        self.provider_name = "mock"
        self.is_mock = True

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language_hint: str | None = None,
    ) -> STTResult:
        start = time.perf_counter()
        if not audio_bytes:
            raise ProviderError("Cannot transcribe empty audio payload")
        elapsed_ms = (time.perf_counter() - start) * 1000
        return STTResult(
            text="[MOCK TRANSCRIPT — NO REAL ASR EXECUTED]",
            language=language_hint or "en",
            language_confidence=0.0,
            duration_seconds=None,
            processing_time_ms=round(elapsed_ms, 2),
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model="mock-stt-v1",
                is_mock=True,
                extra={"filename": filename, "byte_length": len(audio_bytes)},
            ),
        )

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name="stt",
            provider=self.provider_name,
            available=True,
            is_mock=True,
            status="healthy",
            detail="Mock STT provider active (multilingual ASR quality not verified).",
        )


class FasterWhisperSTTProvider(STTProvider):
    """Optional local faster-whisper adapter accommodating Marathi, English, and code-switching."""

    def __init__(
        self,
        *,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> None:
        self.provider_name = "faster_whisper"
        self.is_mock = False
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ProviderUnavailableError(
                "faster-whisper is not installed. Install with pip install '.[voice]'"
            ) from exc
        self._model = WhisperModel(
            self._model_size,
            device=self._device,
            compute_type=self._compute_type,
        )
        return self._model

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.wav",
        language_hint: str | None = None,
    ) -> STTResult:
        if not audio_bytes:
            raise ProviderError("Cannot transcribe empty audio payload")
        model = self._load_model()
        suffix = Path(filename).suffix or ".wav"
        start = time.perf_counter()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
            tmp.write(audio_bytes)
            tmp.flush()
            segments, info = model.transcribe(
                tmp.name,
                language=language_hint,
                beam_size=5,
            )
            transcript = " ".join(seg.text.strip() for seg in segments).strip()
        elapsed_ms = (time.perf_counter() - start) * 1000
        return STTResult(
            text=transcript,
            language=getattr(info, "language", language_hint),
            language_confidence=getattr(info, "language_probability", None),
            duration_seconds=getattr(info, "duration", None),
            processing_time_ms=round(elapsed_ms, 2),
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model=self._model_size,
                is_mock=False,
                extra={"device": self._device, "compute_type": self._compute_type},
            ),
        )

    def health_check(self) -> ProviderHealth:
        installed = importlib.util.find_spec("faster_whisper") is not None
        return ProviderHealth(
            name="stt",
            provider=self.provider_name,
            available=installed,
            is_mock=False,
            status="healthy" if installed else "unavailable",
            detail=(
                "faster-whisper installed (model loads lazily on first call)."
                if installed
                else "faster-whisper package is not installed."
            ),
            metadata={"model": self._model_size, "device": self._device},
        )


class MockTTSProvider(TTSProvider):
    """Independent mock TTS returning a tiny valid silent WAV payload."""

    def __init__(self, *, default_voice: str = "default", default_format: str = "wav") -> None:
        self.provider_name = "mock"
        self.is_mock = True
        self._default_voice = default_voice
        self._default_format = default_format

    @staticmethod
    def _silent_wav(duration_ms: int = 100, sample_rate: int = 16000) -> bytes:
        buf = io.BytesIO()
        n_frames = int(sample_rate * duration_ms / 1000)
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(b"\x00\x00" * n_frames)
        return buf.getvalue()

    def synthesize(
        self,
        text: str,
        *,
        language: str = "en",
        voice: str | None = None,
        audio_format: str = "wav",
    ) -> TTSResult:
        start = time.perf_counter()
        if not text.strip():
            raise ProviderError("Cannot synthesize empty text")
        chosen_voice = voice or self._default_voice
        chosen_format = audio_format or self._default_format
        audio = self._silent_wav()
        elapsed_ms = (time.perf_counter() - start) * 1000
        return TTSResult(
            audio_bytes=audio,
            language=language,
            voice=chosen_voice,
            audio_format=chosen_format,
            status="mock_synthesized",
            processing_time_ms=round(elapsed_ms, 2),
            metadata=ProviderMetadata(
                provider=self.provider_name,
                model="mock-tts-v1",
                is_mock=True,
                extra={"note": "Silent placeholder WAV; no real speech synthesis executed."},
            ),
        )

    def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            name="tts",
            provider=self.provider_name,
            available=True,
            is_mock=True,
            status="healthy",
            detail="Mock TTS provider active (returns silent WAV placeholder).",
        )
