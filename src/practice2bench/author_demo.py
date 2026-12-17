"""Replay a fixed set of synthetic inputs with the normal authoring commands."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import Any

from . import professional
from .resources import resource
from .taskpack.storage import (
    bundled_path,
    fingerprint,
    load_yaml,
    tree,
    write_json,
    write_yaml,
)
from .taskpack.trust import demo_registry

CASES = {"diligence": "diligence", "research": "research", "repair": "repair-handoff"}

# This covers every shipped input including the executable check. The draft
# check adds a known bug to these exact bytes, never to a user-selected file.
_FIXTURE = "31ba045a517a1d46e0a542b5f672963584daed3e1c05f8888730cbaace966f02"


def _materialize(target: Path) -> None:
    root = resource("examples/repair-handoff")
    names = [
        "brief.yaml",
        "criteria.yaml",
        "interview.txt",
        "fake-judge.json",
        "rationale.json",
        "origins.json",
        "checks/status.py",
        "materials/rules.md",
        "materials/events.csv",
        *(
            f"answers/{kind}/{member}"
            for kind in ("should_pass", "should_fail", "alt_correct", "alt_carbon")
            for member in ("detail.csv", "summary.md")
        ),
    ]
    data = {name: bundled_path(root, name).read_bytes() for name in names}
    hashes = {
        name: hashlib.sha256(content).hexdigest() for name, content in data.items()
    }
    if fingerprint(hashes) != _FIXTURE:
        raise ValueError(
            "The synthetic author demo differs from the installed fixture. Restore the distribution."
        )
    for name, content in data.items():
        output = bundled_path(target, name)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)


def _cli(*args: str | Path) -> dict[str, Any]:
    from .cli import dispatch

    result = dispatch([str(a) for a in args], as_json=True)
    if not isinstance(result, dict):
        raise TypeError("Expected a structured command result")
    return result


def _export(task: Path, out: Path, who: str) -> dict[str, Any]:
    command = ("pack", "export", task, "--out", out, "--audience", who, "--draft")
    plan = _cli(*command, "--plan")
    _cli(*command, "--digest", plan["manifest_sha256"])
    return _cli("pack", "inspect", out, "--digest", plan["manifest_sha256"])


def _cycle(task: Path) -> dict[str, Any]:
    _cli("pack", "validate", task)
    _cli("pack", "calibrate", task, "--judge", "fake", "--plan")
    run = _cli("pack", "calibrate", task, "--judge", "fake")
    view = _cli("pack", "preflight", task)
    view["outcomes"] = {s: o["outcome"] for s, o in run["sample_results"].items()}
    return view


def _run(out: Path, case: str, variant: bool) -> dict[str, Any]:
    ex, work, task = out / "synthetic", out / "work", out / "task"
    repair = case == "repair"
    if repair:
        _materialize(ex)
        revision = "模拟返修中取消行序限制，保留逐单状态和行数检查。"
    else:
        revision = professional.materialize(ex, case, variant)
    inputs = (
        "author",
        "prepare",
        ex / "brief.yaml",
        "--materials",
        ex / "materials",
        "--final",
        ex / "answers/should_pass",
        "--out",
        work,
    )
    _cli(*inputs, "--plan")
    staged = _cli(*inputs)
    _cli(
        "author",
        "confirm",
        work,
        "--digest",
        staged["digest"],
        "--out",
        task,
        "--note",
        "合成演练中的模拟委托人确认工作目标和可用材料。",
    )
    # A solver can try the assignment at this point, before any rubric exists.
    trial = _export(task, out / "solver", "solver")
    interview = (
        "author",
        "context",
        task,
        "--interview",
        "--include-materials",
        "--recipient",
        "offline simulation",
    )
    plan = _cli(*interview, "--plan")
    context = _cli(*interview)
    if (
        plan != context["plan"]
        or context.get("final_candidate")
        or context["revealed_at"]
        or context.get("failed_output")
        or context.get("episode_excerpt")
    ):
        raise ValueError("Unexpected disclosure in the interview")
    write_json(out / "blind-context.json", context)
    private = task / "p2b"
    for name in ("criteria.yaml", "rationale.json", "fake-judge.json"):
        (private / name).write_bytes((ex / name).read_bytes())
    transcript = (ex / "interview.txt").read_text(encoding="utf-8")
    (private / "interview.md").write_bytes(transcript.encode())
    # Audit the actual simulated handoff as well as both sides of the interview.
    audit_input = (out / "blind-context.json").read_bytes() + transcript.encode()
    (out / "blind-interview.txt").write_bytes(audit_input)
    disclosure = () if repair else ("--disclosure", ex / "disclosure.json")
    _cli("author", "audit-transcript", task, out / "blind-interview.txt", *disclosure)
    _cli("author", "reveal", task)
    for kind in (
        "should_fail",
        "alt_correct",
        "alt_carbon" if repair else "wrong_numbers",
    ):
        (private / "samples" / kind).mkdir(exist_ok=True)
        for name, path in tree(ex / "answers" / kind):
            (private / "samples" / kind / name).write_bytes(path.read_bytes())
    (private / "samples/origins.json").write_bytes((ex / "origins.json").read_bytes())
    criterion = "status" if repair else "reasoning"
    if repair:
        check = private / "checks/status.py"
        correct = (ex / "checks/status.py").read_bytes()
        check.write_bytes(
            correct.replace(
                b"and observed == expected",
                b"and observed == expected and list(observed) == sorted(expected)",
            )
        )
        returned = "另一份明细逐单都对，只是换了行序。规则并未要求按单号排序。"
    else:
        (private / "checks/worksheet.py").write_bytes(
            (ex / "checks/worksheet.py").read_bytes()
        )
        returned = (
            "照抄首句就能混过错因检查，换了一种正确的推导却遭误拒。请按证据判分。"
        )
    before = _cycle(task)
    expected = {
        "should_pass": "pass",
        "should_fail": "valid_fail" if repair else "pass",
        "alt_correct": "valid_fail",
        **({"alt_carbon": "pass"} if repair else {"wrong_numbers": "valid_fail"}),
    }
    if (
        before["outcomes"] != expected
        or "accepted_alternative_rejected" not in before["blockers"]
        or (not repair and "counterexample_accepted" not in before["blockers"])
    ):
        raise ValueError(
            "The deliberately flawed check did not reproduce the expected rejection"
        )
    write_json(out / "before.json", before)
    _cli(
        "pack",
        "review",
        task,
        "--decision",
        "return",
        "--criterion",
        criterion,
        "--digest",
        before["digest"],
        "--note",
        "模拟复核 · " + returned,
    )
    if repair:
        check.write_bytes(correct)
        criteria = load_yaml(private / "criteria.yaml")
        criteria[0].update(version=2, basis_available_at_t0="yes")
        write_yaml(private / "criteria.yaml", criteria)
    else:
        (private / "criteria.yaml").write_bytes((ex / "revised.yaml").read_bytes())
        (private / "fake-judge.json").write_bytes(
            (ex / "revised-judge.json").read_bytes()
        )
    after = _cycle(task)
    if (
        after["outcomes"]
        != {**expected, "alt_correct": "pass", "should_fail": "valid_fail"}
        or after["blockers"]
    ):
        raise ValueError(f"Corrected exercise failed preflight: {after['blockers']}")
    _cli(
        "pack",
        "review",
        task,
        "--decision",
        "revise",
        "--criterion",
        criterion,
        "--digest",
        after["digest"],
        "--note",
        "模拟返修 · " + revision,
    )
    view = _cli("pack", "preflight", task, "--html", out / "review.html")
    reviewer = _export(task, out / "reviewer", "reviewer")
    result = {
        "case": case,
        "variant": variant,
        "calibration_gaps": view["calibration_gaps"],
        "synthetic": True,
        "live_calls": 0,
        "stage": view["stage"],
        "approved": False,
        "before": before["outcomes"],
        "after": after["outcomes"],
        "revision_before": before["revision_sha256"],
        "revision_after": after["revision_sha256"],
        "blockers": view["blockers"],
        "warnings": view["warnings"],
        "independent_alternatives": view["independent_alternatives"],
        "solver": trial,
        "reviewer": reviewer,
        "html": str(out / "review.html"),
        "task": str(task),
        "next": view["next"],
    }
    if not repair:
        result["disclosure"] = view["disclosure"]
    write_json(out / "receipt.json", result)
    return result


def demo(
    output: Path | None = None, *, case: str = "diligence", variant: bool = False
) -> dict[str, Any]:
    if case not in CASES or (case == "repair" and variant):
        raise ValueError("Choose diligence or research for a variant")
    target = output or Path("runs") / (case + "-" + uuid.uuid4().hex[:10])
    if target.exists() or target.is_symlink():
        raise ValueError("Choose a new directory for the offline demo")
    out = target.resolve()
    if out.is_relative_to(resource("examples").resolve()):
        raise ValueError("Put the demo outside the published example")
    out.mkdir(parents=True, exist_ok=False)
    token = demo_registry.set(out / "local-state")
    try:
        return _run(out, case, variant)
    finally:
        demo_registry.reset(token)
