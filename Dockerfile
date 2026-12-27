# syntax=docker/dockerfile:1.7
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install minimal system deps (libpq for psycopg, optional tesseract-ocr when needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching
COPY pyproject.toml ./
RUN pip install --upgrade pip && \
    pip install .

# Copy application source and domain packs
COPY backend/ ./backend/
COPY domain_packs/ ./domain_packs/
COPY scripts/ ./scripts/

# Ensure storage directories exist and run as non-root user
RUN useradd --create-home --shell /bin/bash appuser && \
    mkdir -p /app/storage/uploads /app/storage/processed /app/storage/generated && \
    chown -R appuser:appuser /app

USER appuser

ENV PYTHONPATH=/app/backend:/app \
    STORAGE_ROOT=/app/storage \
    DOMAIN_PACKS_DIR=/app/domain_packs

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/health/live || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
