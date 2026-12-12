"""Recompute each ticket at the handoff cutoff in the synthetic exercise."""

import csv
from datetime import time


def check(artifact_dir, materials_dir):
    latest = {}
    with (materials_dir / "events.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        for event in csv.DictReader(stream):
            stamp = time.fromisoformat(event["time"])
            ticket = event["ticket"]
            if stamp <= time(16) and (
                ticket not in latest or stamp > latest[ticket][0]
            ):
                latest[ticket] = stamp, event["status"]
    expected = {k: str(int(v == "复验通过")) for k, (_, v) in latest.items()}
    data = (artifact_dir / "detail.csv").read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(data.splitlines()))
    observed = {r.get("ticket"): r.get("completed") for r in rows}
    correct = len(rows) == len(expected) and observed == expected
    evidence = [
        {"file": "detail.csv", "quote": line}
        for line in data.splitlines()[1:]
        if line.strip() and data.count(line) == 1
    ]
    return {
        "status": "met" if correct else "unmet",
        "reason": "All ticket states match the cutoff."
        if correct
        else "Check the last status of each ticket by 16:00.",
        "evidence": evidence,
    }
