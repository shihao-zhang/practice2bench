"""Prepare a local, reviewable assignment without fabricating a failed trajectory."""

from __future__ import annotations

import hashlib
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from practice2bench.episode.cli import parse_episode

from .blind import audit_status, check_blind_inputs
from .commitment import audit_current
from .deliverables import validate_deliverables
from .models import EpisodeReference, WorkBrief, WorkConfirmation, WorkSnapshot
from .pack import (
    decision_scope,
    init_pack,
    read_criteria,
    read_state,
    read_task,
    validate_pack,
)
from .storage import (
    bundled_path,
    digest,
    fingerprint,
    load_json,
    load_yaml,
    pack_lock,
    tree,
    write_json,
)

_INTERVIEW_PLAN = (
    "author context TASK --interview --include-materials --recipient SERVICE --plan"
)


def _inputs(root: Path, names: list[str]) -> dict[str, Path]:
    result = {}
    for name in validate_deliverables(names):
        if name.partition("/")[0].casefold() == "manifest.json":
            raise ValueError("manifest.json is reserved for the material inventory")
        file = bundled_path(root, name)
        if not file.is_file():
            raise ValueError(f"Missing selected material: {name}")
        result[name] = file
    return result


def _episode(path: Path) -> EpisodeReference:
    raw = path.read_bytes()
    episode = parse_episode(raw)
    return EpisodeReference(
        harness=episode.source.agent,
        trace_sha256=episode.source.sha256,
        episode_sha256=hashlib.sha256(raw).hexdigest(),
    )


def _freeze(files: dict[str, Path], target: Path) -> dict[str, str]:
    hashes = {}
    for name, path in files.items():
        data = path.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError as exc:
            raise ValueError(
                f"Provide a reviewed UTF-8 text export for {name}"
            ) from exc
        if "\x00" in text:
            raise ValueError(f"Expected plain text for {name}")
        hashes[name] = hashlib.sha256(data).hexdigest()
        output = bundled_path(target, name)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
    return hashes


def _summary(snapshot: WorkSnapshot) -> dict[str, Any]:
    brief = snapshot.brief
    return {
        "stage": "clarify" if brief.open_questions else "confirm_work",
        "brief": brief.model_dump(mode="json"),
        # Derived views only. The reviewed digest still covers the entire snapshot.
        "confirmation_view": {
            "private_brief": {
                "role": brief.role,
                "recipient": brief.recipient,
                "goal": brief.goal,
                "assumptions": brief.assumptions,
            },
            "solver": {
                "instruction": brief.instruction + "\n",
                "materials": list(snapshot.materials),
                "deliverables": brief.deliverables,
                "test_point": brief.test_point,
            },
        },
        "digest": fingerprint(snapshot.model_dump(mode="json")),
        "episode_count": len(snapshot.episodes),
        "candidate_files": len(snapshot.candidate),
        "question": brief.open_questions[0]
        if brief.open_questions
        else "只看接手人可见的委托和材料，还有哪条会改变判断的条件没说清？",
        "next": "author prepare" if brief.open_questions else "author confirm",
    }


def prepare_work(
    brief_path: Path,
    materials: Path,
    out: Path,
    *,
    episodes: list[Path],
    final: Path | None,
    plan: bool,
) -> dict[str, Any]:
    """Select named inputs only. Private references never enter the SUT context."""
    brief = WorkBrief.model_validate(load_yaml(brief_path))
    if brief.test_point == "first_decision":
        brief.instruction = decision_scope(brief.instruction)
    validate_deliverables(brief.deliverables)
    root = materials.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("--materials must name a directory")
    inputs = _inputs(root, [item.file for item in brief.materials])
    refs = [_episode(p) for p in episodes]
    if len({ref.trace_sha256 for ref in refs}) != len(refs):
        raise ValueError("Repeated source episode")
    candidates = {}
    if final is not None:
        private = final.resolve(strict=True)
        candidates = dict(tree(private))
        if set(candidates) != set(brief.deliverables):
            raise ValueError("Candidate files must match the declared deliverables")
    preview = {
        "recipient": "local work directory",
        "materials": list(inputs),
        "episode_digests_only": len(refs),
        "candidate_files": list(candidates),
        "deliverables": brief.deliverables,
        "blind_context": ["instruction.md", *inputs],
    }
    if plan:
        return preview
    if out.exists():
        raise ValueError("Choose a new work directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "work"
        stage.mkdir()
        (stage / "failed_output").mkdir()
        (stage / "final_candidate").mkdir()
        frozen = _freeze(inputs, stage / "materials")
        withheld = _freeze(candidates, stage / "final_candidate")
        if set(frozen.values()) & set(withheld.values()):
            raise ValueError(
                "Candidate content is also present in the selected materials"
            )
        snapshot = WorkSnapshot(
            brief=brief,
            episodes=refs,
            materials=frozen,
            candidate=withheld,
            prepared_at=datetime.now(UTC),
        )
        write_json(stage / "work.json", snapshot.model_dump(mode="json"))
        write_json(
            stage / "materials/manifest.json",
            {"files": [{"path": name, "sha256": sha} for name, sha in frozen.items()]},
        )
        stage.rename(out)
    return {**_summary(snapshot), "plan": preview}


def _snapshot(work: Path) -> WorkSnapshot:
    snapshot = WorkSnapshot.model_validate(load_json(bundled_path(work, "work.json")))
    validate_deliverables(snapshot.brief.deliverables)
    if set(snapshot.materials) != {x.file for x in snapshot.brief.materials}:
        raise ValueError("Work material inventory has changed")
    for directory, expected in (
        ("materials", snapshot.materials),
        ("final_candidate", snapshot.candidate),
        ("failed_output", {}),
    ):
        seen = {
            name: digest(path)
            for name, path in tree(bundled_path(work, directory))
            if not (directory == "materials" and name == "manifest.json")
        }
        if seen != expected:
            raise ValueError(
                f"Work evidence changed in {directory}. Prepare a new brief."
            )
    return snapshot


def confirm_work(work: Path, out: Path, expected: str, note: str) -> dict[str, Any]:
    """Bind the human confirmation to the precise review copy."""
    with pack_lock(work):
        snapshot = _snapshot(work)
        if _summary(snapshot)["digest"] != expected:
            raise ValueError("Confirmation digest differs from the reviewed brief")
        if snapshot.brief.open_questions:
            raise ValueError("Resolve the open questions and prepare a new brief")
        confirmation = WorkConfirmation(
            snapshot=snapshot, note=note, confirmed_at=datetime.now(UTC)
        )
        result = init_pack(
            work,
            out,
            snapshot.brief.id,
            snapshot.brief.family,
            confirmation=confirmation,
        )
    return {**result, "stage": "blind_interview", "next": _INTERVIEW_PLAN}


def author_status(folder: Path) -> dict[str, Any]:
    """Return one next action, avoiding premature disclosure of the candidate."""
    if (folder / "work.json").is_file():
        return _summary(_snapshot(folder))
    state = read_state(folder)
    check_blind_inputs(folder, state)
    task = read_task(folder)
    audit = audit_status(state)
    criteria = read_criteria(folder)
    result: dict[str, Any] = {
        "id": task.id,
        "test_point": task.test_point,
        "audit": audit,
        "criteria": len(criteria),
        "revealed": bool(state["revealed_at"]),
        "scoring_eligible": False,
    }
    if audit == "contaminated":
        stage, action = (
            "quarantined",
            "rebuild from the source"
            if state["revealed_at"]
            else "repeat blind interview",
        )
    elif not state["revealed_at"]:
        if not criteria:
            stage, action = "blind_interview", _INTERVIEW_PLAN
        elif audit == "not_audited" or not audit_current(folder, state):
            stage, action = (
                "audit",
                "author audit-transcript TASK INTERVIEW --disclosure PRIVATE.json",
            )
        else:
            stage, action = "reveal", "author reveal"
    else:
        try:
            frozen = validate_pack(folder, persist=False)
        except ValueError as exc:
            result["detail"] = str(exc)
            stage, action = "draft", "pack validate"
        else:
            result.update(
                revision_sha256=frozen["revision_sha256"],
                scoring_eligible=frozen["scoring_eligible"],
            )
            if not frozen["scoring_eligible"]:
                stage, action = "archive", "review answerability and evidence"
            else:
                from .preflight import preflight

                check = preflight(folder)
                result.update(blockers=check["blockers"], warnings=check["warnings"])
                if check["stage"] == "blocked" and not check["calibrated_at"]:
                    stage, action = "calibrate", "pack calibrate --plan"
                else:
                    stage, action = check["stage"], check["next"]
    return {**result, "stage": stage, "next": action}
