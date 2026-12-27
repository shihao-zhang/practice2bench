"""Local expert effort and institution-reported intake, counted by family."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StrictBool, StrictInt

from practice2bench.taskpack.models import Digest, Identifier, Model
from practice2bench.taskpack.storage import load_json

from .core import OUTCOMES, Run, compare_runs, read_runs
from .views import incomplete_judge

Workflow = Literal["usual", "assisted"]
Minutes = Annotated[StrictInt, Field(ge=0)]
Issue = Literal[
    "missing_evidence",
    "unclear_scope",
    "narrow_rubric",
    "professional_disagreement",
    "model_error",
    "tool_error",
    "other",
]


class Entry(Model):
    """One assignment, including abandoned work. References are opaque local labels."""

    id: Identifier
    workflow: Workflow
    synthetic: StrictBool = False
    task_id: Identifier | None = None
    family: Identifier | None = None
    pack_revision: Digest | None = None
    solver_sha256: Digest | None = None
    answer_sha256: Digest | None = None
    author: Identifier | None = None
    reviewer: Identifier | None = None
    author_minutes: Minutes | None = None
    peer_minutes: Minutes | None = None
    revisions: Minutes | None = None
    issues: list[Issue] = Field(default_factory=list)
    blind_first: StrictBool = False
    peer_review: Literal[
        "pending",
        "agreed",
        "resolved",
        "disagreement",
        "missing_evidence",
        "task_defect",
    ] = "pending"
    peer_ref: Identifier | None = None
    decision: Literal["pending", "accepted", "rejected", "abandoned"] = "pending"
    institution_ref: Identifier | None = None
    novelty: Literal["unknown", "new", "existing"] = "unknown"
    retest_ref: Identifier | None = None


def _signal(
    entry: Entry, aa: list[Run], ab: list[Run]
) -> tuple[str | None, str | None]:
    """Use the same single-task inference as p2b report, with stricter pilot attribution."""
    runs = aa + ab
    if not runs:
        return None, "missing_retest"
    if any(incomplete_judge(r) or r.judge_error_only for r in runs):
        return None, "incomplete_judging"
    if any(r.outcome not in {"pass", "valid_fail"} for r in runs):
        return None, "discarded_attempts"
    if any(r.recorded_judge for r in runs):
        return None, "recorded_judge"
    if not entry.pack_revision or any(
        not r.explicit_pack_revision
        or r.pack_revision != entry.pack_revision
        or r.family != entry.family
        for r in runs
    ):
        return None, "pack_mismatch"
    if not aa or not ab:
        return None, "missing_baseline" if not aa else "missing_comparison"
    ref = aa[0].config
    others = {r.config for r in ab} - {ref}
    if (
        any(r.config != ref for r in aa)
        or len(others) != 1
        or not any(r.config == ref for r in ab)
    ):
        return None, "expected_one_baseline_and_one_pair"
    other = next(iter(others))
    if any(
        not r.revision
        or not r.eligible_task
        or not r.effective_config
        or not r.info.get("combo_sha256")
        for r in runs
    ):
        return None, "missing_trial_identity"
    if any(
        r.info.get("phase") not in {None, phase}
        for phase, pool in (("aa", aa), ("ab", ab))
        for r in pool
    ):
        return None, "wrong_phase"
    # A different harness can answer a product question, but cannot establish model separation.
    profiles = {r.info.get("non_model_sha256") for r in runs}
    if len(profiles) != 1 or not all(profiles):
        return None, "unmatched_conditions"
    models = {r.info.get("actual_model") for r in runs}
    if (
        len(models) != 2
        or not all(models)
        or len({r.effective_config for r in runs}) != 2
    ):
        return None, "model_identity"
    try:
        report = compare_runs(ab, aa, aa=ref, ab=(ref, other))
    except ValueError:
        return None, "incomparable_runs"
    pair = report["tasks"][0]["ab"]
    if pair["conclusion"] == "inconclusive":
        return None, str(pair["reason"] or "inconclusive")
    return str(pair["conclusion"]), None


def _evaluate(
    entry: Entry, aa: list[Run], ab: list[Run], shared: set[str], known: set[str]
) -> dict[str, Any]:
    accepted = entry.decision == "accepted"
    gaps = []
    if not accepted:
        gaps.append("decision_" + entry.decision)
    if accepted and not entry.institution_ref:
        gaps.append("missing_intake_evidence")
    if not entry.family:
        gaps.append("missing_family")
    elif entry.family in known:
        gaps.append("existing_family")
    elif entry.family in shared:
        gaps.append("shared_family")
    elif entry.novelty != "new":
        gaps.append("unknown_novelty")
    admitted = not gaps
    if not (
        entry.blind_first
        and entry.reviewer
        and entry.author
        and entry.reviewer != entry.author
        and (entry.peer_ref or entry.answer_sha256)
    ):
        gaps.append("independent_review_unconfirmed")
    if entry.peer_review not in {"agreed", "resolved"}:
        gaps.append("peer_" + entry.peer_review)
    peer_ready = not gaps
    if not entry.retest_ref:
        gaps.append("missing_retest_review")
    direction, issue = _signal(entry, aa, ab)
    assessed = not gaps and (
        issue is None or issue in {"not_significant", "within_aa_spread"}
    )
    if issue:
        gaps.append(issue)
    outcomes = Counter(r.outcome for r in aa + ab)
    return {
        "id": entry.id,
        "workflow": entry.workflow,
        "family": entry.family,
        "decision": entry.decision,
        "peer_review": entry.peer_review,
        "new_accepted": admitted,
        "peer_ready": peer_ready,
        "assessed": assessed,
        "confirmed": not gaps,
        "gaps": gaps,
        "direction": direction,
        "reference": aa[0].config if aa else None,
        "comparators": sorted({r.config for r in ab}),
        "baseline_runs": len(aa),
        "comparison_runs": len(ab),
        "outcomes": {status: outcomes[status] for status in OUTCOMES},
    }


def _summary(entries: list[Entry], rows: list[dict[str, Any]]) -> dict[str, Any]:
    def families(key: str) -> set[str]:
        return {r["family"] for r in rows if r[key]}

    def rate(value: int, available: bool) -> float | None:
        return round(6000 * value / total, 3) if total and available else None

    lacking = [
        r.id for r in entries if r.author_minutes is None or r.peer_minutes is None
    ]
    total = (
        None
        if lacking or not entries
        else sum((r.author_minutes or 0) + (r.peer_minutes or 0) for r in entries)
    )
    missing_intake = any(
        r["decision"] == "pending"
        or (
            r["decision"] == "accepted"
            and {
                "missing_intake_evidence",
                "missing_family",
                "unknown_novelty",
            }.intersection(r["gaps"])
        )
        for r in rows
    )
    admitted = families("new_accepted")
    confirmed = families("confirmed")
    assessed = families("assessed")
    pending = admitted - assessed
    return {
        "assignments": len(entries),
        "decisions": dict(Counter(r.decision for r in entries)),
        "issues": dict(Counter(issue for r in entries for issue in set(r.issues))),
        "peer_reviews": dict(Counter(r.peer_review for r in entries)),
        "expert_minutes": total,
        "missing_minutes": lacking,
        "revisions": sum(r.revisions or 0 for r in entries)
        if entries and all(r.revisions is not None for r in entries)
        else None,
        "new_accepted_families": len(admitted),
        "peer_reviewed_families": len(families("peer_ready")),
        "confirmed_families": len(confirmed),
        "awaiting_evidence": sorted(pending),
        "no_clear_separation": sorted(assessed - confirmed),
        "new_accepted_per_100h": rate(len(admitted), not missing_intake),
        "confirmed_per_100h": rate(len(confirmed), not missing_intake and not pending),
    }


def report(
    paths: list[Path], baseline: list[Path], measured: list[Path]
) -> dict[str, Any]:
    entries = [Entry.model_validate(load_json(path)) for path in paths]
    if len({r.synthetic for r in entries}) != 1:
        raise ValueError("Keep synthetic exercises separate from real pilots")
    if len({r.id for r in entries}) != len(entries):
        raise ValueError("Duplicate pilot entry id")
    task_ids = [r.task_id for r in entries if r.task_id]
    if len(task_ids) != len(set(task_ids)):
        raise ValueError(
            "Duplicate task id. Retain one entry including all its revisions."
        )
    revisions: dict[str, str] = {}
    for entry in entries:
        if (
            entry.pack_revision
            and entry.family
            and revisions.setdefault(entry.pack_revision, entry.family) != entry.family
        ):
            raise ValueError("A single frozen revision cannot belong to two families")
    workflows: dict[str, set[str]] = defaultdict(set)
    for r in entries:
        if r.family:
            workflows[r.family].add(r.workflow)
    shared = {k for k, v in workflows.items() if len(v) > 1}
    known = {r.family for r in entries if r.family and r.novelty == "existing"}
    aa = read_runs(baseline) if baseline else []
    ab = read_runs(measured) if measured else []
    if any(run.task not in task_ids for run in aa + ab):
        raise ValueError("Supply only runs belonging to the listed assignments")
    # Same-task overlap is retained for diagnosis and rejected by compare_runs.
    earlier = {r.id: r.task for r in aa}
    if any(r.id in earlier and earlier[r.id] != r.task for r in ab):
        raise ValueError("Duplicate run_id across different tasks")
    rows = [
        _evaluate(
            r,
            [a for a in aa if a.task == r.task_id],
            [b for b in ab if b.task == r.task_id],
            shared,
            known,
        )
        for r in entries
    ]
    return {
        "synthetic": entries[0].synthetic,
        "descriptive_only": True,
        "shared_families": sorted(shared),
        "entries": rows,
        "workflows": {
            name: _summary(
                [r for r in entries if r.workflow == name],
                [x for x in rows if x["workflow"] == name],
            )
            for name in ("usual", "assisted")
        },
    }
