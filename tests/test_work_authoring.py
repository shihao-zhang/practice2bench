"""Exercises the normal authoring commands with no live agent or user material."""

import json
import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch
from practice2bench.harness.codex import config
from practice2bench.run.service import load_inputs
from practice2bench.taskpack.models import WorkBrief, WorkConfirmation, WorkSnapshot
from practice2bench.taskpack.storage import load_json, load_yaml, write_yaml
from practice2bench.verify.judge import (
    CheckResult,
    FakeJudge,
    artifact_fingerprint,
    read_artifacts,
)
from practice2bench.verify.service import verify_task

ROOT = Path(__file__).parents[1]
EX = ROOT / "examples/repair-handoff"
TRACES = ROOT / "examples/travel-expense/trace"


def cli(*args):
    return dispatch(list(map(str, args)), as_json=True)


def prepare(tmp_path, *extras, brief=None):
    work = tmp_path / "work"
    result = cli(
        "author",
        "prepare",
        brief or EX / "brief.yaml",
        "--materials",
        EX / "materials",
        "--out",
        work,
        *extras,
    )
    return work, result


def confirm(
    work,
    result,
    *,
    note="Synthetic handoff owner explicitly confirms the assignment and evidence.",
):
    task = work.parent / "task"
    confirmed = cli(
        "author",
        "confirm",
        work,
        "--out",
        task,
        "--note",
        note,
        "--digest",
        result["digest"],
    )
    if confirmed["stage"] == "blind_interview":
        step = confirmed["next"]
        assert cli("author", "status", task)["next"] == step
        args = [str(task) if x == "TASK" else x for x in step.split()]
        preview = cli(*args)
        assert preview["recipient"] == "SERVICE" and "interview_prompt_bytes" in preview
        assert {"episode_excerpt", "failed_output", "final_candidate"}.isdisjoint(
            item["role"] for item in preview["items"]
        )
        assert all(item["scope"] == "complete" for item in preview["items"])
    return task


def author(task):
    shutil.copyfile(EX / "criteria.yaml", task / "p2b/criteria.yaml")
    shutil.copyfile(EX / "interview.txt", task / "p2b/interview.md")
    shutil.copyfile(EX / "checks/status.py", task / "p2b/checks/status.py")
    status = cli("author", "status", task)
    assert status["stage"] == "audit"
    with pytest.raises(ValueError, match="Audit"):
        cli("author", "reveal", task)
    cli("author", "audit-transcript", task, EX / "interview.txt")
    with pytest.raises(ValueError, match="blind interview"):
        cli("pack", "validate", task)
    cli("author", "reveal", task)
    return cli("pack", "validate", task)


def test_work_and_result_schemas():
    assert cli("author", "guide")["text"] == (
        ROOT / "skills/p2b-author/SKILL.md"
    ).read_text("utf-8")
    assert cli("author", "guide", "--schema", "brief") == WorkBrief.model_json_schema()
    assert cli("author", "guide", "--example", "--case", "repair")["text"] == (
        EX / "brief.yaml"
    ).read_text("utf-8")
    for name, model in [
        ("work-brief", WorkBrief),
        ("work-confirmation", WorkConfirmation),
        ("work-snapshot", WorkSnapshot),
        ("check-result", CheckResult),
    ]:
        assert model.model_json_schema() == load_json(
            ROOT / "schemas" / (name + ".json")
        )


def test_assignment_staging_preview_and_confirmation_are_distinct(tmp_path):
    work, plan = prepare(tmp_path, "--plan")
    assert not work.exists()
    assert plan["materials"] == ["rules.md", "events.csv"]
    work, result = prepare(tmp_path)
    assert result["plan"] == plan
    assert result["digest"] == cli("author", "status", work)["digest"]
    with pytest.raises(ValueError, match="digest"):
        confirm(work, {"digest": "old"})
    with pytest.raises(ValueError):
        confirm(work, result, note=" ")
    assert not (tmp_path / "task").exists()
    (work / "materials/events.csv").write_text("changed")
    with pytest.raises(ValueError, match="evidence changed"):
        confirm(work, result)


def test_multiple_selected_episodes_private_until_expert_confirmation(tmp_path):
    one, two = tmp_path / "one.json", tmp_path / "two.json"
    cli("import", TRACES / "session.jsonl", "--harness", "codex", "--out", one)
    cli(
        "import",
        TRACES / "claude-code/session.jsonl",
        "--harness",
        "claude-code",
        "--out",
        two,
    )
    work, result = prepare(
        tmp_path,
        "--episode",
        one,
        "--episode",
        two,
        "--final",
        EX / "answers/should_pass",
    )
    assert result["episode_count"] == 2
    task = confirm(work, result, note="PRIVATE CONFIRMATION")
    source = load_yaml(task / "p2b/task.yaml")["source"]
    assert source["kind"] == "reconstructed" and "t1" not in source
    assert {e["harness"] for e in source["episodes"]} == {"codex", "claude-code"}
    assert not list((task / "p2b/failed_output").iterdir())
    args = ("author", "context", task, "--include-materials", "--interview")
    context = cli(*args)
    assert context["plan"] == cli(*args, "--plan")
    assert context["plan"]["test_point"] == "full_delivery"
    assert "interview_prompt" in context
    assert context["revealed_at"] is None
    assert "final_candidate" not in context and not context["prior_conversation"]
    for marker in ("PRIVATE CONFIRMATION", "2180", "R23 于 15:58 重开"):
        assert marker not in json.dumps(context, ensure_ascii=False)
    assert author(task)["scoring_eligible"]
    assert cli("author", "status", task)["stage"] == "calibrate"
    assert cli("author", "status", task)["audit"] == "clean"
    with pytest.raises(ValueError, match="already been revealed"):
        cli(*args)
    (task / "instruction.md").write_text("changed")
    with pytest.raises(ValueError, match="scope changed"):
        cli("author", "context", task)


def test_unresolved_work_is_not_confirmed(tmp_path):
    brief = load_yaml(EX / "brief.yaml")
    brief["open_questions"] = ["Who is the recipient?"]
    file = tmp_path / "brief.yaml"
    write_yaml(file, brief)
    work, result = prepare(tmp_path, brief=file)
    assert (
        result["stage"] == "clarify" and result["question"] == "Who is the recipient?"
    )
    with pytest.raises(ValueError, match="open questions"):
        confirm(work, result)


def test_standalone_assignment_allows_no_prior_answer(tmp_path):
    task = confirm(*prepare(tmp_path))
    assert author(task)["interview_audit"] == "no_comparable_fragments"
    assert cli("author", "context", task)["revealed_at"]
    assert not list((task / "solution/candidate").iterdir())
    assert cli("verify", task, EX / "answers/should_fail")["outcome"] == "valid_fail"


def test_judge_receives_all_anchors_and_validates_returned_locations(tmp_path):
    task = confirm(*prepare(tmp_path))
    author(task)
    artifacts = EX / "answers/should_pass"
    content = read_artifacts(artifacts)
    record = {
        "status": "met",
        "reason": "Traceable to the note.",
        "evidence": [
            {"file": "summary.md", "quote": content["summary.md"].splitlines()[1]}
        ],
    }
    judge = FakeJudge({artifact_fingerprint(content): {"handoff": record}})
    plan = verify_task(task, artifacts, judge, plan=True)
    assert not judge.received
    verdict = verify_task(task, artifacts, judge)
    assert verdict["data_flow_plan"] == plan
    assert verdict["outcome"] == "pass"
    assert set(judge.received[0].materials) == {"events.csv", "rules.md"}
    assert "16:11" in judge.received[0].materials["events.csv"]
    assert "14:05" not in judge.received[0].materials["events.csv"]
    loc = verdict["criteria"][1]["artifact_evidence"][0]
    assert loc["file"] == "summary.md" and loc["first_line"] == loc["last_line"] == 2
    record["evidence"][0]["quote"] = "absent"
    invalid = verify_task(task, artifacts, judge)
    assert invalid["outcome"] == "infra_error"
    assert invalid["errors"][0]["reason"] == "invalid_artifact_evidence"
    rules = load_yaml(task / "p2b/criteria.yaml")
    rules[1]["additional_anchors"][0]["quote"] = "absent from source"
    rules[1].update(basis_available_at_t0="yes", version=2)
    write_yaml(task / "p2b/criteria.yaml", rules)
    with pytest.raises(ValueError, match="source_anchor quote absent"):
        cli("pack", "validate", task)


def test_first_decision_can_stop_at_the_experts_intervention(tmp_path, monkeypatch):
    episode = tmp_path / "episode.json"
    cli("import", TRACES / "session.jsonl", "--harness", "codex", "--out", episode)
    timeline = cli("episode", "show", episode, "--timeline")["timeline"]
    assert not any("preview" in event for event in timeline)
    assert any(
        "preview" in e
        for e in cli("episode", "show", episode, "--timeline", "--preview-chars", 12)[
            "timeline"
        ]
    )
    source = tmp_path / "slice"
    cli(
        "slice",
        episode,
        "--t0",
        8,
        "--t1",
        10,
        "--test-point",
        "first_decision",
        "--materials",
        TRACES.parent / "materials",
        "--out",
        source,
    )
    task = tmp_path / "task"
    cli("pack", "init", source, "--id", "first", "--family", "travel", "--out", task)
    blind = cli("author", "context", task, "--interview")
    assert not blind["failed_output"] and "episode_excerpt" not in blind
    incoming = json.dumps(blind, ensure_ascii=False)
    assert "2180" not in incoming
    assert "R03 实际城市是成都" not in incoming
    assert "R03 应报 400 元" not in incoming
    assert "第一个决定" in blind["instruction"]
    assert not any(s in blind["instruction"] for s in ("追问", "停手", "澄清"))
    monkeypatch.setattr(config, "codex_version", lambda: "synthetic")
    snap = tmp_path / "snapshot"
    profile = tmp_path / "profile"
    profile.mkdir()
    config.snapshot(snap, profile, profile, profile)
    inputs = load_inputs(task, snap)
    request = json.loads(inputs.prompt())["request"]
    assert "stopping" not in request and "asking" not in request
    assert inputs.plan()["request"] == request
    assert "第一个决定" in json.loads(inputs.prompt())["instruction.md"]
    inputs.task["test_point"] = "full_delivery"
    assert json.loads(inputs.prompt())["request"] != request


def test_historical_interview_excludes_a_correction_inside_the_author_excerpt(tmp_path):
    episode, source, task = (tmp_path / n for n in ("episode.json", "slice", "task"))
    cli("import", TRACES / "session.jsonl", "--harness", "codex", "--out", episode)
    cli(
        "slice",
        episode,
        "--t0",
        8,
        "--t1",
        11,
        "--test-point",
        "full_delivery",
        "--materials",
        TRACES.parent / "materials",
        "--out",
        source,
    )
    cli("pack", "init", source, "--id", "repair", "--family", "travel", "--out", task)
    correction = "R03 实际城市是成都"
    author = cli("author", "context", task)
    assert correction in json.dumps(author["episode_excerpt"], ensure_ascii=False)
    args = ("author", "context", task, "--interview", "--include-materials")
    blind = cli(*args)
    assert cli(*args, "--plan") == blind["plan"]
    assert correction not in json.dumps(blind, ensure_ascii=False)
    assert "R03 应报 400 元" not in json.dumps(blind, ensure_ascii=False)
    assert blind["prior_conversation"] and blind["materials_index"]


def test_registration_failure_gives_actionable_error(tmp_path, monkeypatch):
    work, summary = prepare(tmp_path)

    def denied(*args):
        raise PermissionError

    monkeypatch.setattr("practice2bench.taskpack.trust.write_json", denied)
    with pytest.raises(ValueError, match="P2B_HOME"):
        confirm(work, summary)
    assert not (tmp_path / "task").exists()


def test_private_framing_compared_to_exact_solver_instructions(tmp_path):
    brief = load_yaml(EX / "brief.yaml")
    brief.update(role="PRIVATE ROLE", recipient="PRIVATE READER", goal="PRIVATE GOAL")
    path = tmp_path / "review.yaml"
    write_yaml(path, brief)
    work, view = prepare(tmp_path, brief=path)
    comparison = view["confirmation_view"]
    assert cli("author", "status", work)["confirmation_view"] == comparison
    assert comparison["private_brief"]["role"] == "PRIVATE ROLE"
    assert "PRIVATE" not in json.dumps(comparison["solver"])
    assert set(comparison["solver"]["materials"]) == {"events.csv", "rules.md"}
    task = confirm(work, view)
    blind = cli("author", "context", task, "--interview", "--include-materials")
    assert comparison["solver"]["instruction"] == blind["instruction"]
    assert "PRIVATE" not in json.dumps(blind)
    assert "一次只问" in blind["interview_prompt"]


def _with_claim(tmp_path, claim):
    tmp_path.mkdir()
    brief = load_yaml(EX / "brief.yaml")
    brief["instruction"] = f"审查这句话《{claim}》。仅供接手人的备注。"
    brief["goal"] = "PRIVATE GOAL"
    path = tmp_path / "brief.yaml"
    write_yaml(path, brief)
    task = confirm(*prepare(tmp_path, brief=path))
    author(task)
    criteria = load_yaml(task / "p2b/criteria.yaml")
    criteria[1].update(claim_quote=claim, version=2, basis_available_at_t0="yes")
    write_yaml(task / "p2b/criteria.yaml", criteria)
    return task


def test_claim_is_bound_to_prompt_preview_and_recording(tmp_path):
    from practice2bench.verify.service import planned_judging

    a, b = "本次四站降幅为 20%", "未见流域降幅为 20%"
    artifacts = EX / "answers/should_pass"
    key = artifact_fingerprint(read_artifacts(artifacts))
    recordings = {key: {"handoff": {"status": "met", "reason": "fixture"}}}
    judge = FakeJudge(recordings)
    prompts = []
    for n, claim in enumerate((a, b)):
        task = _with_claim(tmp_path / str(n), claim)
        cli("pack", "validate", task)
        plan = verify_task(task, artifacts, judge, plan=True)
        request = plan["requests"][0]
        assert request["claim_quote"] == claim
        assert planned_judging(task, judge)["requests"][0]["claim_quote"] == claim
        assert len(judge.received) == n
        if n:
            recordings[key]["handoff"]["prompt_sha256"] = prompts[0]
        verdict = verify_task(task, artifacts, judge)
        assert plan == verdict["data_flow_plan"]
        prompts.append(request["prompt_sha256"])
        sent = judge.received[-1]
        assert sent.criterion["claim_quote"] == claim
        assert "PRIVATE" not in sent.prompt().decode()
        assert "仅供接手人" not in sent.prompt().decode()
        if n:
            assert verdict["outcome"] == "undecidable"
            assert verdict["criteria"][1]["reason"] == "stale_recording"
    assert prompts[0] != prompts[1]


def test_unavailable_or_ambiguous_claim_and_unversioned_change_rejected(tmp_path):
    task = _with_claim(tmp_path / "authored", "claim claim")
    path = task / "p2b/criteria.yaml"
    rows = load_yaml(path)
    cli("pack", "validate", task)
    for claim in ("missing", "claim"):
        rows[1]["claim_quote"] = claim
        write_yaml(path, rows)
        with pytest.raises(ValueError, match="claim_quote"):
            cli("pack", "validate", task)
    rows[1]["claim_quote"] = "《claim claim》"
    write_yaml(path, rows)
    with pytest.raises(ValueError, match="increment criterion version"):
        cli("pack", "validate", task)


def test_feedback_only_is_explicit_unscored_and_private(tmp_path):
    from practice2bench.taskpack.models import Criterion
    from practice2bench.verify.service import planned_judging

    task = confirm(*prepare(tmp_path))
    author(task)
    path = task / "p2b/criteria.yaml"
    rows = load_yaml(path)
    assert all("feedback_only" not in r and "claim_quote" not in r for r in rows)
    rule = rows[1]
    rule.update(
        basis="personal_preference", weight=0, version=2, basis_available_at_t0="yes"
    )
    write_yaml(path, rows)
    cli("pack", "validate", task)
    artifacts = EX / "answers/should_pass"
    key = artifact_fingerprint(read_artifacts(artifacts))
    judge = FakeJudge({key: {"handoff": {"status": "unmet", "reason": "style"}}})
    assert verify_task(task, artifacts, judge)["outcome"] == "valid_fail"
    assert len(judge.received) == 1
    rule.update(feedback_only=True, version=3)
    for change in (
        {"weight": -1},
        {"weight": 1},
        {"basis": "hard_constraint"},
        {"claim_quote": "工单"},
        {"method": "deterministic", "check": "status.py:check"},
    ):
        with pytest.raises(ValueError, match="feedback_only"):
            Criterion.model_validate({**rule, **change})
    write_yaml(path, rows)
    cli("pack", "validate", task)
    assert not planned_judging(task, judge)["requests"]
    result = verify_task(task, artifacts, judge)
    assert result["outcome"] == "pass"
    assert not result["judge_faults"] and len(judge.received) == 1
    assert result["criteria"][1]["reason"] == "feedback_only"
    assert not result["criteria"][1]["scored"]
    check = cli("pack", "preflight", task)
    assert check["criteria"][1]["feedback_only"]
    assert "missing_counterexample:status" in check["calibration_gaps"]
