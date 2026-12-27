"""Configuration-driven provider factory container."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.core.exceptions import ValidationError
from app.core.interfaces import (
    EmbeddingProvider,
    FileStorageProvider,
    LLMProvider,
    OCRProvider,
    STTProvider,
    TTSProvider,
)
from app.core.schemas import ProviderHealth
from app.infrastructure.providers.embeddings import (
    MockEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    SentenceTransformersEmbeddingProvider,
)
from app.infrastructure.providers.llm import (
    MockLLMProvider,
    OllamaLLMProvider,
    OpenAICompatibleLLMProvider,
)
from app.infrastructure.providers.ocr import MockOCRProvider, TesseractOCRProvider
from app.infrastructure.providers.voice import (
    FasterWhisperSTTProvider,
    MockSTTProvider,
    MockTTSProvider,
)
from app.infrastructure.storage import LocalFileStorageProvider


def build_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "mock":
        return MockLLMProvider(model_name=settings.llm_model)
    if settings.llm_provider == "ollama":
        return OllamaLLMProvider(
            base_url=settings.ollama_base_url,
            model_name=settings.ollama_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    if settings.llm_provider == "openai_compatible":
        key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
        return OpenAICompatibleLLMProvider(
            base_url=settings.llm_api_base_url,
            api_key=key,
            model_name=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )
    raise ValidationError(f"Unsupported LLM_PROVIDER: {settings.llm_provider}")


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "mock":
        return MockEmbeddingProvider(
            model_name=f"mock-hash-{settings.embedding_dimension}",
            model_version=settings.embedding_model_version,
            dimension=settings.embedding_dimension,
        )
    if settings.embedding_provider == "sentence_transformers":
        return SentenceTransformersEmbeddingProvider(
            model_name=settings.embedding_model,
            model_version=settings.embedding_model_version,
            dimension=settings.embedding_dimension,
        )
    if settings.embedding_provider == "openai_compatible":
        key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else None
        return OpenAICompatibleEmbeddingProvider(
            base_url=settings.embedding_api_base_url,
            api_key=key,
            model_name=settings.embedding_model,
            model_version=settings.embedding_model_version,
            dimension=settings.embedding_dimension,
            timeout_seconds=settings.embedding_timeout_seconds,
        )
    raise ValidationError(f"Unsupported EMBEDDING_PROVIDER: {settings.embedding_provider}")


def build_stt_provider(settings: Settings) -> STTProvider:
    if settings.stt_provider == "mock":
        return MockSTTProvider()
    if settings.stt_provider == "faster_whisper":
        return FasterWhisperSTTProvider(
            model_size=settings.stt_model,
            device=settings.stt_device,
            compute_type=settings.stt_compute_type,
        )
    raise ValidationError(f"Unsupported STT_PROVIDER: {settings.stt_provider}")


def build_tts_provider(settings: Settings) -> TTSProvider:
    if settings.tts_provider == "mock":
        return MockTTSProvider(
            default_voice=settings.tts_default_voice,
            default_format=settings.tts_default_format,
        )
    raise ValidationError(f"Unsupported TTS_PROVIDER: {settings.tts_provider}")


def build_ocr_provider(settings: Settings) -> OCRProvider:
    if settings.ocr_provider == "mock":
        return MockOCRProvider()
    if settings.ocr_provider == "tesseract":
        return TesseractOCRProvider(
            tesseract_cmd=settings.tesseract_cmd,
            default_languages=settings.ocr_languages,
        )
    raise ValidationError(f"Unsupported OCR_PROVIDER: {settings.ocr_provider}")


def build_storage_provider(settings: Settings) -> FileStorageProvider:
    if settings.storage_backend == "local":
        return LocalFileStorageProvider(settings.resolve_storage_root())
    raise ValidationError(f"Unsupported STORAGE_BACKEND: {settings.storage_backend}")


@dataclass
class ProviderBundle:
    """Container holding instantiated providers for the app lifecycle."""

    llm: LLMProvider
    embeddings: EmbeddingProvider
    stt: STTProvider
    tts: TTSProvider
    ocr: OCRProvider
    storage: FileStorageProvider

    def health_checks(self) -> dict[str, ProviderHealth]:
        return {
            "llm": self.llm.health_check(),
            "embeddings": self.embeddings.health_check(),
            "stt": self.stt.health_check(),
            "tts": self.tts.health_check(),
            "ocr": self.ocr.health_check(),
        }


def build_provider_bundle(settings: Settings) -> ProviderBundle:
    return ProviderBundle(
        llm=build_llm_provider(settings),
        embeddings=build_embedding_provider(settings),
        stt=build_stt_provider(settings),
        tts=build_tts_provider(settings),
        ocr=build_ocr_provider(settings),
        storage=build_storage_provider(settings),
    )
