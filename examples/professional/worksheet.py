"""Recompute both synthetic worksheets from their source documents."""

import csv
from decimal import Decimal, InvalidOperation
from statistics import mean


def _expected(root):
    if (root / "contracts.csv").exists():
        with (root / "contracts.csv").open(encoding="utf-8-sig", newline="") as f:
            contracts = {
                r["客户"]: (int(r["期初"]), int(r["期末"])) for r in csv.DictReader(f)
            }
        notes = (root / "notes.md").read_text(encoding="utf-8-sig")
        if "H2 承继 H 的原合同" in notes:
            successor = "H2"
        elif "H2 是独立新客" in notes:
            successor = "H"
        else:
            raise ValueError("Missing confirmation of the purchasing entity")
        opening = {k: v for k, (v, _) in contracts.items() if v}
        closing = [contracts[successor if k == "H" else k][1] for k in opening]
        return {
            "opening": sum(opening.values()),
            "closing": sum(closing),
            "due": len(opening),
            "renewed": sum(v > 0 for v in closing),
        }
    with (root / "stations.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return {
        "all_base": mean(Decimal(r["基线误差"]) for r in rows),
        "all_new": mean(Decimal(r["新方法误差"]) for r in rows),
    }


def check(artifact_dir, materials_dir):
    expected = _expected(materials_dir)
    data = (artifact_dir / "numbers.csv").read_text(encoding="utf-8-sig")
    observed = {}
    try:
        reader = csv.reader(data.splitlines(), strict=True)
        if next(reader, []) != ["metric", "value"]:
            raise ValueError("header")
        for name, raw in reader:
            number = Decimal(raw)
            if not number.is_finite() or name in observed:
                raise ValueError("duplicate or nonfinite")
            observed[name] = number
    except (ValueError, InvalidOperation, csv.Error):
        return {
            "status": "unmet",
            "reason": "Use the requested two-column worksheet with one finite number per metric.",
        }
    ok = observed == expected
    evidence = [
        {"file": "numbers.csv", "quote": line}
        for line in data.splitlines()[1:]
        if line and data.count(line) == 1
    ]
    return {
        "status": "met" if ok else "unmet",
        "reason": "Recomputed worksheet agrees."
        if ok
        else "Check each metric against the source rows and scope.",
        "evidence": evidence,
    }
