"""Authentication/authorization extension point.

This foundation phase does NOT ship a full identity provider.
Instead, it exposes a typed `AuthContext` extracted from optional headers
so organization-level isolation is enforced consistently across queries.
Replace `resolve_auth_context` with JWT/OIDC verification when adding auth.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.exceptions import ValidationError


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Identity context for a request."""

    organization_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    actor_label: str = "system"
    is_authenticated: bool = False


def resolve_auth_context(
    organization_id_header: str | None = None,
    user_id_header: str | None = None,
) -> AuthContext:
    """Parse optional local-dev identity headers cleanly.

    Production deployments must replace this with cryptographic token validation.
    """
    org_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None

    if organization_id_header:
        try:
            org_id = uuid.UUID(organization_id_header)
        except ValueError as exc:
            raise ValidationError("Invalid X-Organization-Id header; expected UUID") from exc

    if user_id_header:
        try:
            user_id = uuid.UUID(user_id_header)
        except ValueError as exc:
            raise ValidationError("Invalid X-User-Id header; expected UUID") from exc

    actor = f"user:{user_id}" if user_id else "anonymous"
    return AuthContext(
        organization_id=org_id,
        user_id=user_id,
        actor_label=actor,
        is_authenticated=False,  # Header alone is never treated as verified auth.
    )
