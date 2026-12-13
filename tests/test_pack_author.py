import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from practice2bench.taskpack.author import author_context, reveal
from practice2bench.taskpack.models import Task, criteria_schema
from practice2bench.taskpack.pack import (
    CRITERIA_FILE,
    TASK_FILE,
    init_pack,
    read_criteria,
    read_state,
    read_task,
    validate_pack,
)
from practice2bench.taskpack.storage import (
    digest,
    load_yaml,
    write_json,
    write_text,
    write_yaml,
)
from practice2bench.taskpack.transcript import audit_transcript


def test_git_keeps_frozen_crlf_material_bytes(tmp_path):
    source = source_at(tmp_path)
    material = source / "materials/policy.md"
    material.write_bytes(material.read_bytes().replace(b"\n", b"\r\n"))
    write_json(
        source / "materials/manifest.json",
        {"files": [{"path": "policy.md", "sha256": digest(material)}]},
    )
    pack = tmp_path / "pack"
    init_pack(source, pack, "line-endings", "sample")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitattributes").write_bytes(b"* text=auto eol=lf\n")
    path = "pack/environment/materials/policy.md"

    def oid(*args):
        return subprocess.check_output(
            ["git", "-C", str(tmp_path), "hash-object", *args, path]
        )

    assert oid("--no-filters") == oid("--path=" + path)


def source_at(root: Path, *, fidelity="full", attested=True):
    source = root / "slice"
    write_text(source / "materials/policy.md", "住宿以城市限额为准。\n")
    write_json(
        source / "materials/manifest.json",
        {
            "files": [
                {"path": "policy.md", "sha256": digest(source / "materials/policy.md")}
            ]
        },
    )
    write_text(source / "failed_output/output.md", "全额报销。\n")
    write_text(
        source / "final_candidate/review.md", "expert-only-marker. 改为限额报销。\n"
    )
    write_yaml(
        source / "slice.yaml",
        {
            "episode_sha256": "a" * 64,
            "t0": 4,
            "t1": 7,
            "context": [{"seq": 2, "kind": "user_message", "text": "审核报销。"}],
            "episode_excerpt": [
                {"seq": 5, "kind": "assistant_message", "text": "核对一下。"}
            ],
            "fidelity": fidelity,
            "answerable_attested": attested,
            "test_point": "full_delivery",
            "created_at": "2020-12-01T09:00:00+08:00",
        },
    )
    return source


def criterion():
    return {
        "id": "cap",
        "version": 1,
        "statement": "Apply the city cap.",
        "basis": "hard_constraint",
        "method": "judged",
        "check": None,
        "weight": 2,
        "clarifiable": False,
        "validated": False,
        "source_anchor": {"file": "policy.md", "quote": "城市限额"},
        "defect_anchor": {"file": "output.md", "quote": "全额报销"},
    }


def initialized(root, *, fidelity="full", attested=True):
    source = source_at(root, fidelity=fidelity, attested=attested)
    pack = root / "draft"
    init_pack(source, pack, "city", "travel")
    metadata = load_yaml(pack / TASK_FILE)
    metadata["difficulty_source"] = "domain_judgment"
    write_yaml(pack / TASK_FILE, metadata)
    write_yaml(pack / CRITERIA_FILE, [criterion()])
    return pack


def audited(pack):
    log = pack.parent / "blind.txt"
    write_text(log, "Synthetic interview. Reimbursement is limited by the city policy.")
    audit_transcript(pack, log)


def test_portable_layout_schema_and_elapsed_time(tmp_path):
    pack = initialized(tmp_path)
    first = validate_pack(pack)
    second = validate_pack(pack)
    assert first == second == validate_pack(pack, persist=False)
    assert first["scoring_eligible"] and first["work_seconds"] > 0
    assert read_task(pack).first_validated_at
    assert (pack / "instruction.md").read_text(encoding="utf-8").strip() == "审核报销。"
    assert "p2b verify" in (pack / "tests/test.sh").read_text()
    assert tomllib.loads((pack / "task.toml").read_text())["schema_version"] == "1.4"
    schemas = Path(__file__).resolve().parents[1] / "schemas"
    assert json.loads((schemas / "task.json").read_text()) == Task.model_json_schema()
    assert (
        json.loads((schemas / "criteria.json").read_text())
        == criteria_schema.json_schema()
    )


@pytest.mark.parametrize(
    "fidelity,attested,difficulty",
    [
        ("partial", True, "domain_judgment"),
        ("full", False, "domain_judgment"),
        ("full", True, "ambiguity"),
        ("full", True, "trap"),
        ("full", True, "missing_material"),
    ],
)
def test_ineligible_task_cannot_be_manually_scored(
    tmp_path, fidelity, attested, difficulty
):
    pack = initialized(tmp_path, fidelity=fidelity, attested=attested)
    task = load_yaml(pack / TASK_FILE)
    task.update(difficulty_source=difficulty, scoring_eligible=True)
    write_yaml(pack / TASK_FILE, task)
    assert validate_pack(pack)["scoring_eligible"] is False
    assert read_task(pack).scoring_eligible is False
    task = load_yaml(pack / TASK_FILE)
    task["scoring_eligible"] = True
    write_yaml(pack / TASK_FILE, task)
    with pytest.raises(ValueError, match="unfrozen"):
        validate_pack(pack, persist=False)


@pytest.mark.parametrize(
    "field,change,error",
    [
        ("statement", None, "statement"),
        (
            "source_anchor",
            {"file": "policy.md", "quote": "unknown"},
            "cap: source_anchor",
        ),
        (
            "defect_anchor",
            {"file": "output.md", "quote": "unknown"},
            "cap: defect_anchor",
        ),
        (
            "source_anchor",
            {"file": "../policy.md", "quote": "x"},
            "cap: invalid source_anchor",
        ),
        (
            "defect_anchor",
            {"file": "C:\\outside", "quote": "x"},
            "cap: invalid defect_anchor",
        ),
        ("version", 0, "version"),
        ("method", "deterministic", "requires a check"),
    ],
)
def test_validation_failures_never_start_the_clock(tmp_path, field, change, error):
    pack = initialized(tmp_path)
    record = criterion()
    if change is None:
        del record[field]
    else:
        record[field] = change
    write_yaml(pack / CRITERIA_FILE, [record])
    with pytest.raises(ValueError, match=error):
        validate_pack(pack)
    assert read_state(pack)["first_validated_at"] is None


def test_versions_survive_retries_and_deletions(tmp_path):
    pack = initialized(tmp_path)
    first = validate_pack(pack)
    old = read_criteria(pack)[0].model_dump()
    changed = {**old, "weight": -2}
    write_yaml(pack / CRITERIA_FILE, [changed])
    with pytest.raises(ValueError, match="increment criterion version"):
        validate_pack(pack)
    write_yaml(pack / CRITERIA_FILE, [{**changed, "id": "different"}])
    validate_pack(pack)
    write_yaml(pack / CRITERIA_FILE, [changed])
    with pytest.raises(ValueError, match="increment criterion version"):
        validate_pack(pack)
    changed["version"] += 1
    write_yaml(pack / CRITERIA_FILE, [changed])
    with pytest.raises(ValueError, match="unfrozen"):
        validate_pack(pack, persist=False)
    second = validate_pack(pack)
    assert second["first_validated_at"] == first["first_validated_at"]
    assert second["revision_sha256"] != first["revision_sha256"]


def test_blind_plan_reveal_and_automatic_audit(tmp_path):
    pack = initialized(tmp_path)
    before = author_context(pack)
    plan = author_context(pack, plan=True)
    assert before["plan"] == plan
    assert "expert-only-marker" not in json.dumps(before)
    assert "final_candidate" not in json.dumps(plan)
    assert before["episode_excerpt"][0]["seq"] == 5
    assert "全额报销" in before["failed_output"][0]["text"]
    for file in pack.rglob("*"):
        if file.is_file():
            assert b"expert-only-marker" not in file.read_bytes()
    audited(pack)
    first = reveal(pack)
    assert reveal(pack) == first
    after = author_context(pack)
    assert "expert-only-marker" in after["final_candidate"][0]["text"]
    assert "expert-only-marker" not in json.dumps(after["plan"])
    assert after["plan"] == author_context(pack, plan=True)
    assert first["candidate_files"] == 1
    validate_pack(pack)
    assert not read_criteria(pack)[0].drafted_after_reveal
    late = {**criterion(), "id": "new-rule"}
    write_yaml(pack / CRITERIA_FILE, [criterion(), late])
    with pytest.raises(ValueError, match="new-rule: set basis_available_at_t0"):
        validate_pack(pack)
    late["basis_available_at_t0"] = "yes"
    revised = {
        **criterion(),
        "version": 2,
        "weight": 3,
        "basis_available_at_t0": "unknown",
    }
    write_yaml(pack / CRITERIA_FILE, [revised, late])
    validate_pack(pack)
    assert [item.drafted_after_reveal for item in read_criteria(pack)] == [True, True]


def test_changed_candidate_cannot_be_revealed(tmp_path):
    pack = initialized(tmp_path)
    audited(pack)
    write_text(tmp_path / "slice/final_candidate/review.md", "later candidate")
    with pytest.raises(ValueError, match="differs from the slice"):
        reveal(pack)
    assert read_state(pack)["revealed_at"] is None
    assert not list((pack / "p2b/samples/should_pass").iterdir())


def test_corrected_passing_sample_is_independent_from_original_candidate(tmp_path):
    pack = initialized(tmp_path)
    audited(pack)
    reveal(pack)
    write_text(
        pack / "p2b/samples/should_pass/review.md", "A correction made by the expert."
    )
    write_text(pack / "p2b/samples/should_pass/added.txt", "Additional explanation.")
    # The authoritative archive travels with the pack and survives removal of the slice.
    shutil.rmtree(tmp_path / "slice")
    context = author_context(pack)
    assert [item["file"] for item in context["final_candidate"]] == [
        "solution/candidate/review.md"
    ]
    assert "expert-only-marker" in context["final_candidate"][0]["text"]
    assert "A correction made" not in json.dumps(context)
    assert "added.txt" not in json.dumps(context["plan"])


def test_legacy_revealed_pack_checks_candidate_hash_before_disclosure(tmp_path):
    pack = initialized(tmp_path)
    audited(pack)
    reveal(pack)
    shutil.rmtree(pack / "solution/candidate")
    assert "expert-only-marker" in author_context(pack)["final_candidate"][0]["text"]
    write_text(pack / "p2b/samples/should_pass/review.md", "An edited passing sample.")
    with pytest.raises(ValueError, match="Original candidate"):
        author_context(pack)
    with pytest.raises(ValueError, match="Original candidate"):
        author_context(pack, plan=True)


def test_candidate_copies_and_modified_materials_rejected(tmp_path):
    pack = initialized(tmp_path)
    bad = pack / "p2b/checks/hidden.txt"
    shutil.copyfile(tmp_path / "slice/final_candidate/review.md", bad)
    with pytest.raises(ValueError, match="Candidate file outside"):
        validate_pack(pack)
    bad.unlink()
    write_text(pack / "environment/materials/policy.md", "altered")
    with pytest.raises(ValueError, match="Material snapshot changed"):
        validate_pack(pack)


def test_relocated_pack_can_reveal_without_private_reference(tmp_path):
    original = initialized(tmp_path)
    pack = tmp_path / "moved"
    audited(original)
    original.rename(pack)
    with pytest.raises(ValueError, match="--slice"):
        reveal(pack)
    assert reveal(pack, tmp_path / "slice")["candidate_files"] == 1
    validate_pack(pack)
    shutil.rmtree(tmp_path / "slice")
    assert validate_pack(pack, persist=False)["scoring_eligible"] is True


def test_failed_snapshot_does_not_publish_partial_task(tmp_path):
    source = source_at(tmp_path)
    write_text(source / "materials/policy.md", "changed after snapshot")
    with pytest.raises(ValueError, match="changed since slicing"):
        init_pack(source, tmp_path / "pack", "city", "travel")
    assert not (tmp_path / "pack").exists()
    assert not (tmp_path / ".pack.local.source.json").exists()


@pytest.mark.parametrize(
    "filename",
    [
        "p2b/episode-excerpt.json",
        "p2b/failed_output/output.md",
        "p2b/failed_output/extra.md",
        "instruction.md",
    ],
)
def test_edited_blind_context_fails_closed(tmp_path, filename):
    pack = initialized(tmp_path)
    # The marker is pasted inside other text, not copied as a duplicate file.
    write_text(pack / filename, "Other text with expert-only-marker pasted here.")
    with pytest.raises(ValueError, match="(input changed|unopened candidate)"):
        author_context(pack)
    with pytest.raises(ValueError):
        author_context(pack, plan=True)


def test_candidate_facts_already_in_t0_are_available(tmp_path):
    source = source_at(tmp_path)
    write_text(
        source / "final_candidate/review.md",
        "The expense policy contains policy-cap-100.\nNew answer here.",
    )
    source_context = load_yaml(source / "slice.yaml")
    source_context["context"][0]["text"] += " policy-cap-100"
    write_yaml(source / "slice.yaml", source_context)
    pack = tmp_path / "task"
    init_pack(source, pack, "city", "travel")
    write_text(pack / "instruction.md", "Please apply policy-cap-100 to this claim.")
    assert "policy-cap-100" in author_context(pack)["instruction"]


def test_whole_candidate_pasted_into_source_blocks_initialization(tmp_path):
    source = source_at(tmp_path)
    candidate = (
        (source / "final_candidate/review.md").read_text(encoding="utf-8").strip()
    )
    write_text(source / "failed_output/output.md", f"Before\n{candidate}\nAfter")
    with pytest.raises(ValueError, match="Complete candidate"):
        init_pack(source, tmp_path / "pack", "city", "travel")


def test_check_helper_is_part_of_frozen_revision(tmp_path):
    pack = initialized(tmp_path)
    record = {**criterion(), "method": "deterministic", "check": "rule.py:check"}
    write_yaml(pack / CRITERIA_FILE, [record])
    write_text(pack / "p2b/checks/rule.py", "from helper import check\n")
    write_text(pack / "p2b/checks/helper.py", "def check(a, b): return True\n")
    first = validate_pack(pack)
    write_text(pack / "p2b/checks/helper.py", "def check(a, b): return False\n")
    with pytest.raises(ValueError, match="unfrozen"):
        validate_pack(pack, persist=False)
    assert validate_pack(pack)["revision_sha256"] != first["revision_sha256"]


def test_complete_material_disclosure_in_fresh_session(tmp_path):
    pack = initialized(tmp_path)
    plan = author_context(pack, plan=True, include_materials=True)
    payload = author_context(pack, include_materials=True)
    assert payload["plan"] == plan
    material = payload["materials_index"][0]
    assert material["text"] == "住宿以城市限额为准。\n"
    item = next(i for i in plan["items"] if i["file"] == material["file"])
    assert item["scope"] == "complete" and item["file_bytes"] == len(
        material["text"].encode()
    )
    assert "final_candidate" not in payload
    assert "text" not in author_context(pack)["materials_index"][0]
    write_text(pack / material["file"], "changed material")
    with pytest.raises(ValueError, match="Material changed"):
        author_context(pack, include_materials=True)


def test_transcript_audit_persists_pass_and_failure_without_content(tmp_path):
    pack = initialized(tmp_path)
    path = tmp_path / "private.txt"
    body = json.dumps(author_context(pack, include_materials=True))
    write_text(path, body)
    result = audit_transcript(pack, path)
    assert result["status"] == "clean" and result["transcript_sha256"] == digest(path)
    write_text(path, body + "\nSomeone pasted expert-only-marker here.")
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit_transcript(pack, path)
    audits = read_state(pack)["transcript_audits"]
    assert [r["status"] for r in audits] == ["clean", "contaminated"]
    assert audits[-1]["matched_fragments"] >= 1
    assert "expert-only-marker" not in json.dumps(audits)
    assert "private.txt" not in json.dumps(audits)


def test_timestamped_jsonl_scans_nested_payload_and_ignores_after_reveal(tmp_path):
    pack = initialized(tmp_path)
    audited(pack)
    stamp = reveal(pack)["revealed_at"]
    path = tmp_path / "transcript.jsonl"

    def record(timestamp):
        payload = {"content": [{"text": "first\nexpert-only-marker\nlast"}]}
        return json.dumps(
            {"timestamp": timestamp, "payload": {"arguments": json.dumps(payload)}}
        )

    write_text(path, '{"payload":{"text":"ordinary reply"}}\n' + record(stamp))
    result = audit_transcript(pack, path)
    assert result["ignored_after_reveal"] == 1 and result["undated_records"] == 1
    write_text(path, record("2020-01-01T00:00:00Z"))
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit_transcript(pack, path)
    write_text(path, record("unknown"))
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit_transcript(pack, path)


@pytest.mark.parametrize("body", ["", "garbled", "[]"])
def test_audit_rejects_unreadable_session(tmp_path, body):
    pack = initialized(tmp_path)
    path = tmp_path / "transcript.jsonl"
    write_text(path, body)
    with pytest.raises(ValueError):
        audit_transcript(pack, path)


def test_every_source_must_commit_current_blind_criteria_and_private_session_ids(
    tmp_path,
):
    from practice2bench.taskpack.commitment import BlindReceipt
    from practice2bench.taskpack.storage import fingerprint, load_json

    pack = initialized(tmp_path)
    log = tmp_path / "session.txt"
    write_text(log, "A synthetic interview reviewed the reimbursement cap.")
    with pytest.raises(ValueError, match="Audit"):
        reveal(pack)
    with pytest.raises(ValueError, match="separate session"):
        audit_transcript(pack, log, session_id="same", author_session_id="same")
    result = audit_transcript(
        pack, log, session_id="private-b-123", author_session_id="private-a-456"
    )
    path = pack / "p2b/pre-reveal.json"
    pre = load_json(path)
    assert result["pre_reveal_sha256"] == fingerprint(pre)
    assert pre["criteria"] and pre["session_sha256"] != pre["author_session_sha256"]
    assert "private-b-123" not in json.dumps([pre, result, read_state(pack)])
    assert BlindReceipt.model_json_schema() == load_json(
        Path(__file__).parents[1] / "schemas/pre-reveal.json"
    )
    write_yaml(pack / CRITERIA_FILE, [{**criterion(), "weight": 7}])
    with pytest.raises(ValueError, match="evidence changed"):
        reveal(pack)
    assert not (pack / "solution/candidate").exists()
    audit_transcript(pack, log)
    write_text(pack / "p2b/interview.md", "Revised notes")
    with pytest.raises(ValueError, match="evidence changed"):
        reveal(pack)
    audit_transcript(pack, log)
    reveal(pack)
    validate_pack(pack)
    write_json(path, pre)
    with pytest.raises(ValueError, match="Pre-reveal receipt"):
        validate_pack(pack, persist=False)
