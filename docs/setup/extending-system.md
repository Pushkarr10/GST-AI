# Extending the Platform

## Adding a New AI Provider

1. Review the relevant protocol in `backend/app/core/interfaces/providers.py` (`LLMProvider`, `EmbeddingProvider`, `STTProvider`, `TTSProvider`, `OCRProvider`, `FileStorageProvider`, or `VectorStoreProvider`).
2. Create an adapter class in `backend/app/infrastructure/providers/` implementing:
   - The protocol methods with timeouts and bounded retries (use `call_with_retry` from `retry.py` for HTTP calls).
   - `health_check()` returning a truthful `ProviderHealth` (never crash app startup if a key or binary is missing).
   - `is_mock = False` for real providers.
   - Explicit `ProviderUnavailableError` when invoked while unconfigured.
3. Add the provider option to `Settings` in `backend/app/config.py`.
4. Wire it in `backend/app/infrastructure/providers/factory.py`.
5. Add unit tests covering protocol conformance, unavailable status, and error mapping.

## Adding a New Domain Pack (Layer B)

No changes to Layer A (`backend/app/`) are required.

1. Create `domain_packs/<domain_id>/`:
   - `manifest.yaml` (matching `DomainManifest`)
   - `schemas/` (Pydantic v2 fact schema)
   - `rules/` (domain validators)
   - `knowledge/` (knowledge source references)
   - `workflows/` (`WorkflowDefinition` with explicit transitions and optional `required_facts`)
   - `prompts/` (domain-specific prompt templates, e.g. `rag_system`)
   - `outputs/` (output generator specs/builders)
   - `__init__.py` implementing `DomainPack` and exposing `get_domain_pack() -> DomainPack`.
2. Add `<domain_id>` to `ENABLED_DOMAIN_PACKS` in `.env` (e.g. `["gst","shop_act"]`).
3. Restart the app — `DomainPackRegistry` discovers and loads it automatically, exposing it at `GET /api/v1/domains/<domain_id>`.
4. Ingest domain knowledge sources using `domain: "<domain_id>"` so retrieval remains isolated from other domains.
