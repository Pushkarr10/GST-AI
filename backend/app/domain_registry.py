"""Controlled discovery and loading registry for Layer B Domain Packs."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

from app.core.exceptions import DomainPackError
from app.core.interfaces import DomainManifest, DomainPack, WorkflowDefinition
from app.infrastructure.logging import get_logger
from app.workflows import GENERIC_WORKFLOW

logger = get_logger(__name__)


class DomainPackRegistry:
    """Loads domain packs explicitly from `domain_packs/` without mutating Layer A."""

    def __init__(self, packs_dir: Path | None = None) -> None:
        self._packs_dir = packs_dir.resolve() if packs_dir else None
        self._packs: dict[str, DomainPack] = {}

    def register(self, pack: DomainPack) -> None:
        if not isinstance(pack, DomainPack):
            raise DomainPackError(
                f"Object {type(pack).__name__} does not satisfy the DomainPack protocol"
            )
        domain_id = pack.manifest.domain_id
        if not domain_id:
            raise DomainPackError("Domain pack manifest must define a non-empty domain_id")
        self._packs[domain_id] = pack
        logger.info(
            "domain_pack.registered",
            extra={
                "domain_id": domain_id,
                "version": pack.manifest.version,
                "status": pack.manifest.status,
            },
        )

    def discover_and_load(self, enabled_domains: list[str] | None = None) -> list[str]:
        """Load enabled domain packs from `domain_packs/<name>/` exposing `get_domain_pack()`."""
        if self._packs_dir is None or not self._packs_dir.exists():
            return []

        parent = str(self._packs_dir.parent)
        if parent not in sys.path:
            sys.path.insert(0, parent)

        package_root = self._packs_dir.name
        loaded: list[str] = []
        candidates = (
            [self._packs_dir / d for d in enabled_domains]
            if enabled_domains is not None
            else sorted(
                p for p in self._packs_dir.iterdir() if p.is_dir() and not p.name.startswith("_")
            )
        )

        for pack_path in candidates:
            if not pack_path.exists() or not (pack_path / "__init__.py").exists():
                logger.warning(
                    "domain_pack.missing",
                    extra={"pack_path": str(pack_path)},
                )
                continue
            module_name = f"{package_root}.{pack_path.name}"
            try:
                module = importlib.import_module(module_name)
                factory = getattr(module, "get_domain_pack", None)
                if not callable(factory):
                    raise DomainPackError(
                        f"Module '{module_name}' must expose callable get_domain_pack()"
                    )
                pack = factory()
                self.register(pack)
                loaded.append(pack.manifest.domain_id)
            except DomainPackError:
                raise
            except Exception as exc:
                raise DomainPackError(
                    f"Failed loading domain pack '{module_name}': {type(exc).__name__}: {exc}"
                ) from exc
        return loaded

    def get(self, domain_id: str) -> DomainPack | None:
        return self._packs.get(domain_id)

    def list_manifests(self) -> list[DomainManifest]:
        return [pack.manifest for pack in self._packs.values()]

    def list_ids(self) -> list[str]:
        return sorted(self._packs.keys())

    def get_workflow_or_default(self, domain_id: str) -> WorkflowDefinition:
        pack = self._packs.get(domain_id)
        if pack is not None:
            return pack.get_workflow_definition()
        return GENERIC_WORKFLOW
