"""Read-only, reproducible review of already calibrated answers."""

from __future__ import annotations

import hashlib
import secrets
from pathlib import Path
from typing import Any

from .preflight import matched_return_outcomes, preflight
from .samples import SAMPLES
from .storage import bundled_path, fingerprint

_SCORED = ("pass", "valid_fail")


def _snapshot(task: Path) -> dict[str, Any]:
    # Preflight errors can contain private paths or validation inputs.
    try:
        return preflight(task)
    except (ValueError, OSError, LookupError, TypeError, AttributeError):
        raise ValueError(
            "Cannot verify the frozen evidence. Inspect pack preflight privately."
        ) from None


def _draw(
    report: dict[str, Any], seed: str, previous: dict[str, Any]
) -> list[tuple[dict[str, Any], str]]:
    """Prefer current disagreements, then the latest return, plus an agreement."""
    pool = [
        sample
        for sample in report["samples"]
        if sample["outcome"] in _SCORED
        and f"sample_delivery_mismatch:{sample['sample']}" not in report["blockers"]
    ]
    # Independent draws and display order. A repeated artifact gets only one slot.
    pool.sort(
        key=lambda s: (fingerprint([seed, "pick", s["artifact_sha256"]]), s["sample"])
    )
    disputed = {s["artifact_sha256"] for s in pool if s["outcome"] != s["expected"]}
    selected: list[tuple[dict[str, Any], str]] = []
    seen: set[str] = set()
    sides: set[str] = set()
    for stage in ("current", "previous_return"):
        options: dict[str, list[dict[str, Any]]] = {}
        for sample in pool:
            expected = sample["expected"]
            if sample["artifact_sha256"] in seen or expected in sides:
                continue
            verdict = (
                sample["outcome"]
                if stage == "current"
                else previous.get(sample["sample"])
            )
            if verdict in _SCORED and verdict != expected:
                options.setdefault(expected, []).append(sample)
        # Conflicting aliases may be the only candidate on one side. Pick it first.
        for choices in sorted(
            options.values(), key=lambda rows: len({r["artifact_sha256"] for r in rows})
        ):
            for sample in choices:
                if sample["artifact_sha256"] not in seen:
                    selected.append((sample, stage))
                    seen.add(sample["artifact_sha256"])
                    sides.add(sample["expected"])
                    break
    excluded = seen | disputed
    for sample in pool:
        if sample["artifact_sha256"] not in excluded:
            selected.append((sample, "spot_check"))
            break
    selected.sort(
        key=lambda pair: fingerprint([seed, "order", pair[0]["artifact_sha256"]])
    )
    return selected


def _files(
    task: Path, sample: dict[str, Any], names: list[str], include_text: bool
) -> list[dict[str, Any]]:
    """Bind the bytes shown to the reviewed artifact. Omit the original names."""
    files = []
    hashes = {}
    for index, name in enumerate(names, 1):
        try:
            path = bundled_path(task, f"{SAMPLES}/{sample['sample']}/{name}")
            raw = path.read_bytes()
            body = raw.decode("utf-8-sig")
            if "\0" in body:
                raise ValueError
        except (OSError, ValueError):
            raise ValueError(
                "Review requires readable UTF-8 text deliverables."
            ) from None
        hashes[name] = hashlib.sha256(raw).hexdigest()
        suffix = path.suffix.lower()
        item: dict[str, Any] = {
            "number": index,
            "format": suffix[1:]
            if suffix in {".md", ".csv", ".txt", ".json", ".yaml", ".yml"}
            else "text",
            "bytes": len(raw),
        }
        if include_text:
            item["text"] = body
        files.append(item)
    if fingerprint(hashes) != sample["artifact_sha256"]:
        raise ValueError("Answer changed during review. Repeat triage.")
    return files


def triage(
    task: Path,
    *,
    seed: str | None = None,
    reveal: str | None = None,
    plan: bool = False,
    digest: str | None = None,
) -> dict[str, Any]:
    """Preview, display numbered answers, or compare private labels and decisions."""
    if sum((plan, digest is not None, reveal is not None)) > 1:
        raise ValueError("Choose only one of --plan, --digest and --reveal.")
    expected = reveal if reveal is not None else digest
    if expected is not None and seed is None:
        raise ValueError("Supply the --seed from the triage plan.")
    if seed is None:
        seed = secrets.token_hex(12)
    if not seed.strip() or seed.startswith("-"):
        raise ValueError("Supply a nonempty seed without a leading hyphen.")
    report = _snapshot(task)
    if "unfinished_interview" in report["blockers"]:
        raise ValueError("Finish the interview before reviewing answers.")
    previous = next(
        (h for h in reversed(report["history"]) if h["decision"] == "return"),
        None,
    )
    prior = matched_return_outcomes(report)
    selected = _draw(report, seed, prior)
    receipt = fingerprint(
        {"triage": 1, "seed": seed, "preflight": report["digest"], "selected": selected}
    )
    if expected is not None and expected != receipt:
        raise ValueError("Triage digest changed. Repeat the plan and review.")
    stage = "plan"
    if digest is not None:
        stage = "answers"
    if reveal is not None:
        stage = "revealed"
    answers: list[dict[str, Any]] = []
    result: dict[str, Any] = {
        "stage": stage,
        "seed": seed,
        "digest": receipt,
        "selected_count": len(selected),
        "answers": answers,
    }
    if not selected:
        result["reason"] = "no_scored_answers"
        if "sample_calibration_stale" in report["blockers"]:
            result["reason"] = "sample_calibration_stale"
        elif not report["calibrated_at"]:
            result["reason"] = "calibration_required"
        elif any(s["outcome"] in _SCORED for s in report["samples"]):
            result["reason"] = "sample_delivery_mismatch"
        result["next"] = "Inspect pack preflight privately and check calibration."
    if reveal is None:
        for number, (sample, _) in enumerate(selected, 1):
            files = _files(task, sample, report["deliverables"], digest is not None)
            answers.append({"number": number, "files": files})
        if digest is not None and selected:
            result["question"] = "这份成果交到你手里，你会怎么处理？请指出依据。"
        if _snapshot(task)["digest"] != report["digest"]:
            raise ValueError("Evidence changed during review. Repeat triage.")
        return result

    shown = set()
    for number, (sample, reason) in enumerate(selected, 1):
        name = sample["sample"]
        shown.add(name)
        answers.append(
            {
                "number": number,
                "selection": reason,
                "sample": name,
                "origin": sample["origin"],
                "expected": sample["expected"],
                "outcome": sample["outcome"],
                "evidence": sample["evidence"],
                "last_return_outcome": prior.get(name),
                "unresolved": [
                    c["id"]
                    for c in report["criteria"]
                    if c["scored"] and name in c["unresolved"]
                ],
                "unexpected_rejections": [
                    c["id"]
                    for c in report["criteria"]
                    if name in c["unexpected_rejections"]
                ],
            }
        )
    result["unselected"] = [
        {"sample": s["sample"], "expected": s["expected"], "outcome": s["outcome"]}
        for s in report["samples"]
        if s["sample"] not in shown
    ]
    result["last_return_revision"] = (
        previous["revision_sha256"] if previous and prior else None
    )
    result["deliverables"] = report["deliverables"]
    for key in ("blockers", "warnings", "calibration_gaps"):
        result[key] = report[key]
    if _snapshot(task)["digest"] != report["digest"]:
        raise ValueError("Evidence changed during review. Repeat triage.")
    return result
