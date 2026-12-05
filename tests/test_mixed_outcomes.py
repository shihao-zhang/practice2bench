"""Exercise mixed verifier outcomes through the report's ability denominator."""

import shutil
from pathlib import Path

import pytest

from practice2bench.report.core import build_report
from practice2bench.taskpack.pack import (
    CRITERIA_FILE,
    TASK_FILE,
    read_criteria,
    validate_pack,
)
from practice2bench.taskpack.storage import load_yaml, write_json, write_yaml
from practice2bench.verify.judge import FakeJudge
from practice2bench.verify.service import verify_task

TASK = Path(__file__).parents[1] / "examples/travel-expense/task"


@pytest.mark.parametrize(
    "case,expected,eligible,critical,errors,judge_faults",
    [
        ("hard_and_judge_error", "valid_fail", 1, ["total"], ["invoice"], ["invoice"]),
        ("hard_and_uncertain_judge", "valid_fail", 1, ["total"], [], ["invoice"]),
        ("judge_error", "infra_error", 0, [], ["invoice"], ["invoice"]),
        ("soft_failure", "valid_fail", 1, [], [], []),
        ("soft_and_judge_error", "infra_error", 0, [], ["invoice"], ["invoice"]),
        ("ineligible_hard_failure", "undecidable", 0, ["total"], [], []),
        (
            "ineligible_and_judge_error",
            "infra_error",
            0,
            ["total"],
            ["invoice"],
            ["invoice"],
        ),
        (
            "crashed_check_and_hard_failure",
            "infra_error",
            0,
            ["total"],
            ["lodging"],
            [],
        ),
    ],
)
def test_mixed_outcomes_reach_report(
    tmp_path, case, expected, eligible, critical, errors, judge_faults
):
    task = tmp_path / "task"
    shutil.copytree(TASK, task)
    all_rules = {r.id: r.model_dump(mode="json") for r in read_criteria(task)}
    rules = [all_rules["total"], all_rules["invoice"]]
    if case.startswith("soft"):
        rules[0].update(version=rules[0]["version"] + 1, basis="personal_preference")
    if case.startswith("ineligible"):
        metadata = load_yaml(task / TASK_FILE)
        metadata["difficulty_source"] = "ambiguity"
        write_yaml(task / TASK_FILE, metadata)
    if case == "crashed_check_and_hard_failure":
        rules.append(all_rules["lodging"])
        (task / "p2b/checks/lodging.py").write_text(
            "raise RuntimeError('synthetic check error')\n"
        )
    write_yaml(task / CRITERIA_FILE, rules)
    frozen = validate_pack(task)
    assert frozen["scoring_eligible"] is (not case.startswith("ineligible"))
    judge = FakeJudge.for_task(task)
    if case.endswith("judge_error"):
        judge.fault = "timeout"
    if case == "hard_and_uncertain_judge":
        judge = FakeJudge()
    sample = "should_pass" if case == "judge_error" else "should_fail"
    verdict = verify_task(task, task / "p2b/samples" / sample, judge, trust_checks=True)
    assert verdict["outcome"] == expected
    assert verdict["critical_failures"] == critical
    assert [e["id"] for e in verdict["errors"]] == errors
    assert [e["id"] for e in verdict["judge_faults"]] == judge_faults
    for fault in verdict["errors"]:
        assert fault["reason"] == (
            "timeout" if fault["id"] == "invoice" else "check_error"
        )
    rows = {row["id"]: row for row in verdict["criteria"]}
    assert rows["total"]["status"] == ("met" if case == "judge_error" else "unmet")
    if judge_faults:
        assert rows["invoice"]["status"] == "undecidable"
    directory = tmp_path / "runs" / case
    write_json(directory / "verdict.json", verdict)
    write_json(
        directory / "meta.json",
        {
            "task_id": frozen["id"],
            "task_version": frozen["version"],
            "config_sha256": "A",
            "started_at": "2026-12-05T00:00:00+00:00",
            "run_id": case,
        },
    )
    result = build_report([directory])["tasks"][0]
    count = result["configurations"]["A"]
    assert count["eligible"] == eligible and count[expected] == count["runs"] == 1
    assert [f["criterion_id"] for f in result["critical_failures"]] == critical
