"""Observed institutional value is separate from raw task pass rates."""

import hashlib
import json
from pathlib import Path

import pytest

from practice2bench.cli import dispatch, main
from practice2bench.taskpack.storage import load_json, write_json

ROOT = Path(__file__).parents[1]
TASK = ROOT / "examples/travel-expense/task"


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def cli(*args):
    return dispatch(["pilot", *map(str, args)], as_json=True)


def log(root, name, workflow="assisted", family="case", **changes):
    data = {
        "id": name,
        "workflow": workflow,
        "synthetic": True,
        "task_id": name,
        "family": family,
        "pack_revision": digest(name),
        "author": "a",
        "reviewer": "b",
        "author_minutes": 45,
        "peer_minutes": 15,
        "revisions": 1,
        "blind_first": True,
        "peer_review": "agreed",
        "peer_ref": "peer-record",
        "decision": "accepted",
        "institution_ref": "receipt",
        "novelty": "new",
        "retest_ref": "review",
    }
    path = root / (name + ".json")
    write_json(path, {**data, **changes})
    return path


def trials(root, name="job", *, mutate=None):
    aa, ab = root / "aa", root / "ab"
    for phase, combo, n in (("aa", "A", 4), ("ab", "A", 5), ("ab", "B", 5)):
        for i in range(n):
            key = f"{name}-{phase}-{combo}-{i}"
            folder = root / phase / key
            info = {
                "task_id": name,
                "run_id": key,
                "family": "case",
                "task_version": 1,
                "rubric_revision": digest(name),
                "phase": phase,
                "started_at": f"2026-01-0{1 if phase == 'aa' else 2}T12:00:0{i}Z",
                "combo_sha256": digest(combo),
                "effective_config_sha256": digest(combo + "config"),
                "non_model_sha256": digest("same"),
                "actual_model": "model-" + combo,
                "harness": "example",
                "harness_version": "one",
                "model_vendor": "example",
            }
            met = combo == "B"
            score = {
                "task_id": name,
                "task_version": 1,
                "scoring_eligible": True,
                "rubric_revision": digest("rules"),
                "outcome": "pass" if met else "valid_fail",
                "criteria": [
                    {
                        "id": "evidence",
                        "version": 1,
                        "method": "deterministic",
                        "status": "met" if met else "unmet",
                        "scored": True,
                        "violated": not met,
                    }
                ],
            }
            if mutate:
                mutate(info, score, phase, combo, i)
            write_json(folder / "meta.json", info)
            write_json(folder / "verdict.json", score)
    return ["--baseline-runs", aa, "--runs", ab]


def test_contract_and_safe_blank_entry(tmp_path, capsys):
    out = tmp_path / "private.json"
    assert cli("schema") == load_json(ROOT / "schemas/pilot-entry.json")
    cli("record", "--id", "blank", "--workflow", "usual", "--out", out)
    row = load_json(out)
    assert row["task_id"] is None and row["decision"] == "pending"
    assert row["peer_review"] == "pending" and not row["blind_first"]
    assert row["author_minutes"] is None and row["institution_ref"] is None
    with pytest.raises(ValueError, match="new"):
        cli("record", "--id", "blank", "--workflow", "usual", "--out", out)
    assert load_json(out) == row
    stats = cli("report", out)["workflows"]["usual"]
    assert stats["expert_minutes"] is None and stats["confirmed_per_100h"] is None
    with pytest.raises(ValueError, match="Duplicate"):
        cli("report", out, out)
    write_json(out, {**row, "author_minutes": -2})
    assert main(["pilot", "report", str(out), "--json"]) == 2
    assert "error" in json.loads(capsys.readouterr().err)


def test_binding_to_task_and_real_solver_inventory(tmp_path):
    demo = tmp_path / "demo"
    receipt = dispatch(["author", "demo", "--out", str(demo)], as_json=True)
    out = tmp_path / "entry.json"
    args = [
        "record",
        "--id",
        "short",
        "--workflow",
        "assisted",
        "--task",
        demo / "task",
        "--solver",
        demo / "solver",
        "--answer",
        demo / "reviewer/samples/alt_correct",
        "--out",
    ]
    cli(*args, out)
    row = load_json(out)
    assert row["pack_revision"] == receipt["revision_after"]
    assert row["solver_sha256"] == receipt["solver"]["manifest_sha256"]
    assert row["synthetic"] and row["answer_sha256"] and not row["blind_first"]
    assert str(tmp_path) not in out.read_text("utf8")
    assert "投委会" not in out.read_text("utf8")
    assert cli("report", out)["synthetic"]
    (demo / "solver/instruction.md").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="manifest"):
        cli(*args, tmp_path / "x.json")
    assert not (tmp_path / "x.json").exists()


def test_hours_include_failed_attempts_and_same_family_counts_once(tmp_path):
    accepted = log(tmp_path, "job")
    variant = log(tmp_path, "variant")
    dropped = log(
        tmp_path,
        "drop",
        family=None,
        decision="abandoned",
        task_id=None,
        pack_revision=None,
        peer_review="pending",
        peer_minutes=0,
        author_minutes=30,
        revisions=0,
    )
    result = cli("report", variant, accepted, dropped, *trials(tmp_path))
    row = result["workflows"]["assisted"]
    assert row["expert_minutes"] == 150 and row["revisions"] == 2
    assert row["new_accepted_families"] == row["confirmed_families"] == 1
    assert row["confirmed_per_100h"] == 40
    assert row["decisions"]["abandoned"] == 1
    assert result["descriptive_only"] and "model_score" not in result
    assert result["workflows"]["usual"]["confirmed_per_100h"] is None
    assert "peer-record" not in json.dumps(result)
    assert (
        cli("report", accepted)["workflows"]["assisted"]["confirmed_per_100h"] is None
    )


def test_duplicate_old_shared_unknown_and_peer_gaps(tmp_path):
    one, two = log(tmp_path, "first"), log(tmp_path, "second", "usual")
    old = log(tmp_path, "old", family="catalog", novelty="existing")
    unknown = log(tmp_path, "unclear", family="maybe", novelty="unknown")
    result = cli("report", one, two, old, unknown)
    assert result["shared_families"] == ["case"]
    for arm in result["workflows"].values():
        assert arm["new_accepted_families"] == 0
    assert result["workflows"]["assisted"]["new_accepted_per_100h"] is None
    for fields in (
        {"blind_first": False},
        {"reviewer": "a"},
        {"peer_review": "disagreement"},
        {"peer_review": "missing_evidence"},
        {"peer_ref": None},
        {"institution_ref": None},
        {"retest_ref": None},
    ):
        p = log(tmp_path, "job", **fields)
        report = cli("report", p, *trials(tmp_path))
        assert report["workflows"]["assisted"]["confirmed_families"] == 0
        assert report["entries"][0]["gaps"]
    with pytest.raises(ValueError, match="synthetic"):
        cli("report", one, log(tmp_path, "real", synthetic=False))


@pytest.mark.parametrize(
    "fault",
    [
        "infra_error",
        "timeout",
        "undecidable",
        "missing_judge",
        "same_model",
        "drift",
        "old_pack",
        "rubric",
        "overlap",
        "same_run",
        "no_hash",
        "non_model",
        "wrong_family",
        "recorded_judge",
        "old_profile",
    ],
)
def test_unreliable_comparisons_never_raise_yield(tmp_path, fault):
    entry = log(tmp_path, "job")

    def mutate(meta, v, phase, combo, i):
        if fault == "same_model":
            meta["actual_model"] = "same"
        if phase != "ab" or combo != "A" or i != 0:
            return
        if fault in {"infra_error", "timeout", "undecidable"}:
            v["outcome"] = fault
        if fault == "missing_judge":
            v["criteria"].append(
                {
                    "id": "r",
                    "version": 1,
                    "method": "judged",
                    "scored": True,
                    "status": "undecidable",
                }
            )
        if fault == "wrong_family":
            meta["family"] = "other"
        if fault == "old_profile":
            meta.pop("effective_config_sha256")
        if fault == "recorded_judge":
            v["criteria"][0]["method"] = "judged"
            v["data_flow_plan"] = {"implementation": "fake"}
        if fault == "drift":
            meta["actual_model"] = "alias"
        if fault == "old_pack":
            meta["rubric_revision"] = digest("old")
        if fault == "rubric":
            v["rubric_revision"] = digest("old")
        if fault == "overlap":
            meta["started_at"] = "2025-01-01T10:00:00Z"
        if fault == "same_run":
            meta["run_id"] = "job-aa-A-0"
        if fault == "no_hash":
            meta.pop("non_model_sha256")
        if fault == "non_model":
            meta["non_model_sha256"] = digest("changed")

    result = cli("report", entry, *trials(tmp_path, mutate=mutate))
    assert result["workflows"]["assisted"]["confirmed_per_100h"] is None
    row = result["entries"][0]
    assert row["gaps"] and not row["confirmed"]
    if fault in {"infra_error", "timeout", "undecidable"}:
        assert row["outcomes"][fault] == 1 and row["outcomes"]["valid_fail"] == 8
    if fault == "missing_judge":
        assert (
            row["outcomes"]["valid_fail"] == 9 and "incomplete_judging" in row["gaps"]
        )


def test_complete_but_indistinguishable_is_not_missing_data(tmp_path):
    entry = log(tmp_path, "job")

    def same(meta, score, phase, combo, n):
        score["outcome"] = "pass"
        score["criteria"][0].update(status="met", violated=False)

    result = cli("report", entry, *trials(tmp_path, mutate=same))
    group = result["workflows"]["assisted"]
    assert group["new_accepted_per_100h"] == 100
    assert group["confirmed_per_100h"] == 0
    assert group["no_clear_separation"] == ["case"] and not group["awaiting_evidence"]


def test_recording_never_counts_a_self_review_or_relabels_a_revision(tmp_path):
    a = log(tmp_path, "a", reviewer="a", issues=["missing_evidence", "narrow_rubric"])
    b = log(tmp_path, "b", pack_revision=digest("a"), family="elsewhere")
    with pytest.raises(ValueError, match="families"):
        cli("report", a, b)
    report = cli("report", a)
    assert report["workflows"]["assisted"]["issues"] == {
        "missing_evidence": 1,
        "narrow_rubric": 1,
    }
    assert "independent_review_unconfirmed" in report["entries"][0]["gaps"]
