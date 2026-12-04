"""Inventory, verify and restore the files that define a Codex configuration."""

import hashlib
import json
import re
import subprocess
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from practice2bench.codex_process import codex_executable


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def json_file(path: Path, value: object) -> None:
    write_bytes(
        path, json.dumps(value, indent=2, ensure_ascii=False).encode("utf-8") + b"\n"
    )


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
        except BaseException:
            handle.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def safe_file(root: Path, relative: str) -> Path:
    item = Path(relative)
    if (
        not item.parts
        or item.is_absolute()
        or item.drive
        or "\\" in relative
        or any(part in {".", ".."} or ":" in part for part in item.parts)
    ):
        raise ValueError(f"Invalid relative path: {relative}")
    candidate = root / item
    if (
        candidate.resolve() != root.resolve() / item
        or not candidate.resolve().is_relative_to(root.resolve())
    ):
        raise ValueError(f"Linked path outside the file contract: {relative}")
    return candidate


def plain_files(root: Path) -> Iterator[Path]:
    if root.is_symlink() or (root.exists() and root.resolve() != root.absolute()):
        raise ValueError(f"Linked directory: {root.name}")
    if not root.is_dir():
        return
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or path.resolve() != path.absolute():
            raise ValueError(f"Linked entry in {root.name}: {path.name}")
        if path.is_file() and "__pycache__" not in path.parts:
            yield path


def codex_version() -> str:
    try:
        result = subprocess.run(
            [codex_executable(), "--version"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=20,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Codex CLI version query timed out") from exc
    if result.returncode:
        raise ValueError("Could not identify the installed Codex CLI version")
    return result.stdout.decode("utf-8", errors="replace").strip()


def _instruction_paths(project: Path) -> list[Path]:
    parents = [project]
    while not (parents[-1] / ".git").exists() and parents[-1] != parents[-1].parent:
        parents.append(parents[-1].parent)
    if not (parents[-1] / ".git").exists():
        return [project]
    return list(reversed(parents))


def discover_roots(
    home: Path, project: Path, user: Path | None = None
) -> dict[str, Path]:
    parents = _instruction_paths(project.resolve())
    roots = {"home": home.resolve(), "user": (user or Path.home()).resolve()}
    roots.update({f"ancestor-{i}": p for i, p in enumerate(parents[:-1])})
    roots["project"] = parents[-1]
    return roots


def _paths(scope: str, root: Path) -> Iterator[Path]:
    directories: tuple[str, ...]
    top = ("AGENTS.md", "AGENTS.override.md")
    if scope == "user":
        yield from plain_files(root / ".agents" / "skills")
        return
    if scope == "home":
        names = (*top, "config.toml", "hooks.json")
        directories = ("skills", "rules", "agents")
    else:
        names = (*top, ".codex/config.toml", ".codex/hooks.json")
        directories = (
            ".agents/skills",
            ".codex/skills",
            ".codex/rules",
            ".codex/agents",
        )
    for name in names:
        path = safe_file(root, name)
        if path.is_file():
            yield path
    for directory in directories:
        yield from plain_files(root / directory)


# Credential containers remain references even when they contain harmless test values.
_secret = re.compile(
    rb"(?i)(?:authorization|api[_-]?key|access[_-]?token|refresh[_-]?token|"
    rb"client[_-]?secret|password|bearer[_-]?token|private[_-]?key|http_headers|"
    rb"x-api-key|[.]env(?:\]|\s*=)|-----BEGIN [\w ]*PRIVATE KEY-----|sk-[a-zA-Z0-9_-]{16,})"
)


def _inventory(
    roots: dict[str, Path], objects: Path | None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    items: list[dict[str, Any]] = []
    runtime: dict[str, Any] = {"model_provider": "openai"}
    for scope, root in roots.items():
        for path in _paths(scope, root):
            data = path.read_bytes()
            name = path.relative_to(root).as_posix()
            fingerprint = digest(data)
            is_config = name in {"config.toml", ".codex/config.toml"}
            connector_reference = False
            if is_config:
                config = tomllib.loads(data.decode("utf-8-sig"))
                servers = config.get("mcp_servers", {})
                if not isinstance(servers, dict):
                    raise ValueError(
                        "mcp_servers must be a table of connector definitions"
                    )
                public_mcp_fields = {
                    "command",
                    "enabled",
                    "startup_timeout_sec",
                    "tool_timeout_sec",
                    "env_vars",
                }
                connector_reference = any(
                    key in config
                    for key in ("model_providers", "credential_store", "notify")
                ) or any(
                    not isinstance(server, dict) or set(server) - public_mcp_fields
                    for server in servers.values()
                )
                for key in (
                    "model",
                    "model_provider",
                    "model_reasoning_effort",
                    "model_verbosity",
                    "service_tier",
                ):
                    if isinstance(config.get(key), str):
                        runtime[key] = config[key]
                if config.get("profile"):
                    raise ValueError(
                        "Use a standalone config with the selected profile resolved"
                    )
            ref = (
                connector_reference
                or bool(_secret.search(data))
                or path.suffix.lower()
                in {
                    ".key",
                    ".p12",
                    ".pem",
                }
            )
            if objects is not None and not ref:
                blob = objects / fingerprint
                if not blob.exists():
                    write_bytes(blob, data)
            items.append(
                {
                    "scope": scope,
                    "path": name,
                    "sha256": fingerprint,
                    "reference_only": ref,
                }
            )
    return items, runtime


def snapshot(
    out: Path, home: Path, project: Path, user: Path | None = None
) -> dict[str, Any]:
    out = out.resolve()
    if out.exists():
        raise ValueError("Choose a new snapshot directory")
    roots = discover_roots(home, project, user)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        staged = Path(temporary) / "snapshot"
        staged.mkdir()
        items, runtime = _inventory(roots, staged / "objects")
        profile = {
            "agent": "codex",
            "agent_version": codex_version(),
            "runtime": runtime,
            "files": items,
            "credentials": ["CODEX_HOME/auth.json", "CODEX_API_KEY"],
            "unlocked": ["server-side model revision", "provider availability"],
            "runner_contract": "p2b-document-agent-v1",
        }
        manifest = {**profile, "config_sha256": digest(canonical(profile))}
        json_file(staged / "manifest.json", manifest)
        json_file(staged / "local-roots.json", {k: str(v) for k, v in roots.items()})
        staged.rename(out)
    return {
        "config_sha256": manifest["config_sha256"],
        "files": len(items),
        "runtime": runtime,
    }


def load_manifest(directory: Path) -> dict[str, Any]:
    value: dict[str, Any] = json.loads((directory / "manifest.json").read_text("utf-8"))
    if digest(
        canonical({k: v for k, v in value.items() if k != "config_sha256"})
    ) != value.get("config_sha256"):
        raise ValueError("Configuration manifest fingerprint mismatch")
    for item in value["files"]:
        if not re.fullmatch(r"[a-f0-9]{64}", item["sha256"]):
            raise ValueError("Invalid configuration object digest")
        if not item["reference_only"]:
            blob = safe_file(directory.resolve(), "objects/" + item["sha256"])
            if digest(blob.read_bytes()) != item["sha256"]:
                raise ValueError("Configuration object has changed")
    return value


@contextmanager
def _restore_guard(directory: Path) -> Iterator[None]:
    lock = directory / ".p2b-restore.lock"
    handle = lock.open("x")
    try:
        yield
    finally:
        handle.close()
        lock.unlink()


def restore(directory: Path, roots: dict[str, Path]) -> dict[str, Any]:
    manifest = load_manifest(directory)
    # Only explicit, caller-selected live roots can receive restored bytes.
    original = json.loads((directory / "local-roots.json").read_text("utf-8"))
    if original != {scope: str(path) for scope, path in roots.items()}:
        raise ValueError(
            "Restore requires the same --home, --project and --user-root as snapshot"
        )
    with _restore_guard(roots["project"]):
        existing, _ = _inventory(roots, None)
        wanted = {(item["scope"], item["path"]): item for item in manifest["files"]}
        current = {(item["scope"], item["path"]): item for item in existing}
        changes: dict[Path, bytes | None] = {}
        for scope, name in sorted(wanted.keys() | current.keys()):
            if scope not in roots:
                raise ValueError("Unknown configuration scope")
            target = safe_file(roots[scope], name)
            # A manifest supplied by someone else must not expand the writable surface.
            if not _managed(scope, name):
                raise ValueError(f"Unmanaged configuration path: {name}")
            entry = wanted.get((scope, name))
            live = current.get((scope, name))
            if entry == live:
                continue
            if (live and live["reference_only"]) or (entry and entry["reference_only"]):
                raise ValueError(
                    f"Credential-bearing source changed; restore its reference separately: {name}"
                )
            changes[target] = (
                (directory / "objects" / entry["sha256"]).read_bytes()
                if entry
                else None
            )
        before = {p: p.read_bytes() if p.exists() else None for p in changes}
        applied: list[Path] = []
        try:
            for path, data in changes.items():
                if (path.read_bytes() if path.exists() else None) != before[path]:
                    raise ValueError("Configuration changed during restore")
                if data is None:
                    path.unlink()
                else:
                    write_bytes(path, data)
                applied.append(path)
        except BaseException:
            for path in reversed(applied):
                prior = before[path]
                if prior is None:
                    path.unlink(missing_ok=True)
                else:
                    write_bytes(path, prior)
            raise
    return {"restored": len(changes), "config_sha256": manifest["config_sha256"]}


def _managed(scope: str, name: str) -> bool:
    if scope == "user":
        return name.startswith(".agents/skills/")
    if name in {"AGENTS.md", "AGENTS.override.md"}:
        return True
    if scope == "home":
        return name in {"config.toml", "hooks.json"} or name.startswith(
            ("skills/", "agents/", "rules/")
        )
    return name in {".codex/config.toml", ".codex/hooks.json"} or name.startswith(
        (".codex/skills/", ".agents/skills/", ".codex/rules/", ".codex/agents/")
    )
