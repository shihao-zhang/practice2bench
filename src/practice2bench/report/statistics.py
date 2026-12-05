"""Exact two-sided pass-rate comparison combined with a descriptive baseline."""

from fractions import Fraction
from math import comb
from typing import Any

MIN_RUNS = 5
MIN_BASELINE_RUNS = 4
ALPHA = Fraction(1, 20)


def fisher_exact(a_pass: int, a_size: int, b_pass: int, b_size: int) -> Fraction:
    """Sum fixed-margin tables with probability at most the observed table's."""
    if not (0 <= a_pass <= a_size and 0 <= b_pass <= b_size):
        raise ValueError("Pass counts must be between zero and sample size")
    passes = a_pass + b_pass
    low, high = max(0, passes - b_size), min(a_size, passes)
    observed = comb(a_size, a_pass) * comb(b_size, b_pass)
    weight = comb(a_size, low) * comb(b_size, passes - low)
    tail = 0
    for i in range(low, high + 1):
        if weight <= observed:
            tail += weight
        # Ratio between consecutive hypergeometric numerators.
        weight = (
            weight
            * (a_size - i)
            * (passes - i)
            // ((i + 1) * (b_size - passes + i + 1))
        )
    return Fraction(tail, comb(a_size + b_size, passes))


def comparison_decision(
    a: dict[str, int],
    b: dict[str, int],
    ref: dict[str, Any],
    identical: bool,
) -> dict[str, Any]:
    a_size, b_size = a["eligible"], b["eligible"]
    p = (
        fisher_exact(a["passed"], a_size, b["passed"], b_size)
        if a_size and b_size
        else None
    )
    decision = "inconclusive"
    reason = None
    if identical:
        reason = "same_effective_configuration"
    elif (
        min(a_size, b_size) < MIN_RUNS or ref["counts"]["eligible"] < MIN_BASELINE_RUNS
    ):
        reason = "insufficient_samples"
    elif p is None or p > ALPHA:
        reason = "not_significant"
    else:
        difference = Fraction(b["passed"], b_size) - Fraction(a["passed"], a_size)
        spread = ref["observed_spread"]
        if spread is None or abs(difference) <= Fraction(spread):
            reason = "within_aa_spread"
        else:
            decision = "B better" if difference > 0 else "B worse"
    return {
        "conclusion": decision,
        "reason": reason,
        "p_value": float(p) if p is not None else None,
    }
