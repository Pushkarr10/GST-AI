"""Domain pack discovery endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.exceptions import NotFoundError
from app.core.interfaces import DomainManifest
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/domains", tags=["Domains"])


@router.get("", response_model=list[DomainManifest])
def list_domains(container: AppContainer = Depends(get_container)) -> list[DomainManifest]:
    return container.domains.list_manifests()


@router.get("/{domain_id}")
def get_domain_detail(
    domain_id: str,
    container: AppContainer = Depends(get_container),
) -> dict[str, object]:
    pack = container.domains.get(domain_id)
    if pack is None:
        raise NotFoundError(f"Domain pack '{domain_id}' is not loaded")
    return {
        "manifest": pack.manifest.model_dump(),
        "workflow": pack.get_workflow_definition().model_dump(),
        "fact_schema": pack.get_fact_schema().model_json_schema(),
        "prompt_keys": sorted(pack.get_prompts().keys()),
    }
