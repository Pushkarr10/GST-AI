"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app import __version__
from app.core.schemas import HealthResponse
from app.dependencies import AppContainer, get_container
from app.infrastructure.database import check_database_health

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("", response_model=HealthResponse)
@router.get("/ready", response_model=HealthResponse)
def readiness(container: AppContainer = Depends(get_container)) -> HealthResponse:
    db_health = check_database_health(container.engine)
    provider_health = container.providers.health_checks()
    overall = "healthy" if db_health["status"] == "healthy" else "degraded"
    return HealthResponse(
        status=overall,
        app_name=container.settings.app_name,
        version=__version__,
        database=db_health,
        providers=provider_health,
        loaded_domains=container.domains.list_ids(),
    )
