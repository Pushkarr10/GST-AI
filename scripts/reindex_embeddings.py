"""Explicit embedding reindex script for model/version changes.

Usage:
    python scripts/reindex_embeddings.py [--domain <domain_id>]

Note: Changing embedding DIMENSION on PostgreSQL additionally requires an Alembic
migration altering the `vector(N)` column and rebuilding its HNSW index.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings  # noqa: E402
from app.infrastructure.database import (  # noqa: E402
    build_engine,
    create_session_factory,
    unit_of_work,
)
from app.infrastructure.providers import build_embedding_provider  # noqa: E402
from app.rag.indexing import EmbeddingIndexer  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reindex knowledge chunks with active embedding provider."
    )
    parser.add_argument("--domain", default=None, help="Optional domain ID to restrict reindexing.")
    args = parser.parse_args()

    settings = get_settings()
    provider = build_embedding_provider(settings)
    engine = build_engine(settings)
    session_factory = create_session_factory(engine)
    indexer = EmbeddingIndexer()

    with unit_of_work(session_factory) as session:
        summary = indexer.reindex_all_knowledge_sources(session, provider, domain=args.domain)
    print(json.dumps(summary, indent=2))
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
