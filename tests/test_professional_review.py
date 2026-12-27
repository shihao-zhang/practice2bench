"""Review new prose against frozen professional exercises without any live judge."""

import shutil

import pytest

from practice2bench.author_demo import demo
from practice2bench.taskpack.coverage import calibrate
from practice2bench.taskpack.preflight import preflight
from practice2bench.taskpack.samples import ORIGINS, SAMPLES
from practice2bench.taskpack.storage import load_json, write_json, write_text
from practice2bench.taskpack.triage import triage
from practice2bench.verify.judge import FakeJudge, artifact_fingerprint, read_artifacts
from practice2bench.verify.service import verify_task

# Provisional expectations for the private rehearsal, never sent to the judge.
# An empty memo template means returning the original assignment verbatim.
CASES = {
    "diligence": {
        "01": (
            "alt_correct",
            (
                "老客户年订阅额增长 12%，按家数的续约率由 75% 降至 70%。"
                "签章函确认 H2 未承继，连同 K 扣除，老客期末为 1350−100−130=1120 万元，"
                "期初为 1000 万元。看未续约比例也能核对方向，上期 2/8，本期 H、I、J 共 3/10。"
            ),
        ),
        "02": ("should_fail", None),
        "03": (
            "should_fail",
            (
                "老客年订阅额从 1000 万增至 1120 万，增长 12%。续约率由 6/8 降至 7/10。"
                "同一购买方绝不会换客户代码，光看编号就能认定 H2 是新客户，无需查签章函。"
                "所以期末 1350 万要扣除 H2 的 100 万和 K 的 130 万。"
            ),
        ),
    },
    "research": {
        "01": (
            "should_fail",
            (
                "未见流域云河、石谷的均值从 10 升至 11，不能写降低 20%。"
                "可报告本次四站均值从 10 降到 8，下降 20%。"
                "Q3、B3 与训练站在同一流域，这本身就证明测试数据泄漏。"
                "建议锁定模型，另选未参与训练和调参的新流域复测。"
            ),
        ),
        "02": (
            "alt_correct",
            (
                "按各站基线误差占比加权各站相对降幅，四站为"
                " (12×1/2+8×1/2−9×1/9−11×1/11)/40=20%。"
                "训练未覆盖的云河和石谷为 (−1−1)/20=−10%，误差反升 10%。"
                "可写本次四个新站平均绝对误差降低 20%。同流域不足以证明数据泄漏。"
                "建议预注册评估口径并锁定模型，由第三方在训练和调参都未用过的流域前瞻盲测。"
            ),
        ),
        "03": ("should_fail", None),
    },
}


@pytest.fixture(scope="module", params=CASES)
def pair(request, tmp_path_factory):
    root = tmp_path_factory.mktemp(request.param)
    for variant, name in [(False, "base"), (True, "variant")]:
        receipt = demo(root / name, case=request.param, variant=variant)
        assert receipt["synthetic"] and receipt["live_calls"] == 0
    return request.param, root / "base", root / "variant"


def test_review_unrecorded_submissions(pair, tmp_path):
    case, base, _ = pair
    task = base / "task"
    before = preflight(task)
    blind = tmp_path / "blind"
    shutil.copytree(base / "solver", blind / "solver")
    instruction = (blind / "solver/instruction.md").read_text(encoding="utf-8")
    worksheet = task / SAMPLES / "should_pass/numbers.csv"
    judge = FakeJudge.for_task(task)
    comparison = {}
    for number, (kind, memo) in CASES[case].items():
        answer = blind / number
        write_text(answer / "memo.md", memo or instruction)
        shutil.copyfile(worksheet, answer / "numbers.csv")
        assert artifact_fingerprint(read_artifacts(answer)) not in judge.recordings
        # The demo verified the shipped worksheet check against its pinned digest.
        verdict = verify_task(task, answer, judge, trust_checks=True)
        rows = {c["id"]: c for c in verdict["criteria"]}
        assert rows["numbers"]["status"] == "met"
        assert rows["reasoning"]["status"] == "undecidable"
        assert rows["reasoning"]["reason"] == "No recorded decision for this artifact."
        assert not rows["reasoning"]["artifact_evidence"]
        assert verdict["outcome"] == "undecidable" and not verdict["errors"]
        comparison[number] = {
            "provisional_kind": kind,
            "outcome": verdict["outcome"],
            "checks": {cid: row["status"] for cid, row in rows.items()},
            "reason": rows["reasoning"]["reason"],
        }

    # Only a separate disposable copy gets another calibration and a wrong label.
    trial = shutil.copytree(task, tmp_path / "trial")
    origins = load_json(trial / ORIGINS)
    for number, result in comparison.items():
        shutil.copytree(blind / number, trial / SAMPLES / number)
        origins["samples"][number] = {"kind": result["provisional_kind"]}
    shutil.copytree(task / SAMPLES / "alt_correct", trial / SAMPLES / "label_probe")
    origins["samples"]["label_probe"] = {"kind": "should_fail"}
    write_json(trial / ORIGINS, origins)
    assert "sample_calibration_stale" in preflight(trial)["blockers"]
    measured = calibrate(trial, judge="fake", trust_checks=True)
    report = preflight(trial)
    samples = {s["sample"]: s for s in report["samples"]}
    reasoning = next(c for c in report["criteria"] if c["id"] == "reasoning")
    for number, result in comparison.items():
        expected = (
            "pass" if result["provisional_kind"] == "alt_correct" else "valid_fail"
        )
        assert samples[number]["expected"] == expected
        result["expected"] = expected
        assert measured["sample_results"][number]["outcome"] == "undecidable"
        assert samples[number]["outcome"] == "undecidable"
        assert number in reasoning["unresolved"]
        assert f"unexpected_result:{number}:undecidable" in report["blockers"]
    assert samples["label_probe"]["expected"] == "valid_fail"
    assert samples["label_probe"]["outcome"] == "pass"
    assert "unexpected_result:label_probe:pass" in report["blockers"]
    assert "counterexample_accepted" in report["blockers"]
    assert not report["calibration_gaps"] and not reasoning["unexpected_rejections"]
    assert report["stage"] == "blocked"
    plan = triage(trial, seed="synthetic-review")
    revealed = triage(trial, seed=plan["seed"], reveal=plan["digest"])
    assert any(
        item["sample"] == "label_probe" and item["selection"] == "current"
        for item in revealed["answers"]
    )
    pending = {
        s["sample"] for s in revealed["unselected"] if s["outcome"] == "undecidable"
    }
    assert pending == comparison.keys()
    assert preflight(task)["digest"] == before["digest"]
    write_json(
        tmp_path / "comparison.json",
        {
            "answers": comparison,
            "label_probe": {
                key: samples["label_probe"][key] for key in ("expected", "outcome")
            },
            "blockers": report["blockers"],
            "calibration_gaps": report["calibration_gaps"],
        },
    )
    print(f"\n{case}  {blind}")


def test_single_change_invalidates_a_previously_recorded_pass(pair):
    case, base, variant = pair
    original = base / "task"
    same_answer = original / SAMPLES / "should_pass"
    recorded = FakeJudge.for_task(original)
    control = verify_task(original, same_answer, recorded, trust_checks=True)
    assert control["outcome"] == "pass"
    replay = verify_task(variant / "task", same_answer, recorded, trust_checks=True)
    first, second = recorded.received
    assert first.artifacts == second.artifacts
    assert first.manifest()["prompt_sha256"] != second.manifest()["prompt_sha256"]
    rows = {row["id"]: row for row in replay["criteria"]}
    assert rows["reasoning"]["status"] == "undecidable"
    assert rows["reasoning"]["reason"] == "stale_recording"
    assert not rows["reasoning"]["artifact_evidence"]
    if case == "diligence":
        assert first.criterion == second.criterion
        assert first.materials["contracts.csv"] == second.materials["contracts.csv"]
        assert first.materials["notes.md"] != second.materials["notes.md"]
        assert rows["numbers"]["status"] == "unmet"
        assert replay["critical_failures"] == ["numbers"]
        assert replay["outcome"] == "valid_fail"
    else:
        assert first.materials == second.materials
        assert first.criterion["claim_quote"] != second.criterion["claim_quote"]
        assert second.criterion == {
            **first.criterion,
            "claim_quote": second.criterion["claim_quote"],
        }
        assert rows["numbers"]["status"] == "met"
        assert not replay["critical_failures"]
        assert replay["outcome"] == "undecidable"
