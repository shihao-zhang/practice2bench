"""Resolve the same public resources in a source checkout and an installed wheel."""

import sys
from pathlib import Path


def resource(relative: str) -> Path:
    package = Path(__file__).resolve().parent
    if (
        package.parent.name == "src"
        and (package.parent.parent / "pyproject.toml").is_file()
    ):
        base = package.parent.parent
    else:
        base = Path(sys.prefix) / "share/practice2bench"
    path = base / relative
    if not path.exists():
        raise ValueError(
            f"Missing bundled resource {relative}. Reinstall practice2bench."
        )
    return path
