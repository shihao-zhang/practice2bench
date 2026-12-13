"""The task's portable, relative output filenames."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .storage import bundled_path, load_json

DEFAULT_DOCUMENT = "review.md"
_WINDOWS_DEVICE = re.compile(
    r"^(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|CLOCK\$|(?:COM|LPT)[1-9¹²³])(?:\.|$)",
    re.IGNORECASE,
)


def read_deliverables(pack: Path) -> list[str]:
    """Read the optional output contract; reject ambiguous files on any supported OS."""
    manifest = bundled_path(pack, "p2b/deliverables.json")
    if not manifest.exists():
        return [DEFAULT_DOCUMENT]
    return validate_deliverables(load_json(manifest))


def validate_deliverables(value: object) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ValueError("deliverables.json must contain a nonempty array of filenames")
    filenames: set[str] = set()
    directories: dict[str, str] = {}
    for name in value:
        if not isinstance(name, str) or not name:
            raise ValueError("Expected a relative deliverable filename")
        parts = name.split("/")
        if any(
            not part
            or part.startswith(".")
            or part.endswith((" ", "."))
            or _WINDOWS_DEVICE.match(part.partition(".")[0].rstrip(" "))
            or re.search(r'[\x00-\x1f<>:"\\|?*]', part)
            for part in parts
        ):
            raise ValueError(f"Invalid portable deliverable path: {name!r}")
        name.encode("utf-8")
        # Paths differing only in case or Unicode normalization alias on common filesystems.
        key = unicodedata.normalize("NFC", name).casefold()
        if key in filenames or key in directories:
            raise ValueError(f"Colliding deliverable path: {name!r}")
        filenames.add(key)
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            parent_key = unicodedata.normalize("NFC", parent).casefold()
            if (
                parent_key in filenames
                or directories.setdefault(parent_key, parent) != parent
            ):
                raise ValueError(f"Colliding deliverable directory: {parent!r}")
    return list(value)
