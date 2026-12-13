"""Filesystem primitives shared by pack and author commands."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, BinaryIO

import yaml


def bundled_path(root: Path, relative: str) -> Path:
    """Resolve a slash-separated member without following links or device paths."""
    parts = PurePosixPath(relative)
    if (
        not parts.parts
        or parts.is_absolute()
        or ".." in parts.parts
        or PureWindowsPath(relative).drive
        or "\\" in relative
        or ":" in relative
    ):
        raise ValueError(f"Invalid pack member: {relative!r}")
    member = root
    for part in parts.parts:
        member = member / part
        if member.is_symlink() or (
            member.exists()
            and getattr(member.lstat(), "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"Linked pack member: {relative!r}")
    return member


def tree(root: Path) -> Iterator[tuple[str, Path]]:
    if not root.is_dir():
        raise ValueError(f"Missing directory: {root.name}")
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        bundled_path(root, name)
        if path.is_file():
            yield name, path


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(value: object) -> str:
    data = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    return hashlib.sha256(data).hexdigest()


class _YamlLoader(yaml.SafeLoader):
    """Recognize yes/no as strings, in line with YAML 1.2."""


_YamlLoader.yaml_implicit_resolvers = {
    key: [
        (tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:bool"
    ]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_YamlLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(true|false)$", re.IGNORECASE), list("tTfF")
)


def load_yaml(path: Path) -> Any:
    try:
        return yaml.load(path.read_text(encoding="utf-8-sig"), Loader=_YamlLoader)
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise ValueError(f"Cannot read {path.name}: {exc}") from exc


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read {path.name}: {exc}") from exc


def write_text(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Windows can report a denied create as a name collision in tempfile.
    # Make a single exclusive attempt so a read-only state directory fails fast.
    pending = path.parent / ("." + uuid.uuid4().hex + ".tmp")
    fd = os.open(
        pending,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
        0o600,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data.encode("utf-8"))
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def write_yaml(path: Path, value: object) -> None:
    write_text(path, yaml.safe_dump(value, allow_unicode=True, sort_keys=False))


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def sidecar(pack: Path, suffix: str) -> Path:
    return pack.parent / f".{pack.name}.local.{suffix}"


def _lock(stream: BinaryIO, release: bool = False) -> None:
    if sys.platform == "win32":
        import msvcrt

        stream.seek(0)
        msvcrt.locking(
            stream.fileno(), msvcrt.LK_UNLCK if release else msvcrt.LK_LOCK, 1
        )
    else:
        import fcntl

        fcntl.flock(stream.fileno(), fcntl.LOCK_UN if release else fcntl.LOCK_EX)


@contextmanager
def pack_lock(pack: Path) -> Iterator[None]:
    """Let the OS release the advisory writer lock if an authoring process exits."""
    lock_file = sidecar(pack, "lock")
    bundled_path(pack.parent, lock_file.name)
    with lock_file.open("a+b") as stream:
        _lock(stream)
        try:
            yield
        finally:
            _lock(stream, release=True)
