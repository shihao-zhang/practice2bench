"""Regression tests for the anonymous, read-only calibration review."""

import json
import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch, main
from practice2bench.taskpack.coverage import COVERAGE, calibrate
from practice2bench.taskpack.pack import STATE_FILE
from practice2bench.taskpack.preflight import (
    HISTORY,
    matched_return_outcomes,
    preflight,
    review_submission,
)
from practice2bench.taskpack.samples import ORIGINS, SAMPLES, sample_digest
from practice2bench.taskpack.storage import fingerprint, load_json, write_json
from practice2bench.taskpack.triage import _draw, triage


@pytest.fixture
def task(tmp_path):
    example = Path(__file__).parents[1] / "examples/travel-expense/task"
    return shutil.copytree(example, tmp_path / "private-work")


def calibrations(task, outcomes):
    """Simulate local receipts, including partial judgments, without a network."""
    receipt = load_json(task / COVERAGE)
    for row in receipt["observations"]:
        if row["sample"] in outcomes:
            row["outcome"] = outcomes[row["sample"]]
    write_json(task / COVERAGE, receipt)
    state = load_json(task / STATE_FILE)
    state["calibration_sha256"] = fingerprint(receipt)
    write_json(task / STATE_FILE, state)


@pytest.fixture(scope="module")
def returned_pack(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic") / "trial"
    dispatch(["author", "demo", "--out", str(root)], as_json=True)
    return root / "task"


def incomparable_rows(task, page):
    dispatch(["pack", "preflight", str(task), "--html", str(page)], as_json=True)
    html = page.read_text(encoding="utf-8")
    assert "退回时" in html
    return html.count("<td>不可比较</td>")


def test_replay_is_anonymous_until_reveal_and_read_only(returned_pack, monkeypatch):
    task = returned_pack
    start = sample_digest(task)

    def forbidden(*args, **kwargs):
        pytest.fail("Triage should only read existing evidence.")

    monkeypatch.setattr("practice2bench.verify.service.verify_task", forbidden)
    command = ["pack", "triage", str(task)]
    plan = dispatch(command, as_json=True)
    seed, receipt = plan["seed"], plan["digest"]
    seeded = [*command, "--seed", seed]
    assert dispatch([*seeded, "--plan"], as_json=True) == plan
    assert plan["stage"] == "plan" and plan["selected_count"] == 3
    assert all(
        set(file) == {"number", "format", "bytes"}
        for x in plan["answers"]
        for file in x["files"]
    )
    answers = dispatch([*seeded, "--digest", receipt], as_json=True)
    assert answers["stage"] == "answers" and answers["question"]
    for page in plan, answers:
        raw = json.dumps(page)
        for word in (
            "alt_correct",
            "should_",
            "wrong_numbers",
            "numbers.csv",
            "memo.md",
            "author_agent",
            "expected",
            "outcome",
            "origin",
            "selection",
            "valid_fail",
            "judge",
            str(task),
        ):
            assert word not in raw
    opened = dispatch([*seeded, "--reveal", receipt], as_json=True)
    assert opened["stage"] == "revealed"
    assert len(opened["unselected"]) == 1
    returned = {
        x["sample"]: (x["last_return_outcome"], x["outcome"])
        for x in opened["answers"]
        if x["selection"] == "previous_return"
    }
    assert returned == {
        "alt_correct": ("valid_fail", "pass"),
        "should_fail": ("pass", "valid_fail"),
    }
    for i, (preview, item, label) in enumerate(
        zip(plan["answers"], answers["answers"], opened["answers"], strict=True), 1
    ):
        assert preview["number"] == item["number"] == label["number"] == i
        assert "reasoning" in label["evidence"]
        for name, entry, file in zip(
            opened["deliverables"], preview["files"], item["files"], strict=True
        ):
            raw_bytes = (task / SAMPLES / label["sample"] / name).read_bytes()
            assert entry["bytes"] == len(raw_bytes)
            assert file == {**entry, "text": raw_bytes.decode("utf-8-sig")}
            assert file["text"] not in json.dumps(opened, ensure_ascii=False)
    assert sample_digest(task) == start


@pytest.mark.parametrize("change", ["replace", "relabel"])
def test_previous_return_requires_matching_content_and_expectation(
    returned_pack, tmp_path, change
):
    task = shutil.copytree(returned_pack, tmp_path / "task")
    before = preflight(task)
    previous = before["history"][0]
    assert previous["decision"] == "return"
    assert previous["sample_evidence"] == {
        s["sample"]: {
            "artifact_sha256": s["artifact_sha256"],
            "expected": s["expected"],
        }
        for s in before["samples"]
    }
    assert matched_return_outcomes(before) == previous["sample_outcomes"]
    if change == "replace":
        name = "should_fail"
        # Same name and expectation, different memo and worksheet.
        shutil.copytree(
            task / SAMPLES / "wrong_numbers", task / SAMPLES / name, dirs_exist_ok=True
        )
    else:
        name = "wrong_numbers"
        origins = load_json(task / ORIGINS)
        origins["samples"][name]["kind"] = "alt_correct"
        write_json(task / ORIGINS, origins)
    assert name not in matched_return_outcomes(preflight(task))
    calibrate(task, judge="fake", trust_checks=True)
    current = preflight(task)
    assert matched_return_outcomes(current) == {
        k: v for k, v in previous["sample_outcomes"].items() if k != name
    }
    assert incomparable_rows(task, tmp_path / "changed.html") == 1
    plan = triage(task, seed="same-name")
    opened = triage(task, seed=plan["seed"], reveal=plan["digest"])
    picked = {s["sample"]: s for s in opened["answers"]}
    assert all(
        row["last_return_outcome"] is None and row["selection"] != "previous_return"
        for row in opened["answers"]
        if row["sample"] == name
    )
    if change == "replace":
        assert {
            s["sample"]
            for s in opened["answers"]
            if s["selection"] == "previous_return"
        } == {"alt_correct"}
    else:
        assert picked[name]["selection"] == "current"


def test_legacy_approved_history_stays_pinned_without_comparing_old_names(
    returned_pack, tmp_path
):
    task = shutil.copytree(returned_pack, tmp_path / "legacy")
    review_submission(task, "approve", preflight(task)["digest"], "Synthetic approval")
    path = task / HISTORY
    legacy = load_json(path)
    entries = []
    # Reconstruct exactly the pre-v0.5 chain without the new optional key.
    for entry in legacy["entries"]:
        del entry["sample_evidence"]
        entry["reviewed_sha256"] = fingerprint(
            {"evidence": entry["evidence_sha256"], "entries": entries}
        )
        entries.append(entry)
    legacy["entries_sha256"] = fingerprint(entries)
    write_json(path, legacy)
    original = path.read_bytes()
    pinned = fingerprint(
        {"evidence": entries[-1]["evidence_sha256"], "entries": entries}
    )
    report = preflight(task)
    assert report["stage"] == "approved" and report["digest"] == pinned
    assert report["history"] == entries
    assert not matched_return_outcomes(report)
    assert incomparable_rows(task, tmp_path / "legacy.html") == len(report["samples"])
    plan = triage(task, seed="legacy")
    assert plan["selected_count"] == 1
    opened = triage(task, seed=plan["seed"], reveal=plan["digest"])
    assert opened["answers"][0]["selection"] == "spot_check"
    assert opened["answers"][0]["last_return_outcome"] is None
    assert opened["last_return_revision"] is None
    assert path.read_bytes() == original
    review_submission(task, "return", pinned, "Start a new review")
    updated = preflight(task)
    assert updated["history"][:-1] == entries
    latest = updated["history"][-1]
    assert latest["reviewed_sha256"] == pinned
    assert matched_return_outcomes(updated) == latest["sample_outcomes"]


def test_new_sample_bindings_are_complete_and_checksum_protected(task):
    review_submission(task, "return", preflight(task)["digest"], "Synthetic review")
    path = task / HISTORY
    saved = load_json(path)
    evidence = saved["entries"][0]["sample_evidence"]
    evidence["should_pass"]["expected"] = "valid_fail"
    write_json(path, saved)
    with pytest.raises(ValueError, match="history checksum"):
        preflight(task)
    del evidence["should_pass"]
    write_json(path, saved)
    with pytest.raises(ValueError, match="sample evidence"):
        preflight(task)


def test_current_disputes_and_faults_stay_distinct(task):
    calibrations(
        task,
        {
            "alt_correct": "valid_fail",
            "should_fail": "pass",
            "alt_anthropic": "timeout",
            "missing_total": "infra_error",
        },
    )
    plan = triage(task, seed="stable")
    r = triage(task, seed="stable", reveal=plan["digest"])
    assert {s["sample"]: s["selection"] for s in r["answers"]} == {
        "alt_correct": "current",
        "should_fail": "current",
        "should_pass": "spot_check",
    }
    assert {s["sample"]: s["outcome"] for s in r["unselected"]} == {
        "alt_anthropic": "timeout",
        "missing_total": "infra_error",
    }
    assert "counterexample_accepted" in r["blockers"]
    calibrations(task, {"alt_correct": "undecidable", "should_fail": "undecidable"})
    assert triage(task)["selected_count"] == 1
    calibrations(task, {"should_pass": "undecidable"})
    empty = triage(task)
    assert empty["reason"] == "no_scored_answers" and not empty["answers"]


def test_repeated_artifacts_do_not_become_an_extra_spot_check():
    def sample(name, artifact, expected, outcome):
        return {
            "sample": name,
            "artifact_sha256": artifact,
            "expected": expected,
            "outcome": outcome,
        }

    pool = [
        sample("a", "one", "pass", "valid_fail"),
        sample("b", "one", "pass", "valid_fail"),
        sample("c", "two", "pass", "valid_fail"),
        sample("d", "one", "valid_fail", "valid_fail"),
        sample("e", "two", "valid_fail", "valid_fail"),
        sample("f", "one", "valid_fail", "pass"),
        sample("incomplete", "four", "pass", "pass"),
    ]
    report = {"samples": pool, "blockers": ["sample_delivery_mismatch:incomplete"]}
    for index in range(16):
        seed = str(index)
        drawn = _draw(report, seed, {})
        assert len(drawn) == 2
        assert {item["expected"] for item, _ in drawn} == {"pass", "valid_fail"}
        assert len({item["artifact_sha256"] for item, _ in drawn}) == 2
        assert all(stage == "current" for _, stage in drawn)
        assert drawn == _draw({**report, "samples": pool[::-1]}, seed, {})


def test_invalid_private_history_and_changed_reveal_are_not_displayed(
    task, monkeypatch
):
    before = preflight(task)
    seed = "reproducible"
    plan = triage(task, seed=seed)
    state = load_json(task / STATE_FILE)
    state["task_reviews"] = ["PRIVATE NOTE"]
    write_json(task / STATE_FILE, state)
    with pytest.raises(ValueError, match="preflight privately") as caught:
        triage(task, seed=seed)
    assert "PRIVATE" not in str(caught.value)
    snapshots = iter([before, {**before, "digest": "changed"}])
    monkeypatch.setattr(
        "practice2bench.taskpack.triage.preflight", lambda _: next(snapshots)
    )
    with pytest.raises(ValueError, match="Evidence changed"):
        triage(task, seed=seed, reveal=plan["digest"])


def test_stale_version_and_changed_review_reject_the_previous_selection(task):
    plan = triage(task)
    assert plan["selected_count"] == 1
    receipt = plan["digest"]
    with pytest.raises(ValueError, match="seed"):
        triage(task, reveal=receipt)
    with pytest.raises(ValueError, match="digest"):
        triage(task, seed="another", digest=receipt)
    with pytest.raises(ValueError, match="only one"):
        triage(task, seed=plan["seed"], reveal=receipt, plan=True)
    review_submission(task, "return", preflight(task)["digest"], "PRIVATE REASON")
    with pytest.raises(ValueError, match="digest"):
        triage(task, seed=plan["seed"], reveal=receipt)
    changed = triage(task)
    assert "PRIVATE REASON" not in str(changed)
    (task / SAMPLES / "alt_correct/review.md").write_text(
        "PRIVATE REPLACEMENT", encoding="utf8"
    )
    with pytest.raises(ValueError, match="digest"):
        triage(task, seed=changed["seed"], digest=changed["digest"])
    new = triage(task)
    assert new["reason"] == "sample_calibration_stale" and not new["answers"]
    assert "PRIVATE" not in str(new)


def test_no_private_output_on_an_invalid_receipt_or_concurrent_edit(
    task, monkeypatch, capsys
):
    command = ["pack", "triage", str(task), "--json"]
    assert main(command) == 0
    plan = json.loads(capsys.readouterr().out)
    seeded = [*command, "--seed", plan["seed"], "--digest", plan["digest"]]
    original = Path.read_bytes

    def changed(path):
        if path.name == "review.md" and "samples" in path.parts:
            return b"PRIVATE REPLACEMENT"
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", changed)
    assert main(seeded) == 2
    captured = capsys.readouterr()
    assert not captured.out and "changed" in json.loads(captured.err)["error"]
    assert "PRIVATE" not in captured.err
    (task / COVERAGE).write_text("PRIVATE_INVALID_JSON", encoding="utf8")
    assert main(command) == 2
    error = capsys.readouterr()
    assert not error.out and "preflight" in json.loads(error.err)["error"]
    assert "PRIVATE" not in error.err
