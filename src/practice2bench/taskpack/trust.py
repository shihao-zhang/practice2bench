"""Bind a locally authored pack to its frozen check files."""

from __future__ import annotations

import os
import re
from contextvars import ContextVar
from pathlib import Path

from .storage import bundled_path, digest, fingerprint, load_json, tree, write_json

# An offline replay keeps its disposable check grants inside the replay.
demo_registry: ContextVar[Path | None] = ContextVar("demo_registry", default=None)


def _entry(origin: object) -> Path | None:
    if not isinstance(origin, str) or not re.fullmatch(r"[a-f0-9]{32}", origin):
        return None
    root = demo_registry.get() or Path(os.environ.get("P2B_HOME", Path.home() / ".p2b"))
    return bundled_path(root, f"known_packs/{origin}.json")


def _owner(pack: Path) -> str:
    return fingerprint(os.path.normcase(str(pack.resolve())))


def check_files(task: Path) -> dict[str, str]:
    checks = bundled_path(task, "p2b/checks")
    if not checks.is_dir():
        return {}
    return {name: digest(path) for name, path in tree(checks)}


def register_origin(pack: Path, origin: str) -> None:
    """Reserve the authoring location on this machine during pack init."""
    entry = _entry(origin)
    if entry is None or entry.exists():
        raise ValueError("Invalid or duplicate pack origin")
    try:
        write_json(entry, {"owner": _owner(pack), "checks_sha256": None})
    except PermissionError as exc:
        raise ValueError(
            "Unable to register this local pack. Set P2B_HOME to a writable private directory."
        ) from exc


def bind_local_checks(pack: Path, origin: object) -> None:
    """Validation at the registered authoring location freezes its check revision."""
    entry = _entry(origin)
    if entry and entry.is_file():
        record = load_json(entry)
        if record.get("owner") == _owner(pack):
            record["checks_sha256"] = fingerprint(check_files(pack))
            write_json(entry, record)


def require_trusted_checks(pack: Path, trust_checks: bool = False) -> None:
    # Called on the frozen private copy by the runner, so the check hash rather
    # than the path identifies the exact files the operator originally froze.
    if trust_checks:
        return
    from .pack import read_criteria, read_state

    if not any(c.scored and c.method == "deterministic" for c in read_criteria(pack)):
        return
    entry = _entry(read_state(pack).get("pack_origin"))
    if entry and entry.is_file():
        expected = load_json(entry).get("checks_sha256")
        if expected == fingerprint(check_files(pack)):
            return
    raise ValueError(
        "untrusted_checks: this pack's Python checks were not frozen by this local author. "
        "Inspect the source and pass --trust-checks to allow execution for this invocation."
    )
