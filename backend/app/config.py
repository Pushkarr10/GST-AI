"""Application configuration loaded explicitly from environment variables.

No paid API key is required for startup or mock-provider tests.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed, validated runtime settings for the platform."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "MSME Compliance AI Platform"
    app_env: Literal["development", "testing", "staging", "production"] = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_json: bool = True
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://localhost:8000"]
    )

    # Database (PostgreSQL + pgvector in Docker/prod; SQLite allowed for local tests)
    database_url: str = (
        "postgresql+psycopg://compliance:change-me-local-only@localhost:5432/compliance_platform"
    )
    db_echo: bool = False
    db_pool_size: int = 5
    db_max_overflow: int = 10

    # File storage
    storage_backend: Literal["local"] = "local"
    storage_root: Path = Path("./storage")
    max_upload_size_mb: int = 25
    allowed_upload_extensions: list[str] = Field(
        default_factory=lambda: [
            ".pdf",
            ".docx",
            ".txt",
            ".md",
            ".png",
            ".jpg",
            ".jpeg",
            ".tiff",
        ]
    )

    # Domain packs
    domain_packs_dir: Path = Path("./domain_packs")
    enabled_domain_packs: list[str] = Field(default_factory=lambda: ["gst"])

    # LLM provider
    llm_provider: Literal["mock", "ollama", "openai_compatible"] = "mock"
    llm_model: str = "mock-llm-v1"
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    llm_api_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr | None = None

    # Embedding provider
    embedding_provider: Literal["mock", "sentence_transformers", "openai_compatible"] = "mock"
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_model_version: str = "1.0"
    embedding_dimension: int = 384
    embedding_timeout_seconds: float = 60.0
    embedding_api_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: SecretStr | None = None

    # Speech-to-text provider
    stt_provider: Literal["mock", "faster_whisper"] = "mock"
    stt_model: str = "small"
    stt_device: str = "cpu"
    stt_compute_type: str = "int8"

    # Text-to-speech provider
    tts_provider: Literal["mock"] = "mock"
    tts_default_voice: str = "default"
    tts_default_format: str = "wav"
    tts_language_providers: dict[str, str] = Field(default_factory=dict)

    # OCR provider
    ocr_provider: Literal["mock", "tesseract"] = "mock"
    ocr_languages: str = "eng+mar"
    tesseract_cmd: str | None = None

    # RAG settings
    rag_chunk_size: int = 800
    rag_chunk_overlap: int = 120
    rag_top_k: int = 5
    rag_rrf_k: int = 60
    rag_min_relevance_score: float = 0.0

    @field_validator("embedding_dimension")
    @classmethod
    def validate_embedding_dimension(cls, value: int) -> int:
        if value <= 0 or value > 4096:
            raise ValueError("embedding_dimension must be between 1 and 4096")
        return value

    @field_validator("rag_chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, value: int, info) -> int:
        chunk_size = info.data.get("rag_chunk_size", 800)
        if value < 0 or value >= chunk_size:
            raise ValueError("rag_chunk_overlap must be >= 0 and < rag_chunk_size")
        return value

    @field_validator("max_upload_size_mb")
    @classmethod
    def validate_upload_size(cls, value: int) -> int:
        if value <= 0 or value > 200:
            raise ValueError("max_upload_size_mb must be between 1 and 200")
        return value

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    def resolve_storage_root(self) -> Path:
        return self.storage_root.resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance. Clear via `get_settings.cache_clear()` in tests."""
    return Settings()
