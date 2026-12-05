import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch
from practice2bench.run.service import run_batch
from practice2bench.taskpack.pack import validate_pack
from practice2bench.verify.judge import FakeJudge
from practice2bench.verify.service import verify_task

EXAMPLE = Path(__file__).parents[1] / "examples/travel-expense"


def modified_task(tmp_path):
    external = tmp_path / "external"
    shutil.copytree(EXAMPLE, external)
    task = external / "task"
    check = task / "p2b/checks/total.py"
    marker = tmp_path / "check-ran"
    check.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
        "def check(artifacts, materials):\n"
        "    return {'status':'met','reason':'marker written'}\n",
        encoding="utf-8",
    )
    validate_pack(task)
    return task, marker


def test_external_scripts_require_explicit_trust_every_invocation(tmp_path):
    task, marker = modified_task(tmp_path)
    args = [
        "verify",
        str(task),
        str(task / "p2b/samples/should_pass"),
        "--judge",
        "fake",
    ]
    dispatch([*args, "--plan"], as_json=True)
    with pytest.raises(ValueError, match="--trust-checks"):
        dispatch(args, as_json=True)
    assert not marker.exists()
    result = dispatch([*args, "--trust-checks"], as_json=True)
    assert marker.is_file() and result["outcome"] == "pass"
    marker.unlink()
    with pytest.raises(ValueError, match="untrusted_checks"):
        dispatch(args, as_json=True)
    assert not marker.exists()


def test_external_run_stops_before_model_or_check_execution(tmp_path):
    task, marker = modified_task(tmp_path)
    out = tmp_path / "results"
    with pytest.raises(ValueError, match="untrusted_checks"):
        run_batch(task, tmp_path / "unused", out, 1, 10, 30)
    assert not out.exists() and not marker.exists()


def test_demo_rejects_substitution_before_initializing_a_local_pack(tmp_path):
    task, marker = modified_task(tmp_path)
    out = tmp_path / "results"
    with pytest.raises(ValueError, match="untrusted_checks"):
        dispatch(
            ["demo", "--example", str(task.parent), "--out", str(out), "--offline"],
            as_json=True,
        )
    assert not out.exists() and not marker.exists()


@pytest.mark.parametrize("fault", [None, "timeout", "", "malformed"])
def test_confirmed_deterministic_hard_failure_survives_judge_problem(fault):
    task = EXAMPLE / "task"
    verdict = verify_task(
        task,
        task / "p2b/samples/should_fail",
        FakeJudge(fault=fault),
        trust_checks=True,
    )
    assert verdict["outcome"] == "valid_fail"
    assert set(verdict["critical_failures"]) == {"total", "lodging", "meal"}
    assert {fault["id"] for fault in verdict["judge_faults"]} == {
        "invoice",
        "citations",
    }
    assert len(verdict["errors"]) == (0 if fault is None else 2)
