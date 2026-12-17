"""Local aliases, expert clues, source summaries and excerpt receipts."""

from __future__ import annotations

import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import AwareDatetime, Field, ValidationError

from practice2bench.taskpack.models import Digest, Identifier, Model, Nonblank
from practice2bench.taskpack.storage import bundled_path, fingerprint, write_json


class Receipt(Model):
    """What went to stdout, not a claim that a particular model read it."""

    digest: Digest
    at: AwareDatetime
    source_sha256: Digest
    recipient: Nonblank
    seqs: list[int]
    content: Literal["excerpt", "note", "summary"]
    bytes: int


class Description(Model):
    text: Nonblank
    source_sha256: Digest


class Entry(Model):
    id: Identifier
    harness: Identifier | None
    grant: Nonblank
    receipts: list[Receipt] = Field(default_factory=list)


class Note(Entry):
    kind: Literal["note"] = "note"
    text: Nonblank
    created_at: AwareDatetime
    thread_sha256: Digest | None = None


class Export(Entry):
    kind: Literal["export"] = "export"
    harness: Identifier
    path: Path
    updated_at: AwareDatetime
    file_version: Digest
    summary: Description | None = None


class Indexed(Entry):
    kind: Literal["indexed"] = "indexed"
    harness: Identifier
    path: Path
    thread_id: Nonblank
    scope_sha256: Digest
    created_at: AwareDatetime
    updated_at: AwareDatetime
    summary: Description | None = None


Saved = Annotated[Note | Export | Indexed, Field(discriminator="kind")]


class WorkList(Model):
    format: Literal[1] = 1
    project_sha256: Digest
    generation: str = "empty"
    entries: list[Saved] = Field(default_factory=list)

    def get(self, key: str) -> Saved:
        for entry in self.entries:
            if entry.id == key:
                return entry
        raise ValueError("No matching entry in this project. Check work list.")


def project_id(project: Path) -> str:
    return fingerprint(os.path.normcase(str(project)))


def private_file(key: str) -> Path:
    home = (
        Path(os.environ.get("P2B_HOME") or Path.home() / ".p2b").expanduser().resolve()
    )
    return bundled_path(home, f"work/{key}.json")


def load(path: Path, key: str) -> WorkList:
    if not path.exists():
        return WorkList(project_sha256=key)
    try:
        state = WorkList.model_validate_json(path.read_bytes())
    except (ValidationError, OSError):
        raise ValueError(
            "Unreadable private work list. Restore a trusted copy."
        ) from None
    if state.project_sha256 != key or len({e.id for e in state.entries}) != len(
        state.entries
    ):
        raise ValueError("Invalid project identity or repeated work entry.")
    return state


def save(path: Path, state: WorkList) -> None:
    state.generation = uuid4().hex
    write_json(path, state.model_dump(mode="json"))


def local_file(path: Path) -> os.stat_result:
    """Reject links, alternate names, and non-regular files before opening."""
    if (
        not path.is_absolute()
        or path.drive.startswith("\\\\")
        or ".." in path.parts
        or (os.name == "nt" and ":" in str(path)[len(path.drive) :])
    ):
        raise ValueError("Select a direct local file path.")
    info = path.lstat()
    if (
        path.resolve(strict=True) != path
        or not stat.S_ISREG(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or info.st_nlink != 1
    ):
        raise ValueError("Select an ordinary unlinked local file.")
    return info


def version(info: os.stat_result) -> str:
    return fingerprint(
        [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]
    )


def named_export(path: Path, harness: str, key: str) -> Export:
    path = path.expanduser().absolute()
    info = local_file(path)
    identifier = fingerprint([key, harness, os.path.normcase(str(path))])
    return Export(
        id="e-" + identifier[:20],
        grant=uuid4().hex,
        path=path,
        harness=harness,
        updated_at=datetime.fromtimestamp(info.st_mtime, UTC),
        file_version=version(info),
    )
