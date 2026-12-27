"""Organization endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import OrganizationCreate, OrganizationResponse
from app.core.exceptions import ConflictError, NotFoundError
from app.dependencies import get_db
from app.infrastructure.database.models import Organization

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    db: Session = Depends(get_db),
) -> Organization:
    existing = db.execute(
        select(Organization).where(Organization.slug == payload.slug)
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError(f"Organization slug '{payload.slug}' already exists")
    org = Organization(
        name=payload.name,
        slug=payload.slug,
        metadata_json=payload.metadata,
    )
    db.add(org)
    db.flush()
    return org


@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Organization:
    org = db.get(Organization, organization_id)
    if org is None:
        raise NotFoundError(f"Organization {organization_id} not found")
    return org
