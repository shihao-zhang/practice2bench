"""Build an explicit disclosure plan and open the candidate at the expert's reveal."""

from __future__ import annotations

import base64
import hashlib
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .blind import check_blind_inputs, require_uncontaminated
from .pack import (
    MATERIALS,
    STATE_FILE,
    _copy_tree,
    authored_fields,
    read_criteria,
    read_state,
)
from .storage import (
    bundled_path,
    digest,
    load_json,
    pack_lock,
    sidecar,
    tree,
    write_json,
)

CANDIDATE_ARCHIVE = "solution/candidate"
PASSING_SAMPLE = "p2b/samples/should_pass"


def _files_to_share(pack: Path, state: dict[str, Any]) -> list[tuple[str, str, Path]]:
    entries = [
        ("instruction", "instruction.md", bundled_path(pack, "instruction.md")),
        (
            "episode_excerpt",
            "p2b/episode-excerpt.json",
            bundled_path(pack, "p2b/episode-excerpt.json"),
        ),
    ]
    dirs = {"materials_index": MATERIALS, "failed_output": "p2b/failed_output"}
    for role, directory in dirs.items():
        for name, path in tree(bundled_path(pack, directory)):
            entries.append((role, directory + "/" + name, path))
    if state["revealed_at"] is not None:
        for name, expected in state["candidate_hashes"].items():
            for directory in (CANDIDATE_ARCHIVE, PASSING_SAMPLE):
                relative = directory + "/" + name
                path = bundled_path(pack, relative)
                if path.is_file() and digest(path) == expected:
                    entries.append(("final_candidate", relative, path))
                    break
            else:
                raise ValueError(
                    f"Original candidate {name!r} missing or changed; restore it in {CANDIDATE_ARCHIVE}/ from the source slice"
                )
    return entries


def author_context(
    pack: Path,
    *,
    plan: bool = False,
    include_materials: bool = False,
    recipient: str = "authoring Agent (stdout; provider configured by the caller)",
) -> dict[str, Any]:
    pack = pack.resolve(strict=True)
    state = read_state(pack)
    check_blind_inputs(pack, state)
    revealed = state["revealed_at"] is not None
    entries = _files_to_share(pack, state)
    names = {
        name.removeprefix(MATERIALS + "/")
        for role, name, _ in entries
        if role == "materials_index"
    }
    if names != set(state["materials"]):
        raise ValueError("Material files differ from the frozen snapshot")
    items = [
        {
            "role": role,
            "file": name,
            "scope": "index only"
            if role == "materials_index" and not include_materials
            else "complete",
            "file_bytes": path.stat().st_size,
        }
        for role, name, path in entries
    ]
    flow = {"recipient": recipient, "revealed": revealed, "items": items}
    if plan:
        return flow
    context: dict[str, Any] = {
        "plan": flow,
        "materials_index": [],
        "failed_output": [],
        "revealed_at": state["revealed_at"],
    }
    for role, name, path in entries:
        if role == "materials_index":
            expected = state["materials"][name.removeprefix(MATERIALS + "/")]
            member_data = {"file": name, "sha256": expected}
            if include_materials:
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"Material changed since the snapshot: {name}")
                member_data["text"] = data.decode("utf-8-sig")
            context[role].append(member_data)
        elif role == "episode_excerpt":
            context[role] = load_json(path)
        elif role == "instruction":
            context[role] = path.read_text(encoding="utf-8-sig")
        else:
            data = path.read_bytes()
            if role == "final_candidate":
                prefix = (
                    CANDIDATE_ARCHIVE
                    if name.startswith(CANDIDATE_ARCHIVE + "/")
                    else PASSING_SAMPLE
                )
                member = name.removeprefix(prefix + "/")
                if (
                    hashlib.sha256(data).hexdigest()
                    != state["candidate_hashes"][member]
                ):
                    raise ValueError(
                        "Original candidate changed while preparing author context"
                    )
            try:
                payload = {"encoding": "utf-8", "text": data.decode("utf-8-sig")}
            except UnicodeDecodeError:
                payload = {
                    "encoding": "base64",
                    "data": base64.b64encode(data).decode("ascii"),
                }
            context.setdefault(role, []).append({"file": name, **payload})
    return context


def reveal(pack: Path, slice_dir: Path | None = None) -> dict[str, Any]:
    pack = pack.resolve(strict=True)
    with pack_lock(pack):
        state = read_state(pack)
        require_uncontaminated(state)
        check_blind_inputs(pack, state)
        if state["revealed_at"] is not None:
            return {
                "revealed_at": state["revealed_at"],
                "candidate_files": len(state["candidate_hashes"]),
            }
        if slice_dir is None:
            reference = sidecar(pack, "source.json")
            if not reference.exists():
                raise ValueError("Supply the original slice with --slice")
            slice_dir = Path(
                load_json(bundled_path(pack.parent, reference.name))["slice"]
            )
        candidate = bundled_path(slice_dir.resolve(strict=True), "final_candidate")
        destinations = [
            bundled_path(pack, name) for name in (CANDIDATE_ARCHIVE, PASSING_SAMPLE)
        ]
        criteria = read_criteria(pack)
        if len({c.id for c in criteria}) != len(criteria):
            raise ValueError("Duplicate criterion at reveal")
        # Stage and verify every byte before changing the disclosure record.
        with tempfile.TemporaryDirectory(dir=pack.parent) as staging:
            staged = Path(staging) / "candidate"
            _copy_tree(candidate, staged)
            hashes = {name: digest(path) for name, path in tree(staged)}
            if hashes != state["candidate_hashes"]:
                raise ValueError(
                    "Candidate differs from the slice used at initialization"
                )
            for dest in destinations:
                if (
                    dest.exists()
                    and any(dest.iterdir())
                    and {name: digest(path) for name, path in tree(dest)} != hashes
                ):
                    raise ValueError(
                        f"{dest.name} contains work; move it before reveal"
                    )
            for dest in destinations:
                if dest.exists():
                    if any(dest.iterdir()):
                        continue  # Recover after a completed rename without republishing it.
                    dest.rmdir()
                dest.parent.mkdir(parents=True, exist_ok=True)
                copy = Path(staging) / "copy"
                _copy_tree(staged, copy)
                copy.rename(dest)
            state["revealed_at"] = datetime.now(UTC).isoformat()
            state["blind_criteria"] = {c.id: authored_fields(c) for c in criteria}
            write_json(bundled_path(pack, STATE_FILE), state)
        return {"revealed_at": state["revealed_at"], "candidate_files": len(hashes)}
