# ADR-002: Protocol-Based Provider Abstractions

- **Status**: Accepted
- **Context**: External AI services (LLM, embeddings, STT, TTS, OCR, storage, vector store) will evolve across local models (Ollama, faster-whisper, sentence-transformers, Tesseract) and hosted APIs.
- **Decision**: Define runtime-checkable Python `Protocol` interfaces in `app/core/interfaces/providers.py`, select implementations via Pydantic `Settings`, and enforce safe startup when optional keys or binaries are missing.
- **Consequences**: Zero vendor SDK sprawl across services; full testability without paid API keys; honest health checks and mock labeling (`is_mock=True`).
