# Local Development Guide (Windows PowerShell)

## 1. Environment Variables

```powershell
Copy-Item .env.example .env
```

All providers default to `mock` so the entire API and test suite run without paid API keys.

## 2. Running with Docker Compose

```powershell
docker compose up --build -d
docker compose logs -f api
```

Stop services (keeping persistent Postgres and file-storage volumes intact):

```powershell
docker compose down
```

Restart and verify persistence:

```powershell
docker compose up -d
Invoke-RestMethod http://localhost:8000/api/v1/health
```

### Optional Local Ollama Profile

```powershell
docker compose --profile ollama up -d
# Pull a model once:
docker compose exec ollama ollama pull llama3.1:8b
```

Set in `.env`:

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=llama3.1:8b
```

## 3. Running Locally Without Docker (Python venv)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# Optional extras:
# python -m pip install -e ".[embeddings]"   # sentence-transformers + numpy
# python -m pip install -e ".[ocr]"          # pytesseract (also install Tesseract binary + mar language data)
# python -m pip install -e ".[voice]"        # faster-whisper
```

## 4. Database Initialization & Reindexing

Fresh PostgreSQL database:

```powershell
Push-Location backend
python -m alembic upgrade head
Pop-Location
```

Changing embedding **model or version** (same dimension):

```powershell
python scripts/reindex_embeddings.py
```

Changing embedding **dimension** (e.g. 384 -> 1024 for `BAAI/bge-m3`):

1. Create a new Alembic migration altering `knowledge_chunks.embedding` (and `document_chunks.embedding`) to `vector(1024)` and rebuilding `ix_knowledge_chunks_embedding_hnsw`.
2. Update `EMBEDDING_MODEL`, `EMBEDDING_MODEL_VERSION`, and `EMBEDDING_DIMENSION` in `.env`.
3. Run `alembic upgrade head` followed by `python scripts/reindex_embeddings.py`.

## 5. Verification Commands

```powershell
python -m pytest -v
python scripts/smoke_test.py
python -m ruff check backend domain_packs scripts
python -m mypy backend/app domain_packs/gst
```
