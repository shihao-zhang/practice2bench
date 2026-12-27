"""Expand the two pinned professional exercises into ordinary authoring files."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .resources import resource
from .taskpack.storage import (
    bundled_path,
    fingerprint,
    load_json,
    load_yaml,
    write_json,
    write_text,
    write_yaml,
)

_TABLES = {"diligence": "contracts.csv", "research": "stations.csv"}
# Pin the exact bytes before registering or executing a local check.
_PINS = {
    "diligence": "b3fc82a7ded2ac8a2af0237f0bb729b1a25734aab51d4c0e9f51d1bf9d81676d",
    "research": "0ef71af500f4acd4d138700469742274da639264b35afb2ee4d05bbce46358b8",
}


def inputs(case: str) -> dict[str, bytes]:
    root = resource(f"examples/{case}")
    data = {
        member: bundled_path(root, member).read_bytes()
        for member in (
            "brief.yaml",
            "materials/notes.md",
            "materials/" + _TABLES[case],
            "workshop.json",
            "recordings.json",
        )
    }
    data["checks/worksheet.py"] = bundled_path(
        resource("examples/professional"), "worksheet.py"
    ).read_bytes()
    return data


def source_digest(data: dict[str, bytes]) -> str:
    return fingerprint({k: hashlib.sha256(v).hexdigest() for k, v in data.items()})


def _answers(target: Path, scenario: dict[str, Any]) -> None:
    kinds = {
        "should_pass": "should_pass",
        "alt_correct": "alt_correct",
        "should_fail": "should_fail",
        "wrong_numbers": "should_fail",
    }
    write_json(
        target / "origins.json",
        {
            "author_vendors": ["openai"],
            "samples": {
                k: {"kind": v, "origin": "author_agent"} for k, v in kinds.items()
            },
        },
    )
    for name in kinds:
        dest = target / "answers" / name
        values = dict(scenario["values"])
        template = name
        if name == "wrong_numbers":
            # Hold the explanation fixed to exercise only the arithmetic check.
            template = "should_pass"
            values.update(scenario["bad_metric"])
        if name == "alt_correct":
            values = dict(reversed(values.items()))
        write_text(dest / "memo.md", scenario["samples"][template][0] + "\n")
        write_text(
            dest / "numbers.csv",
            "metric,value\n" + "".join(f"{k},{v}\n" for k, v in values.items()),
        )


def _prepare(target: Path, variant: bool) -> str:
    """Materialize the input, both rubric versions and the four answer documents."""
    workshop = load_json(target / "workshop.json")
    scenario = workshop["variant" if variant else "base"]
    brief = load_yaml(target / "brief.yaml")
    if variant:
        change = workshop["change"]
        brief["id"] += "-b"
        if change["file"] == "instruction.md":
            brief["instruction"] = brief["instruction"].replace(
                change["old"], change["new"]
            )
        else:
            notes_path = target / "materials/notes.md"
            write_text(
                notes_path,
                notes_path.read_text(encoding="utf-8").replace(
                    change["old"], change["new"]
                ),
            )
        write_yaml(target / "brief.yaml", brief)
    claim = next(
        line for line in brief["instruction"].splitlines() if line.startswith("“")
    )
    anchors = [
        {
            "file": name,
            "quote": bundled_path(target / "materials", name)
            .read_text(encoding="utf-8")
            .strip(),
        }
        for name in ["notes.md", workshop["source"]]
    ]
    common = {
        "basis": "hard_constraint",
        "source_anchor": anchors[0],
        "additional_anchors": [anchors[1]],
        "defect_anchor": None,
        "method": "judged",
        "check": None,
        "weight": 2,
        "clarifiable": False,
        "version": 1,
        "validated": False,
    }
    rules = [
        {
            **common,
            "id": "numbers",
            "statement": workshop["numbers"],
            "method": "deterministic",
            "check": "worksheet.py:check",
        },
        {
            **common,
            "id": "reasoning",
            "statement": scenario["draft"],
            "claim_quote": claim,
        },
    ]
    write_yaml(target / "criteria.yaml", rules)
    rules[1].update(
        version=2, statement=workshop["reasoning"], basis_available_at_t0="yes"
    )
    write_yaml(target / "revised.yaml", rules)
    write_text(
        target / "interview.txt",
        "合成访谈，角色均为模拟。\n" + workshop["interview"] + "\n",
    )
    # The approved claim was shown in the assignment. The deliberately flawed
    # rubric stayed private. Neither the worksheet contract nor the draft's
    # first-sentence rule has an attributed author in the interview.
    first_reply = next(
        line.removeprefix("模拟专家答，")
        for line in workshop["interview"].splitlines()
        if line.startswith("模拟专家答，")
    )
    write_json(
        target / "disclosure.json",
        {
            "entries": [
                {"source": "assistant_shown", "text": claim},
                {"source": "private_note", "text": scenario["draft"]},
            ],
            "initial_answer": first_reply,
            "prior_exposure": "unknown",
            "criterion_sources": {"numbers": "unknown", "reasoning": "unknown"},
        },
    )
    write_json(
        target / "rationale.json",
        {
            "synthetic": True,
            "decision": workshop["decision"],
            "plausible_error": scenario["mistake"],
            "consequence": workshop["consequence"],
            "accepted_alternative": workshop["accepted_alternative"],
            "counterfactual": scenario["contrast"],
        },
    )
    _answers(target, scenario)
    return str(workshop["revision"])


def materialize(target: Path, case: str, variant: bool) -> str:
    data = inputs(case)
    if source_digest(data) != _PINS[case]:
        raise ValueError(
            "The professional exercise differs from the installed fixture. Restore the distribution."
        )
    for member, content in data.items():
        output = bundled_path(target, member)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)
    note = _prepare(target, variant)
    recordings = load_json(target / "recordings.json")["variant" if variant else "base"]
    write_json(target / "fake-judge.json", recordings["draft"])
    write_json(target / "revised-judge.json", recordings["revised"])
    return note
