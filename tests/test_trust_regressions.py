"""Counterexamples from the v0.2.0 review, using only synthetic evidence."""

import json
import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch
from practice2bench.harness import antigravity
from practice2bench.harness.base import Invocation
from practice2bench.harness.codex import adapter, config
from practice2bench.harness.codex.trace import import_codex
from practice2bench.report.core import build_report
from practice2bench.run.service import run_batch
from practice2bench.taskpack.author import reveal
from practice2bench.taskpack.coverage import calibrate
from practice2bench.taskpack.pack import read_state, validate_pack
from practice2bench.taskpack.storage import load_json, load_yaml, write_json, write_yaml
from practice2bench.taskpack.transcript import audit_transcript
from practice2bench.verify.judge import FakeJudge
from practice2bench.verify.service import verify_task
from practice2bench.workspace.server import Workspace

ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples/travel-expense"


def command(*args):
    return dispatch([str(a) for a in args], as_json=True)


@pytest.fixture
def task(tmp_path):
    return shutil.copytree(EXAMPLE / "task", tmp_path / "task")


@pytest.mark.parametrize("extra", [False, True])
def test_only_declared_deliverables_can_reach_judge(task, tmp_path, extra):
    write_json(task / "p2b/deliverables.json", ["review.md", "audit/lines.csv"])
    validate_pack(task)
    artifacts = tmp_path / "input"
    artifacts.mkdir()
    (artifacts / "review.md").write_text("summary")
    if extra:
        (artifacts / "audit").mkdir()
        (artifacts / "audit/lines.csv").write_text("id,amount")
        (artifacts / "notes.txt").write_text("private redraft")
    judge = FakeJudge()
    for plan in (True, False):
        with pytest.raises(ValueError, match="deliverable_mismatch"):
            verify_task(task, artifacts, judge, plan=plan, trust_checks=True)
    assert not judge.received


def test_workspace_missing_file_never_passes(task, tmp_path, monkeypatch):
    snapshot = tmp_path / "snapshot"
    monkeypatch.setattr(config, "codex_version", lambda: "test.1")
    monkeypatch.setattr(adapter, "identify", lambda: "test.1")
    adapter.snapshot(snapshot, tmp_path, tmp_path, tmp_path)
    attrs = load_yaml(task / "p2b/task.yaml")
    attrs["tools"] = "sandboxed"
    write_yaml(task / "p2b/task.yaml", attrs)
    write_json(task / "p2b/deliverables.json", ["review.md", "audit/lines.csv"])
    validate_pack(task)

    def respond(*args, mcp, **kwargs):
        root, log, deadline = mcp["args"][3:6]
        workspace = Workspace(Path(root), Path(log), float(deadline))
        answer = (task / "p2b/samples/should_pass/review.md").read_text("utf-8")
        workspace.call("write_file", {"path": "artifacts/review.md", "text": answer})
        return Invocation("{}", "gpt-test")

    monkeypatch.setattr(adapter, "run_workspace", respond)
    result = run_batch(
        task, snapshot, tmp_path / "out", 1, 10, 40, fake_judge=True, trust_checks=True
    )
    (trial,) = result["runs"]
    assert trial["outcome"] == "infra_error"
    assert "audit/lines.csv" in trial["reason"]


def test_audit_contamination_and_no_comparable_evidence(tmp_path):
    episode, interval, draft = [
        tmp_path / name for name in ("episode", "slice", "draft")
    ]
    command(
        "import",
        EXAMPLE / "trace/session.jsonl",
        "--harness",
        "codex",
        "--out",
        episode,
    )
    for label, candidate in (("with", ["--final", EXAMPLE / "final"]), ("empty", [])):
        source, task = interval / label, draft / label
        command(
            "slice",
            episode,
            "--t0",
            8,
            "--t1",
            9,
            "--test-point",
            "full_delivery",
            "--materials",
            EXAMPLE / "materials",
            *candidate,
            "--out",
            source,
        )
        command(
            "pack", "init", source, "--id", label, "--family", "test", "--out", task
        )
        if candidate:
            with pytest.raises(ValueError, match="candidate_contamination"):
                audit_transcript(task, EXAMPLE / "final/review.md")
            for operation in (reveal, validate_pack):
                with pytest.raises(ValueError, match="candidate_contamination"):
                    operation(task)
            assert not read_state(task)["revealed_at"]
            shutil.copyfile(
                EXAMPLE / "task/p2b/criteria.yaml", task / "p2b/criteria.yaml"
            )
            audit_transcript(task, ROOT / "tests/fixtures/authoring/session-b.txt")
            assert reveal(task)["revealed_at"]
        else:
            audit = audit_transcript(
                task, ROOT / "tests/fixtures/authoring/session-b.txt"
            )
            assert audit["status"] == "no_comparable_fragments"


def test_opaque_document_lookup_is_not_proof_of_completeness(tmp_path):
    log = tmp_path / "source.jsonl"
    write_json(
        log,
        {
            "type": "response_item",
            "payload": {
                "type": "function_call",
                "name": "lookup_document",
                "arguments": {"path": "policy.md"},
            },
        },
    )
    log.write_text(json.dumps(load_json(log)))
    assert import_codex(log).events[0].read_set_unknown


def test_unscored_rule_cannot_send_or_poison_a_good_result(task):
    path = task / "p2b/criteria.yaml"
    rules = [r for r in load_yaml(path) if r["id"] in ("invoice", "total")]
    rules[1].update(version=2, basis_available_at_t0="no")
    write_yaml(path, rules)
    validate_pack(task)
    sample = task / "p2b/samples/should_pass"
    judge = FakeJudge(fault="timeout")
    assert not verify_task(task, sample, judge, plan=True)["requests"]
    result = verify_task(task, sample, judge, trust_checks=True)
    assert not judge.received and not result["judge_faults"]
    assert result["outcome"] == "pass"
    assert not result["criteria"][1]["scored"]


def test_revised_rule_cannot_inherit_an_old_recording(task):
    path = task / "p2b/criteria.yaml"
    rules = load_yaml(path)
    rules[4].update(version=2, statement="Quote the entire policy verbatim.")
    write_yaml(path, rules)
    validate_pack(task)
    validate_pack(task)
    result = verify_task(
        task,
        task / "p2b/samples/should_pass",
        FakeJudge.for_task(task),
        trust_checks=True,
    )
    assert result["outcome"] == "undecidable"
    assert result["criteria"][4]["reason"] == "stale_recording"
    assert result["criteria"][3]["status"] == "met"


def test_permitted_omission_does_not_prove_rejection(task):
    path = task / "p2b/criteria.yaml"
    write_yaml(path, [r for r in load_yaml(path) if r["id"] == "invoice"])
    validate_pack(task)
    feedback = calibrate(task, judge="fake")
    assert feedback["sample_results"]["should_fail"]["outcome"] == "pass"
    assert feedback["criteria"][0]["coverage"] == "inside_only"
    assert feedback["unexpected_acceptances"] == ["should_fail"]


def test_inference_does_not_reread_the_local_model_override(monkeypatch, tmp_path):
    active = antigravity.adapter
    monkeypatch.setattr(active, "executable", lambda: "synthetic")
    monkeypatch.setenv(
        "P2B_AGY_SETTINGS",
        json.dumps(
            {"orchestrator": {"executor": "changed"}, "trustedWorkspaces": ["example"]}
        ),
    )

    def inspect(cmd, **kwargs):
        options = json.loads(cmd[cmd.index("--settings") + 1])
        assert options["orchestrator"] == {"executor": "frozen"}
        assert options["trustedWorkspaces"] == ["example"]
        return b""

    monkeypatch.setattr(antigravity, "checked", inspect)
    monkeypatch.setattr(
        antigravity, "_result", lambda *args, **kwargs: Invocation("{}")
    )
    active.run(
        b"test",
        {},
        tmp_path,
        5,
        runtime={"model": "synthetic", "orchestrator": {"executor": "frozen"}},
    )


def test_aliased_models_and_reused_baselines_cannot_give_a_direction(tmp_path):
    source = ROOT / "tests/fixtures/runs"
    for directory in source.glob("improves-*"):
        trial = shutil.copytree(directory, tmp_path / directory.name)
        path = trial / "meta.json"
        meta = load_json(path)
        meta.update(
            combo_sha256=meta["config_sha256"],
            phase="ab",
            requested_model=meta["config_sha256"],
            actual_model="same",
            non_model_sha256="otherwise-equal",
        )
        write_json(path, meta)
    comparison = build_report([tmp_path])["tasks"][0]["ab"]
    assert comparison["conclusion"] == "inconclusive"
    assert comparison["reason"] == "same_actual_model_and_settings"
    for path in tmp_path.glob("improves-cfgB-*/meta.json"):
        meta = load_json(path)
        meta["actual_model"] = "different"
        write_json(path, meta)
    comparison = build_report([tmp_path])["tasks"][0]["ab"]
    assert comparison["reason"] == "independent_baseline_required"
