import json
import shutil
from pathlib import Path

import pytest

from practice2bench.run import service
from practice2bench.run.config import snapshot
from practice2bench.taskpack.pack import read_criteria, validate_pack
from practice2bench.taskpack.storage import write_yaml

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/travel-expense/task"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr("practice2bench.run.config.codex_version", lambda: "synthetic")
    home = tmp_path / "profile"
    home.mkdir()
    config = tmp_path / "config"
    snapshot(config, home, home, home)
    task = tmp_path / "task"
    shutil.copytree(EXAMPLE, task)
    return task, config


def test_revalidation_mid_batch_keeps_original_verifier_and_plan(setup, tmp_path):
    task, config = setup
    output = tmp_path / "runs"
    initial = validate_pack(task, persist=False)
    initial_version = next(c.version for c in read_criteria(task) if c.id == "total")
    document = (task / "p2b/samples/should_pass/review.md").read_text("utf-8")
    plan = service.run_batch(
        task, config, output, 2, 20, 60, plan_only=True, fake_judge=True
    )

    class Editor:
        edits = 0

        def deliver(self, prompt, work, runtime, timeout):
            assert {
                f.relative_to(work).as_posix() for f in work.rglob("*") if f.is_file()
            } == {entry["file"] for entry in plan["task_files"]}
            if not self.edits:
                rules = read_criteria(task)
                total = next(rule for rule in rules if rule.id == "total")
                total.version += 1
                write_yaml(
                    task / "p2b/criteria.yaml",
                    [rule.model_dump(mode="json") for rule in rules],
                )
                (task / "p2b/checks/total.py").write_text(
                    "def check(artifacts, materials):\n"
                    "    return {'status': 'unmet', 'reason': 'second revision'}\n",
                    encoding="utf-8",
                )
                (task / "p2b/fake-judge.json").write_text("{}", encoding="utf-8")
                assert (
                    validate_pack(task)["revision_sha256"] != initial["revision_sha256"]
                )
                self.edits += 1
            return document

    batch = service.run_batch(
        task,
        config,
        output,
        2,
        20,
        60,
        agent=Editor(),
        fake_judge=True,
        trust_checks=True,
    )
    assert [row["outcome"] for row in batch["runs"]] == ["pass", "pass"]
    for row in batch["runs"]:
        folder = output / row["run_id"]
        meta = json.loads((folder / "meta.json").read_bytes())
        verdict = json.loads((folder / "verdict.json").read_bytes())
        assert (
            meta["rubric_revision"] == initial["revision_sha256"]
            and meta["data_flow_plan"] == plan
        )
        total = next(item for item in verdict["criteria"] if item["id"] == "total")
        assert total["version"] == initial_version and total["status"] == "met"
    edited = next(c.version for c in read_criteria(task) if c.id == "total")
    assert edited == initial_version + 1


def test_copy_time_counts_against_batch_budget(setup, tmp_path, monkeypatch):
    from types import SimpleNamespace

    task, config = setup
    now = [100.0]
    original = service._freeze_task

    def delayed(source, frozen):
        original(source, frozen)
        now[0] += 10

    monkeypatch.setattr(service, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(service, "_freeze_task", delayed)

    class Unexpected:
        def deliver(self, *args):
            pytest.fail("the SUT was invoked after the preparation budget expired")

    result = service.run_batch(
        task,
        config,
        tmp_path / "runs",
        2,
        2,
        5,
        agent=Unexpected(),
        fake_judge=True,
        trust_checks=True,
    )
    assert [row["outcome"] for row in result["runs"]] == ["timeout"]
