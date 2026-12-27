"""Local filesystem implementation of FileStorageProvider.

Guarantees:
- Never overwrites existing original files in `uploads/`.
- Strict path-traversal prevention via `validate_safe_path`.
- Keeps original uploads separate from processed text and generated outputs.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.exceptions import ConflictError, NotFoundError, SecurityError
from app.core.interfaces import FileStorageProvider
from app.core.security import validate_safe_path

ALLOWED_CATEGORIES = frozenset({"uploads", "processed", "generated"})


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class LocalFileStorageProvider(FileStorageProvider):
    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        for category in ALLOWED_CATEGORIES:
            (self._root / category).mkdir(parents=True, exist_ok=True)

    @property
    def root_dir(self) -> Path:
        return self._root

    def resolve_safe_path(self, storage_key: str) -> Path:
        normalized = storage_key.replace("\\", "/").lstrip("/")
        if not normalized:
            raise SecurityError("Empty storage key")
        target = self._root / normalized
        return validate_safe_path(self._root, target)

    def save(self, category: str, relative_key: str, content: bytes) -> str:
        if category not in ALLOWED_CATEGORIES:
            raise SecurityError(f"Unsupported storage category '{category}'")
        cleaned_rel = relative_key.replace("\\", "/").lstrip("/")
        storage_key = f"{category}/{cleaned_rel}"
        target = self.resolve_safe_path(storage_key)
        # Ensure original uploaded files are never silently overwritten
        if category == "uploads" and target.exists():
            raise ConflictError(f"Refusing to overwrite existing upload '{storage_key}'")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return storage_key

    def read(self, storage_key: str) -> bytes:
        target = self.resolve_safe_path(storage_key)
        if not target.exists():
            raise NotFoundError(f"Stored file not found: {storage_key}")
        return target.read_bytes()

    def delete(self, storage_key: str) -> bool:
        target = self.resolve_safe_path(storage_key)
        if not target.exists():
            return False
        target.unlink()
        return True

    def exists(self, storage_key: str) -> bool:
        try:
            target = self.resolve_safe_path(storage_key)
        except SecurityError:
            return False
        return target.exists()
