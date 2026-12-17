"""Project-level consent, retention and selective disclosure through the actual CLI."""

import io
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import pytest

from practice2bench.cli import dispatch, main
from practice2bench.discovery.models import WorkList, private_file, project_id
from practice2bench.discovery.sources import timeline as event_timeline
from practice2bench.episode.models import Episode
from practice2bench.taskpack.storage import load_json

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "examples/travel-expense/trace"


def work(project, *args):
    return dispatch(["work", *map(str, args), "--project", str(project)], as_json=True)


def confirm(project, *args):
    view = work(project, *args, "--plan")
    assert view["stage"] == "plan"
    return work(project, *args, "--digest", view["digest"])


def ledger(project):
    return private_file(project_id(project.resolve()))


@pytest.mark.parametrize(
    "adapter,name",
    [
        ("codex", "session.jsonl"),
        ("claude-code", "claude-code/session.jsonl"),
        ("opencode", "opencode/session.json"),
        ("antigravity", "antigravity/transcript_full.jsonl"),
    ],
)
def test_inventory_and_precise_output(tmp_path, adapter, name, monkeypatch):
    project = tmp_path / "客户 project"
    project.mkdir()
    source = tmp_path / "private title.trace"
    shutil.copyfile(FIXTURES / name, source)
    args = ("find", "--harness", adapter, "--file", source)
    with monkeypatch.context() as guard:
        original = Path.open

        def no_open(self, *a, **kw):
            assert self != source
            return original(self, *a, **kw)

        guard.setattr(Path, "open", no_open)
        assert work(project, *args)["stage"] == "plan"
        assert not ledger(project).exists()
        plan = confirm(project, *args)
        assert "private title" not in str(plan)
        assert str(tmp_path) not in str(plan)
        saved = work(project, "list")
        key = saved["entries"][0]["id"]
        assert saved["count"] == 1 and plan["entries"][0]["id"] == key
    assert work(tmp_path, "list")["count"] == 0
    with pytest.raises(ValueError, match="No matching"):
        work(tmp_path, "timeline", "--id", key)
    line = work(project, "timeline", "--id", key)
    digest = sha256(source.read_bytes()).hexdigest()
    assert line["source_sha256"] == digest
    assert "R03" not in str(line) and "private title" not in str(line)
    assert line["suggested_seqs"] and not any("text" in row for row in line["timeline"])
    matches = work(
        project,
        "timeline",
        "--id",
        key,
        "--contains",
        "r03",
        "--contains",
        "报销制度.MD",
        "--contains",
        "R03",
    )
    assert matches == {**line, "matched_seqs": [1, 3, 9, 10, 11]}
    # The invoice number only occurs in a tool result.
    hidden = work(project, "timeline", "--id", key, "--contains", "SYN007")
    assert hidden == {**line, "matched_seqs": []}
    show = ("show", "--id", key, "--source", digest, "--recipient", "test")
    request = (*show, "--seq", 12, "--seq", 10, "--seq", 12)
    preview = work(project, *request)
    assert "R03" not in str(preview) and "R05" not in str(preview)
    assert [x["seq"] for x in preview["items"]] == [10, 12]
    approved = preview["digest"]
    for bad in [
        (*show, "--seq", 10),
        (*request, "--preview-chars", 1),
        (*request, "--recipient", "other"),
    ]:
        with pytest.raises(ValueError, match="reviewed plan"):
            work(project, *bad, "--digest", approved)
    for invalid in [2, 4, 0, 100001]:
        with pytest.raises(ValueError, match="unsupported"):
            work(project, *request, "--seq", invalid)
    for invalid in [0, 241]:
        with pytest.raises(ValueError, match="240"):
            work(project, *request, "--preview-chars", invalid)
    result = work(project, *request, "--digest", approved)
    assert [it["seq"] for it in result["items"]] == [10, 12]
    visible = " ".join(item["text"] for item in result["items"])
    assert "R03" in visible and "R05" in visible
    assert "R08" not in visible and "2180" not in visible
    db = load_json(ledger(project))
    assert db["entries"][0]["receipts"][0]["digest"] == approved
    assert "R03" not in str(db)
    confirm(project, *args)
    assert work(project, "list")["entries"][0]["disclosures"] == 1

    exported = tmp_path / "episode.json"
    bridge = ("materialize", "--id", key, "--source", digest, "--out", exported)
    pinned = work(project, *bridge)
    assert not exported.exists()
    with pytest.raises(ValueError, match="reviewed plan"):
        work(
            project, *bridge, "--out", tmp_path / "other", "--digest", pinned["digest"]
        )
    confirm(project, *bridge)
    direct = tmp_path / "direct.json"
    dispatch(
        ["import", str(source), "--harness", adapter, "--out", str(direct)],
        as_json=True,
    )
    assert direct.read_bytes() == exported.read_bytes()
    assert pinned["episode_sha256"] == sha256(exported.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="new private"):
        work(project, *bridge)
    confirm(project, "forget", "--id", key)
    assert (
        work(project, "list")["count"] == 0 and source.is_file() and exported.is_file()
    )
    again = confirm(project, *args)
    assert again["entries"][0]["id"] == key
    with pytest.raises(ValueError, match="reviewed plan"):
        work(project, *request, "--digest", approved)


def test_review_handoff_and_independent_spot_check(tmp_path, monkeypatch):
    path = ROOT / "examples/discovery/session.jsonl"
    args = ("find", "--harness", "codex", "--file", path)
    key = confirm(tmp_path, *args)["entries"][0]["id"]
    timeline = work(tmp_path, "timeline", "--id", key)
    assert timeline["suggested_seqs"] == [1, 3, 5, 7, 9, 10]
    assert timeline["spot_check_seq"] not in timeline["suggested_seqs"]
    assert "摘要" not in str(timeline)
    assert "matched_seqs" not in timeline
    before = ledger(tmp_path).read_bytes()
    located = work(tmp_path, "timeline", "--id", key, "--contains", "上会")
    assert located == {**timeline, "matched_seqs": [1, 7]}
    assert "上会" not in str(located)
    assert ledger(tmp_path).read_bytes() == before
    choices = [arg for n in located["matched_seqs"] for arg in ("--seq", n)]
    read = ("show", "--id", key, "--recipient", "author", *choices)
    with monkeypatch.context() as guard:
        guard.setattr(
            "practice2bench.discovery.project.read_episode",
            lambda *_: pytest.fail("Do not open a source before a valid request."),
        )
        with pytest.raises(ValueError, match="digest"):
            work(tmp_path, *read)
        for blank in ("", "  ", "\t"):
            with pytest.raises(ValueError, match="nonblank"):
                work(
                    tmp_path,
                    "timeline",
                    "--id",
                    key,
                    "--contains",
                    "上会",
                    "--contains",
                    blank,
                )
    out = confirm(tmp_path, *read, "--source", timeline["source_sha256"])
    assert "管理层的初稿" in out["items"][0]["text"]
    assert "复算表" in out["items"][1]["text"] and "字号" not in str(out)


def test_contains_matches_only_visible_event_fields_as_casefolded_literals():
    records = [
        {"kind": "user_message", "text": "Visit Hauptstraße"},
        {"kind": "assistant_message", "text": "Draft [A]"},
        {"kind": "intervention", "text": "Recheck Straße and [A]"},
        {"kind": "file_effect", "path": "drafts/Straße.md", "op": "edit"},
        {"kind": "tool_call", "name": "Straße", "arguments": "[A]"},
        {"kind": "tool_result", "output": "Straße [A]"},
        {"kind": "raw", "record": {"preview": "Straße [A]"}},
    ]
    episode = Episode.model_validate(
        {
            "episode_id": "synthetic",
            "source": {"sha256": "a" * 64},
            "started_at": None,
            "events": [
                {"seq": i * 2, "ts": None, **row} for i, row in enumerate(records, 1)
            ],
        }
    )
    plain = event_timeline(episode)
    assert event_timeline(episode, contains=["STRASSE", "[a]"]) == {
        **plain,
        "matched_seqs": [2, 4, 6, 8],
    }
    assert event_timeline(episode, contains=[".*", "edit", "preview"]) == {
        **plain,
        "matched_seqs": [],
    }
    assert event_timeline(episode, contains=["drafts/strasse.MD"]) == {
        **plain,
        "matched_seqs": [8],
    }


def test_paging_keeps_one_bounded_proposal_and_a_spot_check(tmp_path):
    src = tmp_path / "long.jsonl"
    rows = (ROOT / "examples/discovery/session.jsonl").read_bytes().splitlines()
    src.write_bytes(b"\n".join(rows[:1] + rows[1:] * 12))
    key = confirm(tmp_path, "find", "--harness", "codex", "--file", src)["entries"][0][
        "id"
    ]
    page = work(tmp_path, "timeline", "--id", key)
    rest = work(tmp_path, "timeline", "--id", key, "--after", page["next_after"])
    assert [r["seq"] for r in page["timeline"] + rest["timeline"]] == list(
        range(1, 121)
    )
    assert rest["next_after"] is None and len(page["timeline"]) == 100
    assert page["suggested_seqs"] == rest["suggested_seqs"]
    assert len(page["suggested_seqs"]) <= 9
    assert page["spot_check_seq"] not in page["suggested_seqs"]
    assert page["spot_check_seq"] % 2
    search = ("timeline", "--id", key, "--contains", "上会")
    first = work(tmp_path, *search)
    second = work(tmp_path, *search, "--after", first["next_after"])
    assert first == {
        **page,
        "matched_seqs": [n for n in range(1, 101) if n % 10 in (1, 7)],
    }
    assert second == {**rest, "matched_seqs": [101, 107, 111, 117]}
    assert work(tmp_path, *search, "--after", 120)["matched_seqs"] == []


def test_note_and_summary_explicit_review(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    body = "Line one.\n第二段，‘别漏掉’。"
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(body.encode())))
    saved = work(tmp_path, "note", "--text", "-", "--harness", "codex")
    assert not saved["linked"] and "第二段" not in str(saved)
    key = saved["id"]
    show = ("show", "--recipient", "expert", "--id", key)
    assert body not in str(work(tmp_path, *show))
    assert confirm(tmp_path, *show)["items"][0]["text"] == body
    for args in [("--seq", 1), ("--preview-chars", 12), ("--summary",)]:
        with pytest.raises(ValueError):
            work(tmp_path, *show, *args)
    with pytest.raises(ValueError):
        work(tmp_path, "timeline", "--id", key)
    with pytest.raises(ValueError):
        work(tmp_path, "note", "--text", "  ")

    src = tmp_path / "discussion.jsonl"
    shutil.copyfile(FIXTURES / "session.jsonl", src)
    find = ("find", "--harness", "codex", "--file", src)
    k = confirm(tmp_path, *find)["entries"][0]["id"]
    digest = work(tmp_path, "timeline", "--id", k)["source_sha256"]
    trace = ("--id", k, "--source", digest)
    work(tmp_path, "describe", *trace, "--text", "Synthetic description.")
    request = ("show", *trace, "--summary", "--recipient", "expert")
    preview = work(tmp_path, *request)
    assert "Synthetic" not in str(preview) and "Synthetic" not in str(
        work(tmp_path, "list")
    )
    assert confirm(tmp_path, *request)["items"][0]["text"] == "Synthetic description."
    work(tmp_path, "describe", *trace, "--text", "An update.")
    with pytest.raises(ValueError, match="reviewed plan"):
        work(tmp_path, *request, "--digest", preview["digest"])
    src.write_bytes(src.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="changed"):
        work(tmp_path, *request)
    update = confirm(tmp_path, *find)
    assert update["replace"] == [k] and not update["entries"][0]["has_summary"]
    assert not work(tmp_path, "timeline", "--id", k)["summary_current"]
    stale = work(tmp_path, "forget", "--all")
    work(tmp_path, "note", "--text", "Just saved")
    with pytest.raises(ValueError, match="reviewed plan"):
        work(tmp_path, "forget", "--all", "--digest", stale["digest"])
    assert confirm(tmp_path, "forget", "--all")["count"] == 3
    assert load_json(ledger(tmp_path))["entries"] == []


def test_explicit_input_errors_and_concurrent_saves(tmp_path, capsys):
    assert dispatch(["work", "schema"], as_json=True) == WorkList.model_json_schema()
    assert WorkList.model_json_schema() == load_json(ROOT / "schemas/work-list.json")
    args = ["work", "find", "--project", str(tmp_path), "--harness", "opencode"]
    assert (
        main([*args, "--since", "2026-01-01", "--until", "2026-01-02", "--json"]) == 2
    )
    assert json.loads(capsys.readouterr().err)["kind"] == "capability_unavailable"
    private = tmp_path / "private name"
    private.write_text("secret body", "utf8")
    key = confirm(tmp_path, "find", "--harness", "opencode", "--file", private)[
        "entries"
    ][0]["id"]
    assert (
        main(["work", "timeline", "--project", str(tmp_path), "--id", key, "--json"])
        == 2
    )
    err = capsys.readouterr().err
    assert "secret body" not in err and "private name" not in err
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(
            pool.map(lambda i: work(tmp_path, "note", "--text", str(i)), range(6))
        )
    assert len({r["id"] for r in results}) == 6
    assert work(tmp_path, "list")["count"] == 7


def test_link_replacement_never_reveals_target(tmp_path):
    src = tmp_path / "first"
    shutil.copyfile(FIXTURES / "session.jsonl", src)
    key = confirm(tmp_path, "find", "--harness", "codex", "--file", src)["entries"][0][
        "id"
    ]
    src.unlink()
    try:
        target = tmp_path / "different"
        shutil.copyfile(FIXTURES / "session.jsonl", target)
        os.link(target, src)
    except OSError:
        pytest.skip("Hardlinks unavailable on this filesystem")
    try:
        with pytest.raises(ValueError):
            work(tmp_path, "timeline", "--id", key)
    finally:
        src.unlink()
