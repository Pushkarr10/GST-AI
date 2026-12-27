"""External AI provider implementations and configuration-based factory."""

from app.infrastructure.providers.embeddings import (
    MockEmbeddingProvider,
    OpenAICompatibleEmbeddingProvider,
    SentenceTransformersEmbeddingProvider,
)
from app.infrastructure.providers.factory import (
    ProviderBundle,
    build_embedding_provider,
    build_llm_provider,
    build_ocr_provider,
    build_provider_bundle,
    build_storage_provider,
    build_stt_provider,
    build_tts_provider,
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

__all__ = [
    "FasterWhisperSTTProvider",
    "MockEmbeddingProvider",
    "MockLLMProvider",
    "MockOCRProvider",
    "MockSTTProvider",
    "MockTTSProvider",
    "OllamaLLMProvider",
    "OpenAICompatibleEmbeddingProvider",
    "OpenAICompatibleLLMProvider",
    "ProviderBundle",
    "SentenceTransformersEmbeddingProvider",
    "TesseractOCRProvider",
    "build_embedding_provider",
    "build_llm_provider",
    "build_ocr_provider",
    "build_provider_bundle",
    "build_storage_provider",
    "build_stt_provider",
    "build_tts_provider",
]
