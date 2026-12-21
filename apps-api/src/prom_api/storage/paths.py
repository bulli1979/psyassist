from __future__ import annotations

import re
from pathlib import Path

_SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def assert_safe_segment(value: str, *, field: str = "id") -> str:
    """Reject path traversal and odd filesystem segments."""
    if not value or not _SAFE_SEGMENT.fullmatch(value):
        raise ValueError(f"Ungültiger {field}: {value!r}")
    if ".." in value or "/" in value or "\\" in value:
        raise ValueError(f"Ungültiger {field}: {value!r}")
    return value


def resolve_under(root: Path, *parts: str) -> Path:
    """Resolve path and ensure it stays under root."""
    safe_parts = [assert_safe_segment(p) for p in parts]
    root_resolved = root.resolve()
    candidate = (root_resolved.joinpath(*safe_parts)).resolve()
    if not str(candidate).startswith(str(root_resolved)):
        raise ValueError("Pfad ausserhalb des Storage-Roots")
    return candidate
