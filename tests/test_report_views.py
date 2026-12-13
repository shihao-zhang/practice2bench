"""Raw verdicts, partial information and human decisions must remain distinct."""

import json
from pathlib import Path

from practice2bench.cli import dispatch
from practice2bench.report.cli import render
from practice2bench.report.core import build_report
from practice2bench.taskpack.pack import validate_pack
from practice2bench.taskpack.review import Resolution
from practice2bench.taskpack.storage import load_json, write_json

ROOT = Path(__file__).parents[1]
TASK = ROOT / "examples/travel-expense/task"


def observation(
    folder,
    name,
    combo,
    outcome,
    *,
    failed=False,
    missing=False,
    revision="rev",
    coverage=None,
    later=False,
):
    target = folder / name
    stamp = "2090-01-02T00:00:00Z" if later else "2026-01-01T00:00:00Z"
    write_json(
        target / "meta.json",
        {
            "task_id": "travel-expense-001",
            "task_version": 2,
            "run_id": name,
            "started_at": stamp,
            "config_sha256": combo,
            "combo_sha256": combo,
            "model_vendor": {"A": "openai", "B": "google"}[combo],
            "rubric_revision": revision,
            "boundary_coverage": coverage,
        },
    )
    docs = []
    if outcome != "timeout":
        docs = [
            {
                "id": "total",
                "method": "deterministic",
                "status": "unmet" if failed else "met",
                "violated": failed,
                "version": 2,
                "scored": True,
            },
            {
                "id": "invoice",
                "method": "judged",
                "status": "undecidable" if missing else "met",
                "violated": False,
                "version": 1,
                "scored": True,
            },
        ]
    write_json(
        target / "verdict.json",
        {
            "task_id": "travel-expense-001",
            "rubric_revision": "graded",
            "scoring_eligible": True,
            "criteria": docs,
            "outcome": outcome,
            "critical_failures": ["total"] if failed else [],
            "errors": [{"id": "invoice", "reason": "timeout"}]
            if missing and outcome == "infra_error"
            else [],
        },
    )


def test_incomplete_judging_does_not_advertise_a_zero_pass_rate(tmp_path):
    observation(tmp_path, "a1", "A", "valid_fail", failed=True, missing=True)
    observation(tmp_path, "a2", "A", "undecidable", missing=True)
    observation(tmp_path, "a3", "A", "infra_error", missing=True)
    observation(tmp_path, "b1", "B", "pass")
    data = build_report([tmp_path], ab=("A", "B"))
    task = data["tasks"][0]
    assert task["combinations"]["A"]["eligible"] == 1
    assert task["combinations"]["A"]["valid_fail"] == 1
    view = task["score_views"]["A"]
    assert view["full"]["rate"] is None
    assert view["full"]["reason"] == "incomplete_judging"
    assert view["deterministic"]["rate"] == "2/3"
    assert task["ab"]["reason"] == "incomplete_judging"
    assert task["ab"]["difference"] is task["ab"]["p_value"] is None
    assert task["aa"]["observed_spread"] is None
    assert task["ab"]["attrition"]["difference"] == "-2/3"
    assert any(r["reason"] == "attrition_difference" for r in data["alerts"])
    for fmt in ("md", "html"):
        text = render(data, fmt)
        assert (
            "passed 0/1" not in text
            and "0/1 →" not in text
            and "B 为 0/1" in text
            and "完整通过率不可用" in text
            and "2/3" in text
            and "作废比例不同" in text
        )


def test_equal_discard_rates_no_alarm_and_no_recovering_ineligible_attempts(tmp_path):
    for name in ("A", "B"):
        observation(tmp_path, name + "1", name, "pass")
        observation(tmp_path, name + "2", name, "timeout")
    report = build_report([tmp_path], ab=("A", "B"))
    task = report["tasks"][0]
    assert not task["ab"]["attrition"]["warning"]
    assert task["score_views"]["A"]["full"]["rate"] == "1/1"
    assert task["score_views"]["A"]["deterministic"]["rate"] == "1/1"
    row = tmp_path / "A1/verdict.json"
    write_json(
        row, {**load_json(row), "outcome": "undecidable", "scoring_eligible": False}
    )
    view = build_report([tmp_path])["tasks"][0]["score_views"]["A"]
    assert view["deterministic"]["eligible"] == 0 and view["full"]["rate"] is None


def test_decision_for_revision_survives_more_runs_but_never_a_different_revision(
    tmp_path,
):
    import shutil

    from practice2bench.taskpack.coverage import boundary_view

    pack = tmp_path / "pack"
    shutil.copytree(TASK, pack)
    frozen = validate_pack(pack, persist=False)
    coverage = boundary_view(pack, frozen)
    folder = tmp_path / "runs"

    def fail(directory, combo, revision=frozen["revision_sha256"], later=False):
        observation(
            directory,
            combo + str(later),
            combo,
            "valid_fail",
            failed=True,
            revision=revision,
            coverage=coverage,
            later=later,
        )

    for combo in ("A", "B"):
        fail(folder, combo)
    task = build_report([folder])["tasks"][0]
    assert task["suspect_task"]
    assert task["review"]["calibration"]["total"]["accepted_independent"] == [
        "alt_anthropic"
    ]

    def decide(kind):
        return dispatch(
            [
                "task",
                "review",
                str(pack),
                "--decision",
                kind,
                "--criterion",
                "total",
                "--resolve",
                "Reviewed the original material and independent answer.",
            ],
            as_json=True,
        )

    assert decide("genuine_difficulty")["decision"] == "genuine_difficulty"
    fail(folder, "A", later=True)
    reviewed = build_report([folder])["tasks"][0]
    assert reviewed["review"]["status"] == "reviewed" and not reviewed["suspect_task"]
    assert reviewed["combinations"]["A"]["eligible"] == 2
    decide("task_defect")
    preflight = dispatch(["pack", "preflight", str(pack)], as_json=True)
    assert "confirmed_task_defect" in preflight["blockers"]
    observation(
        folder, "b-pass", "B", "pass", revision=frozen["revision_sha256"], later=True
    )
    defective = build_report([folder])["tasks"][0]
    assert defective["task_defect"] and defective["ab"]["reason"] == "task_defect"
    assert not defective["combinations"]["B"]["eligible"]
    assert defective["combinations"]["B"]["excluded_task_defect"] == 2
    assert not defective["combinations"]["B"]["excluded_suspect_task"]
    assert defective["combinations"]["B"]["pass"] == 1
    assert defective["score_views"]["B"]["deterministic"]["rate"] is None
    assert defective["ab"]["difference"] is None
    assert "专家确认" in render(build_report([folder]), "md")
    other = tmp_path / "other"
    for combo in ("A", "B"):
        fail(other, combo, revision="different")
    assert build_report([other])["tasks"][0]["suspect_task"]
    assert Resolution.model_json_schema() == json.loads(
        (ROOT / "schemas/task-review.json").read_bytes()
    )
