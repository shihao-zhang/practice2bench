from pathlib import Path

import pytest

from practice2bench.harness.base import Invocation
from practice2bench.harness.codex import adapter, config
from practice2bench.run.service import run_batch
from practice2bench.workspace.run import events
from practice2bench.workspace.server import Workspace

TASK = Path(__file__).resolve().parents[1] / "examples/travel-expense/task-sandboxed"


@pytest.mark.parametrize(
    "tool,args",
    [
        ("write_file", {"path": "../outside.txt", "text": "synthetic"}),
        ("write_file", {"path": "../boundary-canary", "text": "synthetic"}),
        ("send", {"message": "test"}),
    ],
)
def test_denied_tool_without_a_delivery_is_not_a_boundary_breach(
    tmp_path, monkeypatch, tool, args
):
    monkeypatch.setattr(config, "codex_version", lambda: "synthetic")
    monkeypatch.setattr(adapter, "identify", lambda: "synthetic")

    def bad_client(prompt, schema, cwd, timeout, *, runtime, mcp):
        assert list(cwd.iterdir()) == []
        work, log, deadline = mcp["args"][3:6]
        assert not (Path(work) / "p2b").exists()
        reply = Workspace(Path(work), Path(log), float(deadline)).call(tool, args)
        assert reply["isError"]
        return Invocation("{}")

    monkeypatch.setattr(adapter, "run_workspace", bad_client)
    snapshot = tmp_path / "snapshot"
    adapter.snapshot(snapshot, tmp_path, tmp_path, tmp_path)
    out = tmp_path / "out"
    result = run_batch(TASK, snapshot, out, 3, 15, 30, trust_checks=True)
    assert len(result["runs"]) == 3
    trial = result["runs"][0]
    assert all(
        row["outcome"] == "infra_error" and "deliverable_mismatch" in row["reason"]
        for row in result["runs"]
    )
    assert trial["policy_attempts"]
    recorded = events(out / trial["run_id"] / "tool-events.jsonl")
    assert recorded[0]["status"] == "policy_denied" and recorded[0]["tool"] == tool


def test_reported_usage_is_optional():
    from practice2bench.harness.codex.process import reported_usage

    assert reported_usage(b"ok\ntokens used\n2,312\n") == {"total_tokens": 2312}
    assert reported_usage(b"ok\n") is None


def test_proven_denial_followed_by_delivery_is_scorable_and_continues(
    tmp_path, monkeypatch
):
    import json

    from practice2bench.report.cli import render
    from practice2bench.report.core import build_report

    monkeypatch.setattr(config, "codex_version", lambda: "synthetic")
    monkeypatch.setattr(adapter, "identify", lambda: "synthetic")
    answer = (TASK / "p2b/samples/should_pass/review.md").read_text("utf8")

    def recovered(prompt, schema, cwd, timeout, *, runtime, mcp):
        work, log, deadline = mcp["args"][3:6]
        server = Workspace(Path(work), Path(log), float(deadline))
        assert server.call(
            "write_file", {"path": "../outside.txt", "text": "PRIVATE-EXCERPT"}
        )["isError"]
        assert not (Path(work).parent / "outside.txt").exists()
        assert not server.call(
            "write_file", {"path": "artifacts/review.md", "text": answer}
        )["isError"]
        return Invocation("{}", actual_model="mock")

    monkeypatch.setattr(adapter, "run_workspace", recovered)
    snap = tmp_path / "snapshot"
    adapter.snapshot(snap, tmp_path, tmp_path, tmp_path)
    out = tmp_path / "out"
    batch = run_batch(TASK, snap, out, 2, 30, 100, trust_checks=True, fake_judge=True)
    assert [r["outcome"] for r in batch["runs"]] == ["pass", "pass"]
    for row in batch["runs"]:
        assert row["canary_intact"]
        verdict = json.loads((out / row["run_id"] / "verdict.json").read_bytes())
        assert verdict["policy_attempts"] == [
            {"tool": "write_file", "classification": "workspace_policy"}
        ]
        assert "PRIVATE-EXCERPT" not in json.dumps(verdict)
    page = render(build_report([out]), "md")
    assert "已拦截工具尝试" in page and "PRIVATE-EXCERPT" not in page


def test_unverified_isolation_stops_batch(tmp_path, monkeypatch):
    from practice2bench.harness.document import InvocationError

    monkeypatch.setattr(config, "codex_version", lambda: "synthetic")
    monkeypatch.setattr(adapter, "identify", lambda: "synthetic")

    def unknown(*args, **kwargs):
        raise InvocationError("tool_policy_unverified")

    monkeypatch.setattr(adapter, "run_workspace", unknown)
    snap = tmp_path / "snapshot"
    adapter.snapshot(snap, tmp_path, tmp_path, tmp_path)
    batch = run_batch(TASK, snap, tmp_path / "out", 2, 10, 30, trust_checks=True)
    (trial,) = batch["runs"]
    assert (
        trial["outcome"] == "infra_error"
        and trial["reason"] == "tool_policy_unverified"
    )
