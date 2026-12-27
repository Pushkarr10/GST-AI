"""Initialize database schema (runs Alembic upgrade head on PostgreSQL, create_all on SQLite)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.config import get_settings  # noqa: E402
from app.infrastructure.database import (  # noqa: E402
    build_engine,
    check_database_health,
    init_sqlite_schema,
)


def main() -> int:
    settings = get_settings()
    if settings.is_postgres:
        print(
            f"Running Alembic migrations against PostgreSQL: {settings.database_url.split('@')[-1]}"
        )
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(BACKEND),
            check=False,
        )
        if result.returncode != 0:
            return result.returncode
    else:
        print(f"Initializing SQLite database: {settings.database_url}")
        engine = build_engine(settings)
        init_sqlite_schema(engine)

    engine = build_engine(settings)
    print("Database health:", check_database_health(engine))
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
