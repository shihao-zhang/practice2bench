from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

OUTCOMES = ("pass", "valid_fail", "timeout", "infra_error", "undecidable")
HEURISTIC = (
    "Heuristic v0: split the chronological eligible A/A runs into two halves. "
    "Compare their absolute pass-rate difference with the absolute A/B difference. "
    "A tie or missing baseline yields inconclusive."
)


@dataclass
class Run:
    id: str
    task: str
    config: str
    effective_config: str | None
    timestamp: float
    version: int
    revision: str | None
    outcome: str
    reason: str
    criteria: list[dict[str, Any]]
    critical: list[str]

    @classmethod
    def load(cls, directory: Path) -> Run:
        try:
            meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
            verdict = json.loads(
                (directory / "verdict.json").read_text(encoding="utf-8")
            )
            task = meta["task_id"]
            if verdict.get("task_id", task) != task:
                raise ValueError("verdict task does not match metadata")
            outcome = verdict["outcome"]
            if outcome not in OUTCOMES:
                raise ValueError("unknown outcome " + str(outcome))
            rows = verdict.get("criteria", [])
            if not isinstance(rows, list) or not all(
                isinstance(row, dict)
                and isinstance(row.get("id"), str)
                and type(row.get("version")) is int
                and row["version"] >= 1
                and row.get("status") in {"met", "unmet", "undecidable"}
                for row in rows
            ):
                raise ValueError("invalid criterion results")
            revision = verdict.get("rubric_revision")
            if outcome in {"pass", "valid_fail"} and (
                not isinstance(revision, str)
                or not revision
                or not rows
                or verdict.get("scoring_eligible") is False
            ):
                raise ValueError(
                    "scored run requires eligible, versioned criterion results"
                )
            critical = verdict.get("critical_failures", [])
            if not isinstance(critical, list) or not all(
                isinstance(item, str) for item in critical
            ):
                raise ValueError("invalid critical failures")
            timestamp = datetime.fromisoformat(meta["started_at"])
            if timestamp.tzinfo is None:
                raise ValueError("started_at needs a UTC offset")
            detail = verdict.get("reason") or ", ".join(
                str(err["reason"]) for err in verdict.get("errors", [])
            )
            return cls(
                id=meta.get("run_id", directory.name),
                task=task,
                config=meta["config_sha256"],
                effective_config=meta.get("effective_config_sha256"),
                timestamp=timestamp.timestamp(),
                version=verdict.get("task_version", meta["task_version"]),
                revision=revision,
                outcome=outcome,
                reason=detail,
                criteria=rows,
                critical=critical,
            )
        except (KeyError, AttributeError, TypeError, ValueError, OSError) as exc:
            raise ValueError(f"Invalid run in {directory}: {exc}") from exc


def read_runs(roots: list[Path]) -> list[Run]:
    directories: set[Path] = set()
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"Missing runs directory: {root}")
        if (root / "meta.json").exists() or (root / "verdict.json").exists():
            directories.add(root.resolve())
            continue
        found = {
            file.parent.resolve()
            for name in ("meta.json", "verdict.json")
            for file in root.rglob(name)
            if "artifacts" not in file.relative_to(root).parts[:-1]
        }
        if not found:
            raise ValueError(f"No run records in {root}")
        directories.update(found)
    records = sorted(
        (Run.load(p) for p in directories), key=lambda r: (r.task, r.timestamp, r.id)
    )
    if len({r.id for r in records}) != len(records):
        raise ValueError("Duplicate run_id across inputs")
    return records


def _counts(runs: list[Run]) -> dict[str, int]:
    outcomes = Counter(r.outcome for r in runs)
    return {
        "passed": outcomes["pass"],
        "eligible": outcomes["pass"] + outcomes["valid_fail"],
        "runs": len(runs),
        **{outcome: outcomes[outcome] for outcome in OUTCOMES},
    }


def _ratio(counts: dict[str, int]) -> Fraction:
    return Fraction(counts["passed"], counts["eligible"])


def _fraction(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def _comparable(runs: list[Run]) -> None:
    versions = {
        (
            r.version,
            r.revision,
            tuple(sorted((row["id"], row["version"]) for row in r.criteria)),
        )
        for r in runs
        if r.revision and r.criteria
    }
    if len(versions) > 1 or len({r.version for r in runs}) > 1:
        raise ValueError(
            "Task or criterion versions differ. Re-score the original artifacts with the "
            "same new rubric before comparing. Separate baselines if the task meaning changed."
        )


def _aa(runs: list[Run], config: str) -> dict[str, Any]:
    pool = [r for r in runs if r.config == config]
    _comparable(pool)
    eligible = [r for r in pool if r.outcome in {"pass", "valid_fail"}]
    middle = len(eligible) // 2
    early, late = _counts(eligible[:middle]), _counts(eligible[middle:])
    noise = abs(_ratio(early) - _ratio(late)) if middle else None
    return {
        "config": config,
        "counts": _counts(pool),
        "early": early,
        "late": late,
        "observed_spread": _fraction(noise) if noise is not None else None,
    }


def build_report(
    roots: list[Path],
    *,
    aa: str | None = None,
    ab: tuple[str, str] | None = None,
    baseline_roots: list[Path] | None = None,
) -> dict[str, Any]:
    measured = read_runs(roots)
    historical = read_runs(baseline_roots) if baseline_roots else []
    if historical and not (aa or ab):
        raise ValueError("Choose the baseline configuration with --aa or --ab")
    historical_ids = {r.id for r in historical}
    if any(r.id in historical_ids for r in measured):
        raise ValueError("A/A baseline and comparison must contain separate runs")
    records = sorted(
        [*historical, *measured], key=lambda r: (r.task, r.timestamp, r.id)
    )
    configs = {r.config for r in records}
    selected = set(ab or ()) | ({aa} if aa else set())
    if selected - configs:
        raise ValueError(
            "Unknown configuration: " + ", ".join(sorted(selected - configs))
        )
    if ab and ab[0] == ab[1]:
        raise ValueError("A/B needs two distinct configurations")
    tasks: list[dict[str, Any]] = []
    for task_id in sorted({r.task for r in records}):
        runs = [r for r in records if r.task == task_id]
        pools = {
            cfg: [r for r in runs if r.config == cfg]
            for cfg in sorted({r.config for r in runs})
        }
        # Counts from different rubric versions are not pooled for any configuration.
        for pool in pools.values():
            _comparable(pool)
            if len({r.effective_config for r in pool if r.effective_config}) > 1:
                raise ValueError(
                    "One configuration snapshot produced different effective settings"
                )
        baseline = aa or (ab[0] if ab else None)
        reference_runs = (
            [r for r in runs if r.id in historical_ids] if historical else runs
        )
        ref = _aa(reference_runs, baseline) if baseline is not None else None
        if ref:
            ref["source"] = (
                "separate earlier runs"
                if historical
                else "repeated runs in the supplied set"
            )
            ref["run_ids"] = [r.id for r in reference_runs if r.config == baseline]
        comparison = None
        if ab and ref:
            _comparable([r for r in runs if r.config in {*ab, baseline}])
            compared = [
                r for r in runs if r.id not in historical_ids and r.config in ab
            ]
            earlier = [r.timestamp for r in reference_runs if r.config == baseline]
            if (
                historical
                and earlier
                and compared
                and max(earlier) >= min(r.timestamp for r in compared)
            ):
                raise ValueError(
                    "The separate A/A baseline must precede the A/B observations"
                )
            a, b = (_counts([r for r in compared if r.config == cfg]) for cfg in ab)
            difference = (
                _ratio(b) - _ratio(a) if a["eligible"] and b["eligible"] else None
            )
            spread = ref["observed_spread"]
            decision = "inconclusive"
            effective = {r.effective_config for r in compared}
            identical = (
                len({r.config for r in compared}) == 2
                and len(effective) == 1
                and None not in effective
            )
            if (
                difference is not None
                and spread is not None
                and abs(difference) > Fraction(spread)
                and not identical
            ):
                decision = "B better" if difference > 0 else "B worse"
            comparison = {
                "config_a": ab[0],
                "config_b": ab[1],
                "a": a,
                "b": b,
                "difference": _fraction(difference) if difference is not None else None,
                "conclusion": decision,
                "attribution": "same_effective_configuration" if identical else None,
            }
        tasks.append(
            {
                "id": task_id,
                "configurations": {cfg: _counts(pool) for cfg, pool in pools.items()},
                "aa": ref,
                "ab": comparison,
                "critical_failures": [
                    {"run_id": r.id, "criterion_id": criterion}
                    for r in runs
                    for criterion in r.critical
                ],
                "runs": [
                    {
                        "id": r.id,
                        "phase": "baseline" if r.id in historical_ids else "observed",
                        "config": r.config,
                        "effective_config_sha256": r.effective_config,
                        "task_version": r.version,
                        "rubric_revision": r.revision,
                        "outcome": r.outcome,
                        "reason": r.reason,
                        "criteria": [
                            {
                                k: row[k]
                                for k in (
                                    "id",
                                    "version",
                                    "status",
                                    "reason",
                                    "needs_human_review",
                                    "violated",
                                    "scored",
                                )
                                if k in row
                            }
                            for row in r.criteria
                        ],
                    }
                    for r in runs
                ],
            }
        )
    return {"heuristic": HEURISTIC, "tasks": tasks}
