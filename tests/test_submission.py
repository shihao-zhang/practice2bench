"""An offline acceptance run and abuse cases for the author-side handoff."""

import json
import runpy
import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch, main
from practice2bench.taskpack.preflight import HISTORY, RATIONALE, preflight
from practice2bench.taskpack.storage import load_json, write_json
from practice2bench.taskpack.submission import Manifest, Rationale, ReviewHistory

ROOT = Path(__file__).parents[1]


def test_single_fact_flip_changes_the_action_and_equal_totals_are_not_enough(tmp_path):
    """The handoff depends on the last known state of each individual ticket."""
    source = ROOT / "examples/repair-handoff"
    check = runpy.run_path(str(source / "checks/status.py"))["check"]
    materials = tmp_path / "materials"
    answers = tmp_path / "answers"
    shutil.copytree(source / "materials", materials)
    shutil.copytree(source / "answers/should_pass", answers)
    detail = answers / "detail.csv"
    original = detail.read_text("utf-8")
    assert check(answers, materials)["status"] == "met"
    detail.write_text(
        original.replace("R17,1", "R17,0").replace("R23,0", "R23,1"), encoding="utf-8"
    )
    assert check(answers, materials)["status"] == "unmet"
    detail.write_text(original, encoding="utf-8")
    events = materials / "events.csv"
    events.write_text(
        events.read_text("utf-8").replace("R23,15:58", "R23,16:01"), encoding="utf-8"
    )
    assert check(answers, materials)["status"] == "unmet"
    detail.write_text(original.replace("R23,0", "R23,1"), encoding="utf-8")
    assert check(answers, materials)["status"] == "met"


def cli(*args):
    return dispatch(list(map(str, args)), as_json=True)


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    out = tmp_path_factory.mktemp("replay") / "work with spaces"
    receipt = cli("author", "demo", "--case", "repair", "--out", out)
    assert (
        receipt["synthetic"] and not receipt["approved"] and not receipt["live_calls"]
    )
    assert receipt["before"] == {
        "alt_correct": "valid_fail",
        "alt_carbon": "pass",
        "should_pass": "pass",
        "should_fail": "valid_fail",
    }
    assert receipt["after"] == {
        "alt_correct": "pass",
        "alt_carbon": "pass",
        "should_pass": "pass",
        "should_fail": "valid_fail",
    }
    assert receipt["revision_before"] != receipt["revision_after"]
    assert receipt["stage"] == "resubmitted"
    assert not receipt["blockers"]
    assert receipt["solver"]["pinned"] and receipt["reviewer"]["pinned"]
    assert load_json(out / "receipt.json") == receipt
    return out


@pytest.fixture
def task(example, tmp_path):
    return Path(shutil.copytree(example / "task", tmp_path / "task"))


def review(task, decision, note, *, expected=None):
    return cli(
        "pack",
        "review",
        task,
        "--digest",
        expected or preflight(task)["digest"],
        "--decision",
        decision,
        "--note",
        note,
    )


def export(task, target, audience, *more):
    return cli("pack", "export", task, "--out", target, "--audience", audience, *more)


def test_real_offline_commands_and_schema_exports(example):
    page = (example / "review.html").read_text(encoding="utf-8")
    assert "返修后待复核" in page and "退回时" in page and "只改一个事实" in page
    assert "<script" not in page and "default-src 'none'" in page
    assert "独立模型试答 · alt_carbon" in page
    assert load_json(example / "receipt.json")["independent_alternatives"] == [
        "alt_carbon"
    ]
    assert not (example / "solver/samples").exists()
    assert (example / "reviewer/samples/alt_carbon/summary.md").is_file()
    assert cli("author", "status", example / "task")["stage"] == "resubmitted"
    with pytest.raises(ValueError, match="new directory"):
        cli("author", "demo", "--out", example)
    for model, name in [
        (Manifest, "handoff-manifest"),
        (Rationale, "rationale"),
        (ReviewHistory, "submission-reviews"),
    ]:
        assert model.model_json_schema() == load_json(
            ROOT / "schemas" / (name + ".json")
        )
    assert (
        cli("author", "guide", "--schema", "rationale") == Rationale.model_json_schema()
    )
    assert cli("pack", "inspect", example / "solver")["stage"] == "draft"


def test_preflight_is_local_preserves_independent_sample_and_locates_evidence(
    task, monkeypatch
):
    from practice2bench.verify import service

    monkeypatch.setattr(
        service,
        "verify_task",
        lambda *a, **kw: pytest.fail("No verification at preflight"),
    )
    r = cli("pack", "preflight", task)
    assert not r["blockers"]
    assert r["independent_alternatives"] == ["alt_carbon"]
    assert "inside_not_independently_tested" not in r["warnings"]
    assert (
        next(s for s in r["samples"] if s["sample"] == "alt_carbon")["origin"]
        == "independent_model"
    )
    assert {
        "recorded_judge_only",
        "judge_needs_human_review:handoff",
    } <= set(r["warnings"])
    assert [h["decision"] for h in r["history"]] == ["return", "revise"]
    assert r["criteria"][0]["sources"][2]["first_line"] == 7
    assert all(c["coverage"] == "both" for c in r["criteria"])
    assert all(
        s["evidence"]["handoff"][0]["file"] == "summary.md" for s in r["samples"]
    )
    assert preflight(task)["digest"] == r["digest"]


def test_review_requires_a_fresh_digest_and_response(task, tmp_path):
    old = preflight(task)["digest"]
    with pytest.raises(ValueError, match="outstanding return"):
        review(task, "revise", "Unrequested response.")
    with pytest.raises(ValueError):
        review(task, "approve", " ")
    with pytest.raises(ValueError, match="Unknown review criterion"):
        cli(
            "pack",
            "review",
            task,
            "--digest",
            old,
            "--decision",
            "return",
            "--criterion",
            "none",
            "--note",
            "No such criterion.",
        )
    back = review(task, "return", "Clarify who acts next.")
    assert back["stage"] == "returned"
    with pytest.raises(ValueError, match="digest"):
        review(task, "approve", "Stale form.", expected=old)
    with pytest.raises(ValueError, match="outstanding return"):
        review(task, "approve", "Cannot skip a response.")
    with pytest.raises(ValueError, match="explicit approval"):
        export(task, tmp_path / "no", "solver")
    notes = task / "p2b/interview.md"
    notes.write_text(
        notes.read_text("utf-8") + "\nThe night desk reviews unresolved tickets.\n",
        encoding="utf-8",
    )
    assert review(task, "revise", "Clarified responsibility.")["stage"] == "resubmitted"
    ok = review(task, "approve", "Test-only human decision after independent review.")
    assert ok["stage"] == "approved"
    with pytest.raises(ValueError, match="already been approved"):
        review(task, "approve", "Duplicate.")
    notes.write_text("New evidence", encoding="utf-8")
    assert preflight(task)["stage"] == "changed"
    with pytest.raises(ValueError, match="explicit approval"):
        export(task, tmp_path / "no", "reviewer")


def test_no_approval_when_samples_are_stale_or_missing(task, tmp_path):
    review(task, "approve", "Accept the test evidence.")
    x = task / "p2b/samples/should_fail/summary.md"
    x.write_text("Changed answer", encoding="utf-8")
    stale = preflight(task)
    assert "sample_calibration_stale" in stale["blockers"]
    assert stale["stage"] == "blocked"
    assert not any(s["outcome"] for s in stale["samples"])
    with pytest.raises(ValueError, match="blockers"):
        review(task, "approve", "Stale sample.")
    with pytest.raises(ValueError, match="explicit approval"):
        export(task, tmp_path / "no", "solver")
    x.rename(x.with_name("wrong-name.md"))
    assert "sample_delivery_mismatch:should_fail" in preflight(task)["blockers"]
    with pytest.raises(ValueError, match="delivery contract"):
        export(task, tmp_path / "draft", "reviewer", "--draft")


def test_draft_solver_only_and_review_packets_never_copy_private_files(task, tmp_path):
    (task / "p2b/interview.md").write_text("PRIVATE_INTERVIEW_MARKER", encoding="utf-8")
    (task / "unexpected.txt").write_text("PRIVATE_SIDE_FILE", encoding="utf-8")
    (task / "p2b/criteria.yaml").write_bytes(
        (task / "p2b/criteria.yaml").read_bytes() + b"\n# PRIVATE_COMMENT\n"
    )
    review(task, "approve", "PRIVATE_REVIEW_NOTE")
    for who in ("solver", "reviewer"):
        dest = tmp_path / who
        plan = export(task, dest, who, "--plan")
        assert not plan["written"] and not dest.exists()
        with pytest.raises(ValueError, match="manifest changed"):
            export(task, dest, who, "--digest", "0" * 64)
        assert not dest.exists()
        out = export(task, dest, who, "--digest", plan["manifest_sha256"])
        assert out == {**plan, "written": True}
        assert (
            cli("pack", "inspect", dest, "--digest", plan["manifest_sha256"])["stage"]
            == "approved"
        )
        names = {m["path"] for m in plan["files"]}
        assert names == {
            p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()
        } - {"manifest.json"}
        joined = "\n".join((dest / name).read_text(encoding="utf-8") for name in names)
        assert "PRIVATE_" not in joined and "模拟委托人" not in joined
        assert all(not n.startswith(("solution/", "p2b/", "checks/")) for n in names)
        if who == "solver":
            assert names == {
                "instruction.md",
                "context.json",
                "assignment.json",
                "deliverables.json",
                "materials/rules.md",
                "materials/events.csv",
            }
            assert "反例" not in joined and "完成量：1" not in joined
        else:
            assert {
                "evidence.json",
                "rubric.json",
                "samples/alt_correct/detail.csv",
            } <= names
        with pytest.raises(ValueError, match="new export directory"):
            export(task, dest, who)
    with pytest.raises(ValueError, match="outside the task"):
        export(task, task / "solver", "solver")


def test_manifest_check_rejects_edits_and_extra_files(task, tmp_path):
    dest = tmp_path / "trial"
    ok = export(task, dest, "solver", "--draft")
    with pytest.raises(ValueError, match="digest"):
        cli("pack", "inspect", dest, "--digest", "0" * 64)
    private = dest / "notes.txt"
    private.write_text("Unplanned")
    with pytest.raises(ValueError, match="Unexpected"):
        cli("pack", "inspect", dest)
    private.unlink()
    (dest / "instruction.md").write_text("Revised")
    with pytest.raises(ValueError, match="differs"):
        cli("pack", "inspect", dest, "--digest", ok["manifest_sha256"])


def test_inspect_refuses_relabelling_a_reviewer_directory_as_solver(task, tmp_path):
    dest = tmp_path / "review"
    export(task, dest, "reviewer", "--draft")
    manifest = dest / "manifest.json"
    record = load_json(manifest)
    write_json(manifest, {**record, "audience": "solver"})
    with pytest.raises(ValueError, match="audience"):
        cli("pack", "inspect", dest)


def test_review_integrity_and_escaped_html(task, tmp_path):
    before = preflight(task)
    rationale = load_json(task / RATIONALE)
    attack = "</title><script>shouldNeverRun()</script>"
    write_json(task / RATIONALE, {**rationale, "decision": attack})
    assert preflight(task)["digest"] != before["digest"]
    review(task, "return", attack)
    page = tmp_path / "report.html"
    cli("pack", "preflight", task, "--html", page)
    raw = page.read_text(encoding="utf-8")
    assert attack not in raw and "&lt;script&gt;" in raw
    with pytest.raises(ValueError, match="outside the task"):
        cli("pack", "preflight", task, "--html", task / "private.html")
    with pytest.raises(ValueError, match="new .html"):
        cli("pack", "preflight", task, "--html", page)
    hist = load_json(task / HISTORY)
    hist["entries"][-1]["note"] = "edited"
    write_json(task / HISTORY, hist)
    with pytest.raises(ValueError, match="history checksum"):
        preflight(task)


@pytest.mark.parametrize(
    "field,value", [("artifact_sha256", "0" * 64), ("outcome", "timeout")]
)
def test_calibration_contract_and_receipt_are_linked(
    task, tmp_path, capsys, field, value
):
    path = task / "p2b/boundary.json"
    record = load_json(path)
    record["observations"][0][field] = value
    write_json(path, record)
    code = main(["pack", "preflight", str(task), "--json"])
    result = capsys.readouterr()
    assert code == 2 and "calibration receipt" in json.loads(result.err)["error"]


def test_solver_draft_requires_a_confirmed_and_unchanged_assignment(task, tmp_path):
    (task / "instruction.md").write_text("Substitute")
    with pytest.raises(ValueError, match="scope changed"):
        export(task, tmp_path / "trial", "solver", "--draft")
    assert not (tmp_path / "trial").exists()


def test_distinct_contrasts_can_share_a_correct_component_after_reveal(task):
    samples = task / "p2b/samples"
    alternate = samples / "alt_correct"
    original = samples / "should_pass"
    shutil.copyfile(original / "detail.csv", alternate / "detail.csv")
    assert "sample_calibration_stale" in preflight(task)["blockers"]
    shutil.copyfile(original / "summary.md", alternate / "summary.md")
    with pytest.raises(ValueError, match="Candidate file outside"):
        preflight(task)


def test_fixture_integrity_before_execution(monkeypatch, tmp_path):
    from practice2bench import author_demo

    root = tmp_path / "edited"
    shutil.copytree(ROOT / "examples/repair-handoff", root)
    (root / "checks/status.py").write_text("raise AssertionError('must never run')")
    monkeypatch.setattr(author_demo, "resource", lambda p: root)
    with pytest.raises(ValueError, match="differs"):
        cli("author", "demo", "--case", "repair", "--out", tmp_path / "new")
