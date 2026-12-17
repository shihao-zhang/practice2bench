"""Exercise real authoring, review and correction with two independent tasks."""

import json
import runpy
from pathlib import Path

import pytest

from practice2bench.cli import dispatch
from practice2bench.taskpack.storage import load_json, load_yaml

# Draft solver manifest hashes from v0.4.0rc1, in base and variant order.
# This also pins the file list, contents and absence of author-only evidence.
SOLVER_MANIFESTS = {
    "diligence": (
        "299908ac6f62be8b6c9a105d722ef264e975514f68c16851068fe5dc6c611d50",
        "6ce35c368e230586520219b016577da4f5e4a5edd235bf19bf10828cecf5a699",
    ),
    "research": (
        "e7b59a035754919b61c478db914183a0580f538c149914edfea1b1376eb0f7f1",
        "3f6a7030a9dabc6192da43be1bf1a194f45bcb7965366a440b82d48e2cdba8e9",
    ),
}


def cli(*args):
    return dispatch([str(s) for s in args], as_json=True)


@pytest.fixture(scope="module", params=["diligence", "research"])
def exercises(request, tmp_path_factory):
    case = request.param
    base = tmp_path_factory.mktemp(case)
    for n in (0, 1):
        out = base / str(n)
        args = [] if not n and case == "diligence" else ["--case", case]
        if n:
            args.append("--variant")
        receipt = cli("author", "demo", "--out", out, *args)
        assert receipt == load_json(out / "receipt.json")
        assert receipt["case"] == case and receipt["variant"] is bool(n)
        assert receipt["solver"]["manifest_sha256"] == SOLVER_MANIFESTS[case][n]
        assert receipt["stage"] == "resubmitted"
        assert receipt["live_calls"] == 0 and receipt["synthetic"]
        assert not receipt["approved"] and not receipt["independent_alternatives"]
        assert receipt["before"]["should_fail"] == "pass"
        assert receipt["before"]["alt_correct"] == "valid_fail"
        assert receipt["after"] == {
            "should_pass": "pass",
            "alt_correct": "pass",
            "should_fail": "valid_fail",
            "wrong_numbers": "valid_fail",
        }
        assert not receipt["blockers"] and not receipt["calibration_gaps"]
        assert receipt["revision_before"] != receipt["revision_after"]
    return case, base


def test_professional_replay_and_review(exercises):
    case, base = exercises
    assert load_yaml(base / "0/synthetic/brief.yaml") == load_yaml(
        Path(__file__).parents[1] / "examples" / case / "brief.yaml"
    )
    for d in [base / "0", base / "1"]:
        receipt = load_json(d / "receipt.json")
        for audience in ["solver", "reviewer"]:
            assert cli(
                "pack",
                "inspect",
                d / audience,
                "--digest",
                receipt[audience]["manifest_sha256"],
            )["pinned"]
        assert {p.name for p in (d / "solver").iterdir()} == {
            "instruction.md",
            "assignment.json",
            "context.json",
            "deliverables.json",
            "manifest.json",
            "materials",
        }
        context = load_json(d / "blind-context.json")
        assert not context["revealed_at"] and "final_candidate" not in context
        assert "评分草稿" not in json.dumps(context, ensure_ascii=False)
        rubric = load_json(d / "reviewer/rubric.json")
        claim = next(
            rule["claim_quote"] for rule in rubric if rule["id"] == "reasoning"
        )
        assert claim in context["instruction"]
        assert (
            claim
            in (d / "review.html")
            .read_text(encoding="utf-8")
            .split('class="practice"')[0]
        )
        report = load_json(d / "reviewer/evidence.json")
        assert "inside_not_independently_tested" in report["warnings"]
        assert report["judges"] == ["fake"]
        checks = {c["id"]: c for c in rubric}
        assert "should_fail" in checks["reasoning"]["outside"]
        assert "should_fail" not in checks["numbers"]["outside"]
        assert "wrong_numbers" in checks["numbers"]["outside"]
        assert "alt_correct" in checks["reasoning"]["inside"]
        assert "counterexample_accepted" in load_json(d / "before.json")["blockers"]
        html = (d / "review.html").read_text(encoding="utf-8")
        assert "预录" in html and "待审主张" in html and "<script" not in html
        assert (
            html.index('class="case"')
            < html.index('class="practice"')
            < html.index('class="fold"')
        )
        choices, result = html.split('<div class="response"', 1)
        assert choices.count('type="radio"') == 5 and "演练保留" in result
        for option in ("只采用甲", "只采用乙", "都能采用", "都要退回", "还缺证据"):
            assert f'value="{option}"' in choices
        assert "误拒" not in choices and "第一答与提示" in result
        assert not (d / "reviewer/p2b").exists()
        assert (
            set(load_json(d / "reviewer/evidence.json")["independent_alternatives"])
            == set()
        )


def test_first_answer_and_private_draft_survive_revision(exercises):
    case, base = exercises
    workshop = load_json(
        Path(__file__).parents[1] / "examples" / case / "workshop.json"
    )
    initial = workshop["interview"].splitlines()[1].split("，", 1)[1]
    for n, scenario in enumerate(("base", "variant")):
        d = base / str(n)
        disclosure = load_json(d / "synthetic/disclosure.json")
        assert disclosure["initial_answer"] == initial
        shown, private = disclosure["entries"]
        assert shown["source"] == "assistant_shown"
        assert shown["text"] in load_json(d / "blind-context.json")["instruction"]
        assert private == {
            "source": "private_note",
            "text": workshop[scenario]["draft"],
        }
        assert private["text"] not in (d / "blind-interview.txt").read_text("utf-8")
        assert load_json(d / "task/p2b/pre-reveal.json")["disclosure_sha256"]
        report = load_json(d / "reviewer/evidence.json")
        summary = load_json(d / "receipt.json")["disclosure"]
        assert (
            summary
            == report["disclosure"]
            == load_json(d / "before.json")["disclosure"]
        )
        assert summary["initial_answer_recorded"]
        assert summary["initial_answer_basis"] == "labeled_text"
        assert summary["status"] == summary["prior_exposure"] == "unknown"
        assert summary["criterion_sources"] == {
            "numbers": "unknown",
            "reasoning": "unknown",
        }
        assert summary["compared_fragments"] == 1  # The shared claim is excluded.
        assert not summary["shown_matches"] and not summary["private_matches"]
        assert report["audit"] == "clean" and "disclosure:unknown" in report["warnings"]
        for text in (initial, private["text"]):
            assert text not in json.dumps(report, ensure_ascii=False)
        html = (d / "review.html").read_text("utf-8")
        assert html.index('class="fold"') < html.index(initial)


def test_triage_can_trace_both_prior_mistakes_after_revision(exercises):
    _, base = exercises
    for d in (base / "0", base / "1"):
        command = ("pack", "triage", d / "task")
        plan = cli(*command, "--plan")
        selection = (*command, "--seed", plan["seed"])
        answers = cli(*selection, "--digest", plan["digest"])["answers"]
        revealed = cli(*selection, "--reveal", plan["digest"])["answers"]
        assert len(answers) == 3
        assert {
            x["sample"] for x in revealed if x["selection"] == "previous_return"
        } == {"alt_correct", "should_fail"}
        for answer, row in zip(answers, revealed, strict=True):
            assert set(answer) == {"number", "files"}
            assert answer["number"] == row["number"]
            assert row["evidence"]["reasoning"]
            assert answer["files"][0]["text"] == (
                d / "reviewer/samples" / row["sample"] / "memo.md"
            ).read_text("utf-8")


def test_one_change_within_family(exercises):
    case, base = exercises
    a, b = base / "0", base / "1"

    def visible(d):
        return {
            p.relative_to(d).as_posix(): p.read_bytes()
            for p in (d / "solver").rglob("*")
            if p.is_file() and p.name != "manifest.json"
        }

    x, y = visible(a), visible(b)
    assert x.keys() == y.keys()
    changed = [p for p in x if x[p] != y[p]]
    assert changed == [
        "solver/materials/notes.md" if case == "diligence" else "solver/instruction.md"
    ]
    lhs, rhs = [t[changed[0]].splitlines() for t in (x, y)]
    assert sum(l != r for l, r in zip(lhs, rhs, strict=True)) == 1
    original, alternate = [load_yaml(d / "task/p2b/task.yaml") for d in (a, b)]
    assert (
        original["id"] != alternate["id"] and original["family"] == alternate["family"]
    )
    answers = [
        (d / "reviewer/samples/should_pass/memo.md").read_text(encoding="utf-8")
        for d in (a, b)
    ]
    if case == "diligence":
        assert "12%" in answers[0] and "70%" in answers[0]
        assert "22%" in answers[1] and "80%" in answers[1]
    else:
        assert "上升 10%" in answers[0] and "下降 20%" in answers[1]


def test_actual_recalculation_rejects_bad_numbers(exercises, tmp_path):
    _, base = exercises
    for n in ("0", "1"):
        d = base / n
        check = runpy.run_path(str(d / "task/p2b/checks/worksheet.py"))["check"]
        materials = d / "solver/materials"
        for name, expected in (
            ("should_pass", "met"),
            ("alt_correct", "met"),
            ("should_fail", "met"),
            ("wrong_numbers", "unmet"),
        ):
            assert check(d / "reviewer/samples" / name, materials)["status"] == expected
        data = (d / "reviewer/samples/should_pass/numbers.csv").read_text(
            encoding="utf-8"
        )
        for wrong in [
            data + data.splitlines()[1] + "\n",
            data.replace(",10\n", ",NaN\n", 1),
            "",
            "metric,value\nwrong,7\n",
        ]:
            assert wrong != data
            (tmp_path / "numbers.csv").write_text(wrong, encoding="utf-8")
            assert check(tmp_path, materials)["status"] == "unmet"


def test_preparation_options_and_no_overwrite(tmp_path):
    for case in ("diligence", "research", "repair"):
        assert (
            "instruction:"
            in cli("author", "guide", "--example", "--case", case)["text"]
        )
    assert (
        cli("author", "guide", "--example")["resource"]
        == "examples/diligence/brief.yaml"
    )
    with pytest.raises(ValueError, match="variant"):
        cli(
            "author", "demo", "--case", "repair", "--variant", "--out", tmp_path / "try"
        )
    assert not (tmp_path / "try").exists()
    with pytest.raises(ValueError, match="new directory"):
        cli("author", "demo", "--out", tmp_path)


def test_untrusted_source_never_materializes_or_executes(monkeypatch, tmp_path):
    from practice2bench import professional

    data = professional.inputs("research")
    data["checks/worksheet.py"] = b"raise AssertionError('unsafe check')"
    monkeypatch.setattr(professional, "inputs", lambda case: data)
    dest = tmp_path / "untrusted"
    with pytest.raises(ValueError, match="differs"):
        cli("author", "demo", "--case", "research", "--out", dest)
    assert not (dest / "task").exists()
    assert not (dest / "synthetic").exists()
