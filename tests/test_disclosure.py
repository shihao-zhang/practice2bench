"""Exercise first-answer provenance independently of final-answer contamination."""

import json
import shutil
from pathlib import Path

import pytest

from practice2bench.cli import dispatch, main
from practice2bench.taskpack.author import INTERVIEW_PROMPT
from practice2bench.taskpack.disclosure import Disclosure, disclosure_summary
from practice2bench.taskpack.pack import STATE_FILE, read_state
from practice2bench.taskpack.storage import load_json, load_yaml, write_json, write_yaml

ROOT = Path(__file__).parents[1]
EX = ROOT / "examples/repair-handoff"
HINT = "我建议把下季度全部资源投到补证"
NOTE = "未经披露的替代推演草稿"
FIRST = "我先按交付当时能看到的证据作决定。"
RULE = "只有“复验通过”计入本班完成量。"


def cli(*args):
    return dispatch(list(map(str, args)), as_json=True)


def prepare(root, candidate=False):
    work, task = root / "work", root / "task"
    extra = ("--final", EX / "answers/should_pass") if candidate else ()
    result = cli(
        "author",
        "prepare",
        EX / "brief.yaml",
        "--materials",
        EX / "materials",
        "--out",
        work,
        *extra,
    )
    cli(
        "author",
        "confirm",
        work,
        "--out",
        task,
        "--digest",
        result["digest"],
        "--note",
        "Synthetic confirmation",
    )
    shutil.copyfile(EX / "criteria.yaml", task / "p2b/criteria.yaml")
    shutil.copyfile(EX / "checks/status.py", task / "p2b/checks/status.py")
    shutil.copyfile(EX / "interview.txt", task / "p2b/interview.md")
    return task


def record(root, *, initial=FIRST, **fields):
    file = root / "before.local.json"
    write_json(file, {"entries": [], "initial_answer": initial, **fields})
    return file


def audit(task, log, file, *args):
    return cli("author", "audit-transcript", task, log, "--disclosure", file, *args)


def handoff(task, audience):
    out = task.parent / audience
    args = ("pack", "export", task, "--draft", "--audience", audience, "--out", out)
    plan = cli(*args, "--plan")
    cli(*args, "--digest", plan["manifest_sha256"])
    return out


def test_schema_and_private_legacy_output(tmp_path):
    assert (
        cli("author", "guide", "--schema", "disclosure")
        == Disclosure.model_json_schema()
    )
    assert Disclosure.model_json_schema() == load_json(ROOT / "schemas/disclosure.json")
    task = prepare(tmp_path)
    log = EX / "interview.txt"
    result = cli("author", "audit-transcript", task, log)
    assert "disclosure" not in result
    assert "disclosure_sha256" not in load_json(task / "p2b/pre-reveal.json")
    cli("author", "reveal", task)
    cli("pack", "validate", task)
    assert "disclosure" not in cli("pack", "preflight", task)
    assert disclosure_summary(read_state(task)) is None
    with pytest.raises(ValueError, match="before reveal"):
        audit(task, log, record(tmp_path))


@pytest.mark.parametrize("candidate", [True, False])
def test_discovery_echo_survives_reveal_and_stays_out_of_the_work(tmp_path, candidate):
    task = prepare(tmp_path, candidate)
    initial = "我的初判是，" + HINT + "。"
    file = record(
        tmp_path,
        initial=initial,
        entries=[
            {"source": "assistant_shown", "text": HINT},
            {"source": "private_note", "text": NOTE},
            {"source": "assistant_shown", "text": RULE},
        ],
        criterion_sources={"status": "first_answer", "handoff": "followup"},
    )
    log = tmp_path / "session.txt"
    log.write_text(f"专家答，{initial}\n{RULE}\n", encoding="utf8")
    result = audit(task, log, file)
    assert result["status"] == ("clean" if candidate else "no_comparable_fragments")
    assert result["disclosure"] == {
        "status": "discovery_echo",
        "prior_exposure": "unknown",
        "criterion_sources": {"status": "first_answer", "handoff": "followup"},
        "initial_answer_recorded": True,
        "initial_answer_basis": "labeled_text",
        "skipped_handoff": False,
        "initial_answer_echo": True,
        "compared_fragments": 2,
        "shown_matches": 1,
        "private_matches": 0,
    }
    receipt = load_json(task / "p2b/pre-reveal.json")
    assert receipt["disclosure_sha256"]
    context = cli("author", "context", task, "--interview", "--include-materials")
    assert "disclosure" not in context
    packed = json.dumps(
        [receipt, read_state(task), context, result], ensure_ascii=False
    )
    for private in (HINT, NOTE, initial, file.name, log.name):
        assert private not in packed
    cli("author", "reveal", task)
    cli("pack", "validate", task)
    cli("author", "audit-transcript", task, EX / "interview.txt")
    pf = cli("pack", "preflight", task)
    assert "disclosure:discovery_echo" in pf["warnings"]
    assert pf["disclosure"] == result["disclosure"]
    path = tmp_path / "review.html"
    cli("pack", "preflight", task, "--html", path)
    page = path.read_text(encoding="utf-8")
    assert HINT not in page and NOTE not in page
    assert "第一答重现了先前提示" in page and "首次提出 · 专家第一答" in page
    assert "首次提出 · 后续追问" in page
    if candidate:
        assert "未检出候选终稿的独有片段" in page
    else:
        assert "没有可供比对的终稿片段" in page
    solver = handoff(task, "solver")
    reviewer = handoff(task, "reviewer")
    assert load_json(reviewer / "evidence.json")["disclosure"] == result["disclosure"]
    for folder in (solver, reviewer):
        data = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())
        for private in (HINT, NOTE, file.name, result["initial_answer_sha256"]):
            assert private.encode() not in data
        if folder == solver:
            assert b"disclosure" not in data


def test_private_note_without_a_first_answer_cannot_be_its_own_evidence(tmp_path):
    task = prepare(tmp_path, candidate=False)
    log = tmp_path / "session.jsonl"
    log.write_text(json.dumps({"role": "assistant", "content": NOTE}), encoding="utf-8")
    fields = {"entries": [{"source": "private_note", "text": NOTE}]}
    with pytest.raises(ValueError, match="initial_answer"):
        audit(task, log, record(tmp_path, initial=NOTE, **fields))
    file = record(tmp_path, **fields)
    write_json(file, fields)
    with pytest.raises(ValueError, match="Invalid private disclosure"):
        audit(task, log, file)
    assert not (task / "p2b/pre-reveal.json").exists()


def test_without_candidate_reaudit_cannot_weaken_role_or_drop_a_prompt(tmp_path):
    task = prepare(tmp_path, candidate=False)
    log = tmp_path / "session.jsonl"
    messages = [
        {"role": "user", "content": FIRST},
        {"role": "assistant", "content": HINT},
    ]
    log.write_text("\n".join(map(json.dumps, messages)), encoding="utf-8")
    entries = [
        {"source": "private_note", "text": FIRST},
        {"source": "assistant_shown", "text": HINT},
    ]
    result = audit(task, log, record(tmp_path, entries=entries))
    assert result["status"] == "no_comparable_fragments"
    info = result["disclosure"]
    assert (
        info["status"] == "discovery_echo"
        and info["private_matches"] == info["shown_matches"] == 1
    )
    plain = tmp_path / "roles.txt"
    plain.write_text(f"专家答，{FIRST}\n助手问，{HINT}", encoding="utf-8")
    with pytest.raises(ValueError, match="original first-answer"):
        audit(task, plain, record(tmp_path, entries=entries))
    log.write_text(json.dumps(messages[0]), encoding="utf-8")
    with pytest.raises(ValueError, match="lost an earlier"):
        audit(task, log, record(tmp_path, entries=entries))
    log.write_text("\n".join(map(json.dumps, messages)), encoding="utf-8")
    entries.append({"source": "assistant_shown", "text": FIRST})
    after = audit(task, log, record(tmp_path, entries=entries))["disclosure"]
    assert after["shown_matches"] == 2 and after["private_matches"] == 0
    assert after["status"] == "discovery_echo" and after["initial_answer_echo"]
    cli("author", "reveal", task)
    cli("pack", "validate", task)
    assert cli("pack", "preflight", task)["disclosure"] == after


def test_already_expressed_and_private_phrases_are_distinct(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.jsonl"
    nested = {"payload": {"args": json.dumps({"text": FIRST + NOTE + RULE})}}
    log.write_text(
        json.dumps(nested) + "\n" + json.dumps({"role": "user", "content": FIRST}),
        encoding="utf8",
    )
    entries = [
        {"source": "expert", "text": FIRST},
        {"source": "assistant_shown", "text": FIRST},
        {"source": "assistant_shown", "text": RULE},
        {"source": "private_note", "text": NOTE},
    ]
    file = record(
        tmp_path, entries=entries, criterion_sources={"status": "expert_earlier"}
    )
    info = audit(task, log, file)["disclosure"]
    assert info["status"] == "private_overlap"
    assert info["shown_matches"] == 0 and not info["initial_answer_echo"]
    assert info["private_matches"] == info["compared_fragments"] == 1
    assert info["initial_answer_basis"] == "user_message"
    assert info["criterion_sources"] == {
        "status": "expert_earlier",
        "handoff": "unknown",
    }


def test_a_prompt_is_not_erased_by_a_later_expert_reply(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.txt"
    log.write_text("Expert: " + FIRST, encoding="utf8")
    file = record(
        tmp_path,
        entries=[
            {"source": "assistant_shown", "text": FIRST},
            {"source": "expert", "text": FIRST},
            {"source": "private_note", "text": FIRST},
        ],
        criterion_sources={"status": "assistant_prompt"},
    )
    summary = audit(task, log, file)["disclosure"]
    assert summary["initial_answer_echo"] and summary["shown_matches"] == 1
    assert summary["private_matches"] == 0


def test_a_prompt_across_message_blocks_still_counts_as_an_echo(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.jsonl"
    parts = [{"type": "text", "text": text} for text in (FIRST, HINT)]
    log.write_text(json.dumps({"role": "user", "content": parts}), encoding="utf8")
    file = record(
        tmp_path,
        initial=FIRST + "\n" + HINT,
        entries=[{"source": "assistant_shown", "text": FIRST + " " + HINT}],
    )
    summary = audit(task, log, file)["disclosure"]
    assert summary["status"] == "discovery_echo"
    assert summary["initial_answer_echo"] and summary["shown_matches"] == 1


def test_restored_criterion_cannot_discard_its_first_source(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.txt"
    log.write_text(FIRST, encoding="utf8")
    file = record(tmp_path, criterion_sources={"status": "first_answer"})
    audit(task, log, file)
    criteria = task / "p2b/criteria.yaml"
    old = load_yaml(criteria)
    write_yaml(criteria, [c for c in old if c["id"] != "status"])
    audit(task, log, record(tmp_path))
    write_yaml(criteria, old)
    with pytest.raises(ValueError, match="recorded source"):
        audit(task, log, record(tmp_path, criterion_sources={"status": "followup"}))


def test_native_user_answer_and_later_echo(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.local.json"

    def reply(role, text):
        return {"type": role, "text": text}

    file = record(tmp_path, entries=[{"source": "assistant_shown", "text": HINT}])
    write_json(log, {"messages": [reply("assistant", FIRST)]})
    with pytest.raises(ValueError, match="initial_answer"):
        audit(task, log, file, "--harness", "opencode")
    write_json(log, {"messages": [reply("user", FIRST), reply("assistant", HINT)]})
    info = audit(task, log, file, "--harness", "opencode")["disclosure"]
    assert info["status"] == "discovery_echo"
    assert not info["initial_answer_echo"]
    assert info["initial_answer_basis"] == "user_message"


def test_jsonl_cannot_promote_a_tool_prompt_metadata_or_later_answer(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.jsonl"
    file = record(tmp_path)
    for wrong in (
        {"payload": {"args": json.dumps({"text": FIRST})}},
        {"role": "assistant", "content": FIRST},
        {"role": "assistant", "message": {"role": "user", "text": FIRST}},
        {"role": "user", "content": NOTE, "metadata": FIRST},
        {"role": "user", "content": [{"type": "tool_result", "text": FIRST}]},
        {"role": "user", "text": NOTE + FIRST},
    ):
        log.write_text(json.dumps(wrong), encoding="utf8")
        with pytest.raises(ValueError, match="initial_answer"):
            audit(task, log, file)
    rows = [
        {"role": "assistant", "content": "Your initial decision?"},
        {"type": "user", "message": {"content": [{"type": "text", "text": NOTE}]}},
        {"role": "assistant", "content": "What else?"},
        {"role": "user", "text": FIRST},
    ]
    log.write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
    with pytest.raises(ValueError, match="initial_answer"):
        audit(task, log, file)
    with pytest.raises(ValueError, match="handoff"):
        audit(task, log, record(tmp_path, first_user_is_handoff=True))
    info = audit(task, log, record(tmp_path, initial=NOTE))["disclosure"]
    assert info["initial_answer_basis"] == "user_message"
    assert not info["skipped_handoff"]


@pytest.mark.parametrize("declared", [False, True])
def test_opening_handoff_precedes_the_first_expert_reply(tmp_path, declared):
    task = prepare(tmp_path)
    log = tmp_path / "session.jsonl"
    handoff = NOTE if declared else json.dumps({"interview_prompt": INTERVIEW_PROMPT})
    rows = [
        {"role": "user", "content": handoff},
        {"role": "assistant", "text": "Your initial decision?"},
        {
            "payload": {
                "role": "user",
                "content": [{"type": "input_text", "text": FIRST}],
            }
        },
    ]
    log.write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
    with pytest.raises(ValueError, match="initial_answer"):
        audit(
            task, log, record(tmp_path, initial=handoff, first_user_is_handoff=declared)
        )
    info = audit(task, log, record(tmp_path, first_user_is_handoff=declared))[
        "disclosure"
    ]
    assert info["skipped_handoff"] and info["initial_answer_basis"] == "user_message"
    log = tmp_path / "unlabeled.txt"
    log.write_text(FIRST, encoding="utf8")
    with pytest.raises(ValueError, match="original first-answer"):
        audit(task, log, record(tmp_path))


@pytest.mark.parametrize("case", ["research", "diligence"])
def test_labeled_workshop_turns_preserve_order(tmp_path, case):
    task = prepare(tmp_path)
    text = load_json(ROOT / "examples" / case / "workshop.json")["interview"]
    log = tmp_path / "session.txt"
    log.write_text(text, encoding="utf8")
    replies = [s.split("，", 1)[-1] for s in text.splitlines()]
    for invalid in replies[0], replies[3]:
        with pytest.raises(ValueError, match="initial_answer"):
            audit(task, log, record(tmp_path, initial=invalid))
    info = audit(task, log, record(tmp_path, initial=replies[1]))["disclosure"]
    assert info["initial_answer_basis"] == "labeled_text"


def test_invalid_private_input_never_reaches_error_output(tmp_path, capsys):
    task = prepare(tmp_path)
    log = tmp_path / "log.txt"
    log.write_text(FIRST, encoding="utf8")
    file = record(tmp_path)
    for bad in (
        HINT,
        json.dumps({"initial_answer": HINT, "entries": [NOTE]}, ensure_ascii=False),
        json.dumps({"initial_answer": HINT, "entries": []}, ensure_ascii=False),
        json.dumps(
            {
                "initial_answer": FIRST,
                "entries": [],
                "criterion_sources": {"unknown_key": "first_answer"},
            }
        ),
    ):
        file.write_text(bad, encoding="utf8")
        assert (
            main(
                [
                    "author",
                    "audit-transcript",
                    str(task),
                    str(log),
                    "--disclosure",
                    str(file),
                    "--json",
                ]
            )
            == 2
        )
        output = capsys.readouterr()
        assert json.loads(output.err)["error"]
        for private in (HINT, NOTE, FIRST, file.name, "unknown_key"):
            assert private not in output.out + output.err
    assert not (task / "p2b/pre-reveal.json").exists()
    with pytest.raises(ValueError, match="outside"):
        audit(task, log, record(task))


def test_retry_requires_same_input_but_allows_additional_sources(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "session.txt"
    log.write_text(FIRST + "\n" + NOTE, encoding="utf8")
    entries = [{"source": "assistant_shown", "text": HINT}]
    first = record(tmp_path, entries=entries, prior_exposure="none")
    original = audit(task, log, first)
    assert original["disclosure"]["status"] == "no_echo_detected"
    assert original["disclosure"]["initial_answer_basis"] == "declared_excerpt"
    with pytest.raises(ValueError, match="--disclosure"):
        cli("author", "audit-transcript", task, log)
    with pytest.raises(ValueError, match="First answer"):
        audit(task, log, record(tmp_path, initial=NOTE, entries=entries))
    with pytest.raises(ValueError, match="original discovery"):
        audit(task, log, record(tmp_path, entries=[]))
    fields = {
        "entries": [*entries, {"source": "private_note", "text": NOTE}],
        "prior_exposure": "prompted",
        "criterion_sources": {"status": "assistant_prompt"},
    }
    second = record(tmp_path, **fields)
    updated = audit(task, log, second)
    assert updated["disclosure"]["status"] == "prompted"
    assert updated["pre_reveal_sha256"] != original["pre_reveal_sha256"]
    with pytest.raises(ValueError, match="previously reported"):
        audit(task, log, record(tmp_path, **{**fields, "prior_exposure": "unknown"}))
    with pytest.raises(ValueError, match="recorded source"):
        audit(task, log, record(tmp_path, **{**fields, "criterion_sources": {}}))
    second = record(tmp_path, **fields)
    log.write_text(FIRST, encoding="utf8")
    with pytest.raises(ValueError, match="lost an earlier"):
        audit(task, log, second)
    log.write_text(FIRST + "\n" + NOTE, encoding="utf8")
    old = load_yaml(task / "p2b/criteria.yaml")
    old[0]["weight"] += 1
    write_yaml(task / "p2b/criteria.yaml", old)
    with pytest.raises(ValueError, match="evidence changed"):
        cli("author", "reveal", task)
    audit(task, log, second)
    cli("author", "reveal", task)
    cli("pack", "validate", task)
    assert cli("pack", "preflight", task)["disclosure"] == updated["disclosure"]


@pytest.mark.parametrize("retry", [False, True])
def test_receipt_rollback_after_failed_audit_write(tmp_path, monkeypatch, retry):
    task = prepare(tmp_path)
    log = tmp_path / "session.txt"
    log.write_text(FIRST, encoding="utf8")
    receipt = task / "p2b/pre-reveal.json"
    if retry:
        audit(task, log, record(tmp_path))
    before = read_state(task)
    old = receipt.read_bytes() if retry else None
    file = record(tmp_path, prior_exposure="prompted")

    def fail_ledger(path, value):
        if path == task / STATE_FILE:
            raise OSError("Synthetic write failure")
        write_json(path, value)

    with monkeypatch.context() as patch:
        patch.setattr("practice2bench.taskpack.transcript.write_json", fail_ledger)
        with pytest.raises(OSError, match="Synthetic write failure"):
            audit(task, log, file)
    assert read_state(task) == before
    assert (receipt.read_bytes() if receipt.exists() else None) == old
    assert audit(task, log, file)["disclosure"]["status"] == "prompted"
    cli("author", "reveal", task)


def test_ledger_tampering_blocks_reveal_and_review(tmp_path):
    task = prepare(tmp_path)
    log = tmp_path / "log.txt"
    log.write_text(FIRST, encoding="utf8")
    file = record(tmp_path)
    audit(task, log, file)
    state = read_state(task)
    original = state["transcript_audits"][0].pop("disclosure")
    write_json(task / STATE_FILE, state)
    with pytest.raises(ValueError, match="disclosure"):
        cli("author", "reveal", task)
    with pytest.raises(ValueError, match="disclosure"):
        cli("author", "audit-transcript", task, log)
    state = load_json(task / STATE_FILE)
    state["transcript_audits"][0]["disclosure"] = original
    write_json(task / STATE_FILE, state)
    cli("author", "reveal", task)
    cli("pack", "validate", task)
    state = read_state(task)
    unbound = state.copy()
    del unbound["pre_reveal_sha256"]
    write_json(task / STATE_FILE, unbound)
    with pytest.raises(ValueError, match="receipt binding"):
        cli("pack", "preflight", task)
    state["transcript_audits"][0]["disclosure"]["criterion_sources"]["status"] = (
        "first_answer"
    )
    write_json(task / STATE_FILE, state)
    with pytest.raises(ValueError, match="Disclosure changed"):
        cli("pack", "preflight", task)


def test_final_answer_leak_blocks_even_with_a_private_record(tmp_path):
    task = prepare(tmp_path, candidate=True)
    log = tmp_path / "session.txt"
    candidate = (EX / "answers/should_pass/summary.md").read_text("utf8")
    log.write_text(FIRST + "\n" + candidate, encoding="utf8")
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit(task, log, record(tmp_path))
    with pytest.raises(ValueError, match="candidate_contamination"):
        cli("author", "reveal", task)


def test_speaker_label_cannot_mask_a_leaked_candidate_line(tmp_path):
    task = prepare(tmp_path, candidate=True)
    log = tmp_path / "session.txt"
    leaked = (EX / "answers/should_pass/summary.md").read_text("utf8").splitlines()[1]
    log.write_text(f"模拟专家答，{leaked}", encoding="utf8")
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit(task, log, record(tmp_path, initial=leaked))
    with pytest.raises(ValueError, match="candidate_contamination"):
        cli("author", "reveal", task)


def test_candidate_line_embedded_in_a_longer_sentence_requires_full_match(tmp_path):
    task = prepare(tmp_path, candidate=True)
    log = tmp_path / "session.txt"
    leaked = (EX / "answers/should_pass/summary.md").read_text("utf8").splitlines()[1]
    assert leaked not in json.dumps(read_state(task), ensure_ascii=False)
    assert "ticket,completed" in (task / "instruction.md").read_text("utf8")
    log.write_text("ticket,completed", encoding="utf8")
    assert cli("author", "audit-transcript", task, log)["status"] == "clean"
    log.write_text("小组意见是“" + leaked[:-1] + "？”请确认。", encoding="utf8")
    assert cli("author", "audit-transcript", task, log)["status"] == "clean"
    log.write_text("小组意见是“" + leaked + "”请确认。", encoding="utf8")
    with pytest.raises(ValueError, match="candidate_contamination"):
        cli("author", "audit-transcript", task, log)
    with pytest.raises(ValueError, match="candidate_contamination"):
        cli("author", "reveal", task)
