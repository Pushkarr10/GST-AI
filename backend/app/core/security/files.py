"""File upload validation and path-traversal prevention."""

from __future__ import annotations

import re
from pathlib import Path

from app.core.exceptions import SecurityError, ValidationError

_UNSAFE_CHARS_RE = re.compile(r"[^a-zA-Z0-9._-]+")

ALLOWED_MIME_PREFIXES = (
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/markdown",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "application/octet-stream",  # Verified further by extension + parser magic bytes
)


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    if not filename or "\x00" in filename:
        raise ValidationError("Invalid filename")
    # Strip both POSIX and Windows separators regardless of host OS
    name = filename.replace("\\", "/").split("/")[-1].strip()
    if not name or name in {".", ".."}:
        raise ValidationError("Invalid filename")
    sanitized = _UNSAFE_CHARS_RE.sub("_", name).strip("._")
    if not sanitized:
        raise ValidationError("Filename contains no safe characters")
    return sanitized[:180]


def validate_safe_path(base_dir: Path, target_path: Path) -> Path:
    """Ensure `target_path` strictly resides inside `base_dir`."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise SecurityError("Unsafe file path detected outside permitted storage root") from exc
    return resolved_target


def validate_upload_metadata(
    *,
    filename: str,
    content_type: str | None,
    size_bytes: int,
    max_size_bytes: int,
    allowed_extensions: list[str],
) -> str:
    """Validate uploaded file name, extension, MIME type, and size."""
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    normalized_allowed = {e.lower() for e in allowed_extensions}
    if ext not in normalized_allowed:
        raise ValidationError(
            f"File extension '{ext or '<none>'}' is not allowed",
            details={"allowed_extensions": sorted(normalized_allowed)},
        )
    if size_bytes <= 0:
        raise ValidationError("Uploaded file is empty")
    if size_bytes > max_size_bytes:
        raise ValidationError(
            f"File size ({size_bytes} bytes) exceeds maximum allowed ({max_size_bytes} bytes)"
        )
    if content_type:
        mime_base = content_type.split(";", 1)[0].strip().lower()
        if mime_base and mime_base not in ALLOWED_MIME_PREFIXES:
            raise ValidationError(
                f"MIME type '{mime_base}' is not permitted",
                details={"allowed_mime_types": list(ALLOWED_MIME_PREFIXES)},
            )
    return safe_name
