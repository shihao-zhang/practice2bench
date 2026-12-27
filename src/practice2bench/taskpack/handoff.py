"""Write disjoint, portable views for a solver or reviewer, without uploading anything."""

from __future__ import annotations

import hashlib
import json
import tempfile
from contextlib import nullcontext
from pathlib import Path
from typing import Any

from .blind import require_uncontaminated
from .deliverables import read_deliverables, validate_deliverables
from .models import WorkSource
from .pack import MATERIALS, _verify_files, read_state, read_task, validate_pack
from .preflight import preflight
from .samples import SAMPLES
from .storage import bundled_path, digest, load_json, pack_lock, tree
from .submission import Audience, Manifest, Member


def _json(obj: object) -> bytes:
    return (
        json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _solver(task: Path) -> dict[str, bytes]:
    state = read_state(task)
    meta = read_task(task)
    require_uncontaminated(state)
    # A reconstructed assignment has an explicitly confirmed instruction and
    # delivery contract even before there is a rubric or a reference answer.
    if isinstance(meta.source, WorkSource):
        _verify_files(task, state)
        if (
            meta.source.model_dump() != state["source"]
            or not state["answerable_attested"]
        ):
            raise ValueError("Trial requires a confirmed work brief")
    else:
        validate_pack(task, persist=False)
    files = {
        "instruction.md": bundled_path(task, "instruction.md").read_bytes(),
        "context.json": _json(load_json(bundled_path(task, "p2b/context.json"))),
        "deliverables.json": _json(read_deliverables(task)),
        "assignment.json": _json({"test_point": meta.test_point, "tools": meta.tools}),
    }
    for name, expected in state["materials"].items():
        data = bundled_path(task, f"{MATERIALS}/{name}").read_bytes()
        if _hash(data) != expected:
            raise ValueError(f"Material changed during export: {name}")
        files["materials/" + name] = data
    return files


def _reviewer(task: Path, report: dict[str, Any]) -> dict[str, bytes]:
    # Rebuild the public rubric. The original YAML can contain comments,
    # private failed-answer quotations and check names.
    files = _solver(task)
    files["rubric.json"] = _json(report["criteria"])
    files["evidence.json"] = _json(
        {
            k: report[k]
            for k in (
                "id",
                "family",
                "version",
                "revision_sha256",
                "stage",
                "samples",
                "difficulty_source",
                "rationale",
                "audit",
                "disclosure",
                "warnings",
                "blockers",
                "calibrated_at",
                "independent_alternatives",
                "judges",
            )
            if k != "disclosure" or k in report
        }
    )
    contract = read_deliverables(task)
    for source in report["samples"]:
        name = source["sample"]
        root = bundled_path(task, f"{SAMPLES}/{name}")
        if {n for n, _ in tree(root)} != set(contract):
            raise ValueError(f"Sample {name} differs from the delivery contract")
        for member in contract:
            files[f"samples/{name}/{member}"] = bundled_path(root, member).read_bytes()
    return files


def _assemble(
    task: Path, audience: Audience, draft: bool
) -> tuple[dict[str, bytes], Manifest]:
    if draft and audience == "solver":
        files = _solver(task)
    else:
        report = preflight(task)
        if not draft and report["stage"] != "approved":
            raise ValueError(
                "An explicit approval of this evidence is required. Use --draft for trial or review."
            )
        files = _reviewer(task, report) if audience == "reviewer" else _solver(task)
        if preflight(task)["digest"] != report["digest"]:
            raise ValueError("Task changed during export. Review the updated evidence.")
    validate_deliverables(list(files))
    members = [
        Member(path=name, bytes=len(data), sha256=_hash(data))
        for name, data in sorted(files.items())
    ]
    manifest = Manifest(
        audience=audience, stage="draft" if draft else "approved", files=members
    )
    files["manifest.json"] = _json(manifest.model_dump(mode="json"))
    return files, manifest


def _verify_layout(root: Path, manifest: Manifest) -> None:
    names = validate_deliverables([member.path for member in manifest.files])
    contract = validate_deliverables(load_json(bundled_path(root, "deliverables.json")))
    base = {"instruction.md", "assignment.json", "deliverables.json", "context.json"}
    allowed = base | {n for n in names if n.startswith("materials/")}
    if manifest.audience == "reviewer":
        allowed.update({"rubric.json", "evidence.json"})
        report = load_json(bundled_path(root, "evidence.json"))
        for row in report["samples"]:
            name = row["sample"]
            if not isinstance(name, str) or "/" in name:
                raise ValueError("Invalid reviewer sample name")
            allowed.update(f"samples/{name}/{item}" for item in contract)
    if set(names) != allowed:
        raise ValueError("Manifest members do not match the audience")


def inspect_export(root: Path, expected: str | None = None) -> dict[str, Any]:
    """Check bytes and names offline. A digest from a separate channel pins the manifest."""
    path = bundled_path(root, "manifest.json")
    actual = digest(path)
    if expected is not None and expected != actual:
        raise ValueError("Manifest digest differs from the handoff")
    manifest = Manifest.model_validate(load_json(path))
    seen = {name for name, _ in tree(root)}
    if seen != {"manifest.json", *(m.path for m in manifest.files)}:
        raise ValueError("Unexpected or missing file in handoff")
    _verify_layout(root, manifest)
    for m in manifest.files:
        file = bundled_path(root, m.path)
        if file.stat().st_size != m.bytes or digest(file) != m.sha256:
            raise ValueError(f"Handoff file differs from the manifest: {m.path}")
    return {
        "audience": manifest.audience,
        "stage": manifest.stage,
        "manifest_sha256": actual,
        "file_count": len(manifest.files),
        "verified": True,
        "pinned": expected is not None,
    }


def export_pack(
    task: Path,
    out: Path,
    audience: Audience,
    *,
    draft: bool = False,
    plan: bool = False,
    expected: str | None = None,
) -> dict[str, Any]:
    task = task.resolve(strict=True)
    if out.resolve().is_relative_to(task) or out.exists() or out.is_symlink():
        raise ValueError("Choose a new export directory outside the task")
    with nullcontext() if plan else pack_lock(task):
        files, manifest = _assemble(task, audience, draft)
        sha = _hash(files["manifest.json"])
        if expected is not None and expected != sha:
            raise ValueError("The planned manifest changed. Review --plan again.")
        summary = {
            **manifest.model_dump(mode="json"),
            "manifest_sha256": sha,
            "manifest_bytes": len(files["manifest.json"]),
            "out": str(out),
            "recipient": "local directory only",
        }
        if not plan:
            out.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out.parent) as temp:
                stage = Path(temp) / "bundle"
                for name, data in files.items():
                    target = bundled_path(stage, name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                inspect_export(stage, sha)
                if out.exists() or out.is_symlink():
                    raise ValueError("Export destination exists")
                stage.rename(out)
    return {**summary, "written": not plan}
