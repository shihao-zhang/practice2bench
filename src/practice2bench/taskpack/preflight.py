"""Local preflight over previously frozen evidence. Never run the task or its checks."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .coverage import COVERAGE, boundary_view
from .deliverables import read_deliverables
from .disclosure import disclosure_summary
from .models import Anchor, Criterion
from .pack import MATERIALS, read_criteria, read_state, read_task, validate_pack
from .samples import SAMPLES, sample_digest
from .storage import (
    bundled_path,
    digest,
    fingerprint,
    load_json,
    pack_lock,
    tree,
    write_json,
)
from .submission import Decision, Rationale, ReviewedSample, ReviewEntry, ReviewHistory

HISTORY = "p2b/submission-reviews.json"
RATIONALE = "p2b/rationale.json"


def _review_digest(evidence: str, entries: list[dict[str, Any]]) -> str:
    return fingerprint({"evidence": evidence, "entries": entries})


def matched_return_outcomes(report: dict[str, Any]) -> dict[str, str | None]:
    """Compare only the same answer and expectation at the most recent return."""
    previous = next(
        (h for h in reversed(report["history"]) if h["decision"] == "return"), None
    )
    if not previous:
        return {}
    evidence = previous.get("sample_evidence", {})
    return {
        sample["sample"]: previous["sample_outcomes"][sample["sample"]]
        for sample in report["samples"]
        if evidence.get(sample["sample"])
        == {
            "artifact_sha256": sample["artifact_sha256"],
            "expected": sample["expected"],
        }
    }


def _history(task: Path, task_id: str) -> ReviewHistory:
    path = bundled_path(task, HISTORY)
    if not path.exists():
        return ReviewHistory(task_id=task_id)
    log = ReviewHistory.model_validate(load_json(path))
    if log.task_id != task_id:
        raise ValueError("Review belongs to a different task")
    previous: list[dict[str, Any]] = []
    for item in log.entries:
        if _review_digest(item.evidence_sha256, previous) != item.reviewed_sha256:
            raise ValueError(
                "Review history is inconsistent. Restore the reviewed records."
            )
        previous.append(item.model_dump(mode="json"))
    if log.entries_sha256 != fingerprint(previous):
        raise ValueError(
            "Review history checksum changed. Restore the original records."
        )
    return log


def _anchor(task: Path, source: Anchor) -> dict[str, Any]:
    path = bundled_path(task, f"{MATERIALS}/{source.file}")
    text = path.read_text(encoding="utf-8-sig")
    first = text.index(source.quote)
    line = 1 + text.count("\n", 0, first)
    return {
        "file": source.file,
        "quote": source.quote,
        "first_line": line,
        "last_line": line + source.quote.count("\n"),
        "quote_sha256": hashlib.sha256(source.quote.encode()).hexdigest(),
        "ambiguous": text.find(source.quote, first + 1) != -1,
    }


def _criterion(
    task: Path, c: Criterion, row: dict[str, Any], warnings: list[str]
) -> dict[str, Any]:
    anchors = [_anchor(task, a) for a in c.anchors]
    if any(a["ambiguous"] for a in anchors):
        warnings.append(f"ambiguous_quote:{c.id}")
    if not c.scored and not c.feedback_only:
        warnings.append(f"excluded_from_scoring:{c.id}")
    elif c.scored and row["coverage"] != "both":
        warnings.append(f"{row['coverage']}:{c.id}")
    if row["needs_human_review"] and c.scored:
        warnings.append(f"judge_needs_human_review:{c.id}")
    if c.basis == "personal_preference" and not c.feedback_only:
        warnings.append(f"personal_preference:{c.id}")
    return {
        **row,
        "statement": c.statement,
        **({"claim_quote": c.claim_quote} if c.claim_quote is not None else {}),
        **({"feedback_only": True} if c.feedback_only else {}),
        "basis": c.basis,
        "method": c.method,
        "scored": c.scored,
        "weight": c.weight,
        "clarifiable": c.clarifiable,
        "drafted_after_reveal": c.drafted_after_reveal,
        "basis_available_at_t0": c.basis_available_at_t0,
        "sources": anchors,
    }


def _samples(
    task: Path,
    frozen: dict[str, Any],
    view: dict[str, Any],
    blockers: list[str],
    warnings: list[str],
) -> list[dict[str, Any]]:
    sources = view["origins"]["samples"]
    kinds = {s["kind"] for s in sources.values()}
    for kind in ("should_pass", "should_fail"):
        if kind not in kinds:
            blockers.append(f"missing_sample:{kind}")
    if "alt_correct" not in kinds:
        warnings.append("missing_sample:alt_correct")
    observed = {
        o["sample"]: o for o in view["observations"] if o["sample"] != "adjacent"
    }
    if len(observed) != sum(o["sample"] != "adjacent" for o in view["observations"]):
        raise ValueError("Duplicate samples in calibration")
    contract = set(read_deliverables(task))
    samples = []
    for name, source in sorted(sources.items()):
        if source["kind"] == "adjacent":
            continue
        directory = bundled_path(task, f"{SAMPLES}/{name}")
        files = {member for member, _ in tree(directory)}
        artifact = sample_digest(directory)
        if files != contract:
            blockers.append(f"sample_delivery_mismatch:{name}")
        item = observed.get(name)
        expected = "valid_fail" if source["kind"] == "should_fail" else "pass"
        if item is None:
            blockers.append(f"calibrate:{name}")
        else:
            if (
                item["task_revision"] != frozen["revision_sha256"]
                or item["task_id"] != frozen["id"]
                or item["side"] != ("outside" if expected == "valid_fail" else "inside")
                or item["artifact_sha256"] != artifact
            ):
                raise ValueError(
                    f"Invalid calibration receipt for {name}. Recalibrate the task."
                )
            if item["outcome"] != expected:
                blockers.append(f"unexpected_result:{name}:{item['outcome']}")
            if not item["evidence"]:
                warnings.append(f"no_answer_locations:{name}")
        samples.append(
            {
                "sample": name,
                "kind": source["kind"],
                "origin": source["origin"],
                "expected": expected,
                "outcome": item["outcome"] if item else None,
                "evidence": item["evidence"] if item else {},
                "artifact_sha256": artifact,
            }
        )
    if any(name not in sources for name in observed):
        raise ValueError("Undeclared sample in calibration. Recalibrate the task.")
    return samples


def _snapshot(task: Path) -> dict[str, Any]:
    frozen = validate_pack(task, persist=False)
    state = read_state(task)
    meta = read_task(task)
    receipt = bundled_path(task, COVERAGE)
    pinned = state.get("calibration_sha256")
    if receipt.is_file() and pinned and pinned != fingerprint(load_json(receipt)):
        raise ValueError("Invalid calibration receipt checksum. Recalibrate the task.")
    view = boundary_view(task, frozen)
    blockers: list[str] = []
    warnings: list[str] = list(view["warnings"])
    disclosure = disclosure_summary(state)
    if disclosure and disclosure["status"] != "no_echo_detected":
        warnings.append("disclosure:" + disclosure["status"])
    if not frozen["scoring_eligible"]:
        blockers.append("ineligible_task")
    for review in reversed(state.get("task_reviews", [])):
        if (
            review.get("task_id") == meta.id
            and review.get("revision_sha256") == frozen["revision_sha256"]
        ):
            if review.get("decision") == "task_defect":
                blockers.append("confirmed_task_defect")
            break
    if not state["revealed_at"]:
        blockers.append("unfinished_interview")
    if frozen["interview_audit"] == "not_audited" or not any(
        a.get("reveal_cutoff") is None
        and a.get("status") in {"clean", "no_comparable_fragments"}
        for a in state.get("transcript_audits", [])
    ):
        blockers.append("missing_interview_audit")
    elif frozen["interview_audit"] == "no_comparable_fragments":
        warnings.append("no_comparable_fragments")
    if view["calibrated_at"] is None:
        blockers.append(
            "sample_calibration_stale"
            if "sample_calibration_stale" in warnings
            else "samples_not_calibrated"
        )
    if "fake" in view["judges"]:
        warnings.append("recorded_judge_only")
    rationale_file = bundled_path(task, RATIONALE)
    rationale = (
        Rationale.model_validate(load_json(rationale_file)).model_dump()
        if rationale_file.is_file()
        else None
    )
    if not rationale:
        warnings.append("explain_professional_decision")
    criteria = [
        _criterion(task, c, row, warnings)
        for c, row in zip(read_criteria(task), view["criteria"], strict=True)
    ]
    if not any(c["scored"] for c in criteria):
        blockers.append("no_scored_criteria")
    samples = _samples(task, frozen, view, blockers, warnings)
    if any(c["unexpected_rejections"] for c in criteria):
        blockers.append("accepted_alternative_rejected")
    if view["unexpected_acceptances"]:
        blockers.append("counterexample_accepted")
    if any(s["sample"] == "adjacent" for s in view["observations"]):
        warnings.append("review_adjacent_task_separately")
    if any(c["unresolved"] and c["scored"] for c in criteria):
        warnings.append("unresolved_judgments")
    if (
        not bundled_path(task, "p2b/interview.md")
        .read_text(encoding="utf-8-sig")
        .strip()
    ):
        warnings.append("missing_interview_notes")
    return {
        "id": meta.id,
        "family": meta.family,
        "version": meta.version,
        "revision_sha256": frozen["revision_sha256"],
        "test_point": meta.test_point,
        "difficulty_source": meta.difficulty_source,
        "audit": frozen["interview_audit"],
        **({"disclosure": disclosure} if disclosure else {}),
        "deliverables": read_deliverables(task),
        "criteria": criteria,
        "samples": samples,
        "rationale": rationale,
        "judges": view["judges"],
        "independent_alternatives": view["independent_alternatives"],
        "calibrated_at": view["calibrated_at"],
        "blockers": blockers,
        "warnings": list(dict.fromkeys(w for w in warnings if w not in blockers)),
    }


def _calibration_gaps(data: dict[str, Any]) -> list[str]:
    """Diagnostics derived from the reviewed evidence, not new approval rules."""
    samples = {item["sample"]: item for item in data["samples"]}
    rules = [
        c
        for c in data["criteria"]
        if c["scored"]
        and c["basis"] != "personal_preference"
        and (c["weight"] < 0 or not c["clarifiable"])
    ]
    if not rules:
        return ["no_decision_rule"]
    gaps = []
    for c in rules:
        cid = c["id"]
        if not any(
            name in samples
            and samples[name]["kind"] == "alt_correct"
            and samples[name]["outcome"] == "pass"
            for name in c["inside"]
        ):
            gaps.append(f"missing_accepted_alternative:{cid}")
        rejected = [
            samples[name]
            for name in c["outside"]
            if name in samples
            and samples[name]["kind"] == "should_fail"
            and samples[name]["outcome"] == "valid_fail"
        ]
        if not rejected:
            gaps.append(f"missing_counterexample:{cid}")
        elif not any(item["evidence"].get(cid) for item in rejected):
            gaps.append(f"check_rejection_basis:{cid}")
    return gaps


def preflight(task: Path) -> dict[str, Any]:
    """Bind the review to the task, calibration, local decisions and their sequence."""
    data = _snapshot(task)
    history = _history(task, data["id"]).entries
    entries = [h.model_dump(mode="json") for h in history]
    hashes = {}
    for name in (
        "p2b/task.yaml",
        "p2b/authoring.json",
        "p2b/interview.md",
        COVERAGE,
        "p2b/fake-judge.json",
    ):
        path = bundled_path(task, name)
        hashes[name] = digest(path) if path.is_file() else None
    samples = bundled_path(task, SAMPLES)
    hashes["samples"] = sample_digest(samples) if samples.is_dir() else None
    evidence = fingerprint({"preflight": data, "inputs": hashes})
    latest = history[-1] if history else None
    if latest and latest.decision == "return":
        stage, action = (
            "returned",
            "address reviewer feedback and run pack review --decision revise",
        )
    elif data["blockers"]:
        stage, action = "blocked", "correct the blockers and recalibrate"
    elif latest and latest.evidence_sha256 != evidence:
        stage, action = "changed", "review the changed evidence"
    elif latest and latest.decision == "approve":
        stage, action = "approved", "pack export --plan"
    elif latest and latest.decision == "revise":
        stage, action = "resubmitted", "independent review of the revision"
    else:
        stage, action = "awaiting_review", "independent review"
    return {
        **data,
        "history": entries,
        "calibration_gaps": _calibration_gaps(data),
        "stage": stage,
        "next": action,
        "evidence_sha256": evidence,
        "digest": _review_digest(evidence, entries),
    }


def review_submission(
    task: Path,
    decision: Decision,
    expected: str,
    note: str,
    criterion: str | None = None,
) -> dict[str, Any]:
    """Append one explicit decision to the history for this exact evidence snapshot."""
    with pack_lock(task):
        current = preflight(task)
        if current["digest"] != expected:
            raise ValueError(
                "Review digest changed. Read a fresh preflight before deciding."
            )
        if criterion is not None and not any(
            c["id"] == criterion for c in current["criteria"]
        ):
            raise ValueError("Unknown review criterion")
        if decision == "revise" and current["stage"] != "returned":
            raise ValueError("No outstanding return to respond to")
        if decision == "approve":
            if current["stage"] == "returned":
                raise ValueError("Respond to the outstanding return before approval")
            if current["blockers"]:
                raise ValueError(
                    "Resolve preflight blockers before approval: "
                    + ", ".join(current["blockers"])
                )
            if current["stage"] == "approved":
                raise ValueError("These materials have already been approved")
        log = _history(task, current["id"])
        log.entries.append(
            ReviewEntry(
                at=datetime.now(UTC),
                decision=decision,
                note=note.strip(),
                criterion=criterion,
                revision_sha256=current["revision_sha256"],
                sample_outcomes={x["sample"]: x["outcome"] for x in current["samples"]},
                sample_evidence={
                    x["sample"]: ReviewedSample(
                        artifact_sha256=x["artifact_sha256"], expected=x["expected"]
                    )
                    for x in current["samples"]
                },
                reviewed_sha256=expected,
                evidence_sha256=current["evidence_sha256"],
            )
        )
        log.entries_sha256 = fingerprint(
            [h.model_dump(mode="json") for h in log.entries]
        )
        write_json(bundled_path(task, HISTORY), log.model_dump(mode="json"))
        report = preflight(task)
        return {
            key: report[key]
            for key in ("stage", "next", "digest", "blockers", "revision_sha256")
        }
