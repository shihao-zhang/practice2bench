from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import stat
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Any

import yaml

from ..episode.cli import parse_episode
from ..episode.models import FileEffect, Message, ToolCall


def _link(path: Path) -> bool:
    metadata = path.lstat()
    return path.is_symlink() or bool(
        getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _collect(inputs: list[Path]) -> dict[str, Path]:
    paths: list[Path] = []
    for item in inputs:
        matches = (
            [item] if item.exists() else [Path(p) for p in sorted(glob.glob(str(item)))]
        )
        if not matches:
            raise ValueError(f"input not found: {item}")
        paths.extend(matches)
    files: dict[str, Path] = {}
    seen: set[str] = set()
    if not paths:
        return files
    parents = [p.absolute().parent for p in paths if p.is_file()]
    common = Path(os.path.commonpath(parents)) if parents else None

    def add(path: Path, name: str) -> None:
        if _link(path) or not path.is_file():
            raise ValueError(f"expected a regular snapshot file: {name}")
        if name.casefold() in seen:
            raise ValueError(f"duplicate snapshot path: {name}")
        seen.add(name.casefold())
        files[name] = path

    for path in paths:
        if _link(path) or any(_link(parent) for parent in path.absolute().parents):
            raise ValueError(f"snapshot links are unsupported: {path.name}")
        if path.is_dir():
            for base, dirs, names in os.walk(path):
                for directory in dirs:
                    if _link(Path(base) / directory):
                        raise ValueError(f"snapshot links are unsupported: {directory}")
                for name in names:
                    child = Path(base) / name
                    add(child, child.relative_to(path).as_posix())
        elif common is not None:
            add(path, path.absolute().relative_to(common).as_posix())
        else:
            raise ValueError("expected a regular snapshot file or a directory")
    return files


def _copy(files: dict[str, Path], dest: Path) -> dict[str, str]:
    hashes = {}
    for name, source in sorted(files.items()):
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        with target.open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def freeze(
    episode_path: Path,
    t0: int,
    t1: int,
    materials: list[Path],
    final: list[Path],
    test_point: str,
    out: Path,
) -> dict[str, Any]:
    if test_point not in ("first_decision", "full_delivery"):
        raise ValueError("invalid test point")
    if out.exists():
        raise ValueError("slice output already exists")
    data = episode_path.read_bytes()
    episode = parse_episode(data)
    events = {event.seq: event for event in episode.events}
    if t0 not in events or t1 not in events or t1 < t0:
        raise ValueError("t0 and t1 must name ordered events in this Episode")
    output = events[t1]
    if not isinstance(output, Message) or (
        output.kind != "assistant_message" and test_point != "first_decision"
    ):
        raise ValueError(
            "t1 must identify the assistant message containing the assessed output"
        )
    source_files = _collect(materials)
    if any(p.split("/")[0].casefold() == "manifest.json" for p in source_files):
        raise ValueError(
            "materials/manifest.json is reserved for the snapshot manifest"
        )
    final_files = _collect(final)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        root = Path(temp) / "slice"
        for subdir in ("materials", "failed_output", "final_candidate"):
            (root / subdir).mkdir(parents=True)
        hashes = _copy(source_files, root / "materials")
        manifest = {
            "files": [
                {"path": name, "sha256": digest} for name, digest in hashes.items()
            ]
        }
        (root / "materials" / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        _copy(final_files, root / "final_candidate")
        if test_point == "full_delivery":
            (root / "failed_output" / "output.md").write_bytes(
                output.text.encode("utf-8")
            )
        before = [event for event in episode.events if event.seq < t0]
        reads = [
            event
            for event in before
            if isinstance(event, FileEffect) and event.op == "read"
        ]
        missing = sorted({event.path for event in reads if event.path not in hashes})
        changed = sorted(
            {
                event.path
                for event in reads
                if event.path in hashes
                and event.content_sha256
                and event.content_sha256 != hashes[event.path]
            }
        )
        unknown = [
            event.seq
            for event in before
            if isinstance(event, ToolCall) and event.read_set_unknown
        ]
        meta = {
            "episode_id": episode.episode_id,
            "episode_sha256": hashlib.sha256(data).hexdigest(),
            "created_at": datetime.now(UTC).isoformat(),
            "t0": t0,
            "t1": t1,
            "test_point": test_point,
            "context": [
                {"seq": e.seq, "kind": e.kind, "text": e.text}
                for e in before
                if isinstance(e, Message)
            ],
            "episode_excerpt": [
                e.model_dump(mode="json")
                for e in episode.events
                if e.seq < (t0 if test_point == "first_decision" else t1)
            ],
            "missing_materials": missing,
            "changed_materials": changed,
            "unknown_read_calls": unknown,
            "fidelity": "partial" if missing or changed or unknown else "full",
            "answerable_attested": False,
        }
        (root / "slice.yaml").write_text(
            yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
        root.rename(out)
    return {
        k: meta[k]
        for k in (
            "episode_id",
            "t0",
            "t1",
            "fidelity",
            "missing_materials",
            "changed_materials",
            "unknown_read_calls",
            "answerable_attested",
        )
    }


def attest(directory: Path) -> dict[str, bool]:
    path = directory / "slice.yaml"
    meta = yaml.safe_load(path.read_bytes())
    if (
        not isinstance(meta, dict)
        or not {"episode_id", "t0", "t1", "answerable_attested"} <= meta.keys()
    ):
        raise ValueError("invalid slice metadata")
    meta["answerable_attested"] = True
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory, delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            yaml.safe_dump(meta, stream, allow_unicode=True, sort_keys=False)
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return {"answerable_attested": True}
