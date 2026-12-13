"""Interpret incomplete scoring without changing the five recorded outcomes."""

from __future__ import annotations

from fractions import Fraction
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .core import Run


def incomplete_judge(run: Run) -> bool:
    if not run.eligible_task or run.excluded:
        return False
    return bool(run.judge_blocked and run.criteria) or any(
        c.get("method") == "judged"
        and c.get("scored", True)
        and c["status"] == "undecidable"
        for c in run.criteria
    )


def _deterministic(run: Run) -> bool | None:
    if (
        not run.eligible_task
        or run.excluded
        or run.outcome == "timeout"
        or (run.outcome == "infra_error" and not run.judge_error_only)
    ):
        return None
    checks = [
        c
        for c in run.criteria
        if c.get("method") == "deterministic" and c.get("scored", True)
    ]
    if not checks:
        return None
    for row in checks:
        if row["status"] == "undecidable":
            continue
        if row.get(
            "violated", (row["status"] == "unmet") != (row.get("weight", 1) < 0)
        ):
            return False
    if any(c["status"] == "undecidable" for c in checks):
        return None
    return True


def views(runs: list[Run]) -> dict[str, Any]:
    """A known hard failure is still counted even when full pass rates are unavailable."""
    incomplete = [r.id for r in runs if incomplete_judge(r)]
    raw = [r for r in runs if not r.excluded and r.outcome in {"pass", "valid_fail"}]
    decisions = [d for r in runs if (d := _deterministic(r)) is not None]
    bad = sum(r.outcome in {"infra_error", "timeout", "undecidable"} for r in runs)
    return {
        "full": {
            "available": bool(raw) and not incomplete,
            "reason": "incomplete_judging"
            if incomplete
            else ("no_eligible_runs" if not raw else None),
            "missing_judgment_runs": incomplete,
            "rate": f"{sum(r.outcome == 'pass' for r in raw)}/{len(raw)}"
            if raw and not incomplete
            else None,
        },
        "deterministic": {
            "passed": sum(decisions),
            "eligible": len(decisions),
            "rate": f"{sum(decisions)}/{len(decisions)}" if decisions else None,
        },
        "attrition": {
            "discarded": bad,
            "attempted": len(runs),
            "rate": f"{bad}/{len(runs)}" if runs else None,
        },
    }


def attrition_delta(left: dict[str, Any], right: dict[str, Any]) -> str | None:
    """Signed B minus A difference among actual attempts, before rounding."""
    if not left["attempted"] or not right["attempted"]:
        return None
    a, b = (Fraction(row["discarded"], row["attempted"]) for row in (left, right))
    diff = b - a
    return f"{diff.numerator}/{diff.denominator}"
