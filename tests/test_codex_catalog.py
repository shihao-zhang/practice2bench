"""The project picker must avoid opening unrelated Codex rollouts."""

import json
import os
import sqlite3
import stat
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from practice2bench.cli import dispatch
from practice2bench.harness.base import CapabilityUnavailable
from practice2bench.harness.codex import adapter, catalog

START = datetime(2026, 10, 20, tzinfo=UTC)
END = START + timedelta(days=1)
TIME_MS = int(START.timestamp()) * 1000
OWNER = {"creator_user_id": "synthetic-user", "creator_account_id": "synthetic-account"}


def add_thread(db, home, project, **overrides):
    thread_id = str(uuid4())
    path = (
        home / "sessions/2026/10/20" / f"rollout-2026-10-20T00-00-00-{thread_id}.jsonl"
    )
    data = dict(
        id=thread_id,
        rollout_path=str(path),
        created_at_ms=TIME_MS,
        updated_at_ms=TIME_MS,
        cwd=str(project),
        source="vscode",
        project_id="synthetic-project",
        preview="Synthetic user text",
        title="Synthetic title",
        archived=0,
        attached_thread_parent_id=None,
        thread_source="user",
        **OWNER,
    )
    data.update(overrides)
    db.execute(
        f"INSERT INTO threads ({','.join(data)}) VALUES ({','.join('?' for _ in data)})",
        tuple(data.values()),
    )
    return thread_id, path


def make_catalog(home, project):
    """Create only the public subset of the schema needed for an offline CLI test."""
    home.mkdir(parents=True)
    project.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.executescript(
            """
            CREATE TABLE threads (
                id TEXT PRIMARY KEY, rollout_path TEXT, created_at_ms INTEGER,
                updated_at_ms INTEGER, cwd TEXT, project_id TEXT, archived INTEGER,
                source TEXT, thread_source TEXT, attached_thread_parent_id TEXT,
                creator_user_id TEXT, creator_account_id TEXT, preview TEXT, title TEXT
            );
            CREATE TABLE thread_spawn_edges (child_thread_id TEXT PRIMARY KEY);
            """
        )
        current, _ = add_thread(db, home, project)
        selected, path = add_thread(db, home, project)
        db.commit()
    meta = {"id": selected, "cwd": str(project), "source": "vscode", **OWNER}
    records = [
        {"type": "session_meta", "payload": meta},
        {"type": "turn_context", "payload": {"cwd": str(project)}},
        {
            "type": "event_msg",
            "payload": {"type": "user_message", "message": "Review the renewal memo."},
        },
        {
            "type": "event_msg",
            "payload": {"type": "agent_message", "message": "Draft ready."},
        },
    ]
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in records), "utf-8")
    return current, path


@pytest.fixture
def example(tmp_path, monkeypatch):
    home, project = tmp_path / "profile", tmp_path / "project"
    current, path = make_catalog(home, project)
    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setenv("CODEX_THREAD_ID", current)
    monkeypatch.delenv("CODEX_SESSION_ID", raising=False)
    monkeypatch.delenv("CODEX_SQLITE_HOME", raising=False)
    return home, project, path


def test_only_eligible_thread_and_only_metadata(example, monkeypatch):
    home, project, path = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        add_thread(db, home, project.parent)
        add_thread(db, home, project / "nested")
        add_thread(db, home, project, archived=1)
        add_thread(db, home, project, project_id="unrelated")
        add_thread(db, home, project, project_id=None)
        add_thread(db, home, project, source="exec")
        add_thread(db, home, project, creator_user_id="another-user")
        add_thread(db, home, project, creator_account_id="another-account")
        add_thread(db, home, project, creator_account_id=None)
        add_thread(db, home, project, attached_thread_parent_id="another")
        add_thread(db, home, project, thread_source="subagent")
        root, _ = add_thread(db, home, project)
        monkeypatch.setenv("CODEX_SESSION_ID", root)
        child, _ = add_thread(db, home, project)
        db.execute("INSERT INTO thread_spawn_edges VALUES (?)", (child,))
        add_thread(db, home, project, updated_at_ms=TIME_MS + 86_400_000)
        db.commit()
    accessed = set()
    connect = sqlite3.connect

    def observe(*args, **kwargs):
        assert kwargs["uri"] and args[0].endswith("?mode=ro")
        handle = connect(*args, **kwargs)

        def audit(action, table, field, *_):
            if action == sqlite3.SQLITE_READ:
                accessed.add((table, field))
            return sqlite3.SQLITE_OK

        handle.set_authorizer(audit)
        return handle

    monkeypatch.setattr(sqlite3, "connect", observe)
    # No header read or existence check is needed for an index-only operation.
    path.unlink()
    with monkeypatch.context() as guard:

        def deny_rollouts(method):
            def checked(target, *args, **kwargs):
                assert not target.is_relative_to(home / "sessions")
                return method(target, *args, **kwargs)

            return checked

        for method in ("open", "stat", "lstat", "iterdir", "glob", "rglob"):
            guard.setattr(Path, method, deny_rollouts(getattr(Path, method)))
        (entry,) = adapter.list_threads(project, START, END)
    assert entry.path == path and entry.thread_id != adapter.current_thread_id()
    assert entry.created_at == entry.updated_at == START
    assert ("threads", "id") in accessed
    assert not {("threads", "preview"), ("threads", "title")} & accessed
    with pytest.raises(ValueError, match="outside scope"):
        adapter.check_source(path, project, entry.thread_id)


def test_time_and_order(example):
    home, project, path = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        _, newer = add_thread(
            db, home, project, source="cli", updated_at_ms=TIME_MS + 1
        )
        db.commit()
    shifted = START + timedelta(microseconds=1)
    assert [e.path for e in adapter.list_threads(project, START, END)] == [newer, path]
    assert [e.path for e in adapter.list_threads(project, START, shifted)] == [path]
    assert [e.path for e in adapter.list_threads(project, shifted, END)] == [newer]
    for since, until in [
        (END, START),
        (START, START),
        (START.replace(tzinfo=None), END),
    ]:
        with pytest.raises(ValueError, match="offsets"):
            adapter.list_threads(project, since, until)


@pytest.mark.parametrize(
    "source", ["cli", "vscode", {"custom": "atlas"}, {"custom": "chatgpt"}]
)
def test_interactive_sources_accept_old_and_current_session_ids(example, source):
    home, project, path = example
    stored = (
        source if isinstance(source, str) else json.dumps(source, separators=(",", ":"))
    )
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET source=?, thread_source=NULL", (stored,))
        db.commit()
    (entry,) = adapter.list_threads(project, START, END)
    header = json.loads(path.read_bytes().splitlines()[0])
    header["payload"]["source"] = source
    adapter.check_header(json.dumps(header).encode(), project, entry.thread_id)
    header["payload"]["session_id"] = entry.thread_id
    adapter.check_header(json.dumps(header).encode(), project, entry.thread_id)


def test_directory_case_follows_platform_but_owner_and_project_ids_are_exact(example):
    home, project, path = example
    alternative = project.with_name(project.name.upper())
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET cwd=?", (str(alternative),))
        add_thread(db, home, alternative, project_id="SYNTHETIC-PROJECT")
        add_thread(db, home, alternative, creator_user_id="SYNTHETIC-USER")
        add_thread(db, home, alternative, creator_account_id="SYNTHETIC-ACCOUNT")
        db.commit()
    if os.name == "nt" and alternative.exists() and alternative.samefile(project):
        (entry,) = adapter.list_threads(project, START, END)
        assert entry.path == path
        header = json.loads(path.read_bytes().splitlines()[0])
        header["payload"]["cwd"] = str(alternative)
        adapter.check_header(json.dumps(header).encode(), project, entry.thread_id)
    elif os.name != "nt":
        assert adapter.list_threads(project, START, END) == []
    else:
        with pytest.raises(CapabilityUnavailable):
            adapter.list_threads(project, START, END)


def test_recheck_selected_session_and_header(example):
    home, project, path = example
    (entry,) = adapter.list_threads(project, START, END)
    assert adapter.check_source(path, project, entry.thread_id) == entry
    data = path.read_bytes()
    adapter.check_header(data, project, entry.thread_id)
    with pytest.raises(ValueError, match="outside scope"):
        adapter.check_source(path.parent / "other", project, entry.thread_id)
    lines = [json.loads(x) for x in data.splitlines()]
    for key in (
        "creator_user_id",
        "creator_account_id",
        "id",
        "cwd",
        "parent_thread_id",
        "forked_from_id",
        "forked_from_ordinal_exclusive",
        "subagent_history_start_ordinal",
        "attached_thread",
        "history_base",
        "session_id",
        "source",
        "thread_source",
    ):
        replacement = {**lines[0]["payload"], key: "different"}
        altered = json.dumps({"type": "session_meta", "payload": replacement}).encode()
        with pytest.raises(ValueError, match="outside scope"):
            adapter.check_header(altered, project, entry.thread_id)
    for other in (
        data,
        b'{"type":"turn_context","payload":{"cwd":"/elsewhere"}}',
        b'{"type":"turn_context","payload":{}}',
        b'{"type":"turn_context","payload":null}',
    ):
        with pytest.raises(ValueError, match="outside scope"):
            adapter.check_header(data + other, project, entry.thread_id)
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET archived=1 WHERE id=?", (entry.thread_id,))
        db.commit()
    with pytest.raises(ValueError, match="outside scope"):
        adapter.check_source(path, project, entry.thread_id)


def test_missing_account_and_project_ambiguity(example, monkeypatch):
    home, project, _ = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        add_thread(db, home, project, project_id="different")
        db.execute(
            "UPDATE threads SET project_id=NULL WHERE id=?",
            (adapter.current_thread_id(),),
        )
        db.commit()
        with pytest.raises(CapabilityUnavailable, match="Multiple project"):
            adapter.list_threads(project, START, END)
        db.execute("UPDATE threads SET creator_user_id=NULL")
        db.commit()
        with pytest.raises(CapabilityUnavailable, match="Import a selected"):
            adapter.list_threads(project, START, END)
    monkeypatch.delenv("CODEX_THREAD_ID")
    assert adapter.current_thread_id() is None
    with pytest.raises(CapabilityUnavailable):
        adapter.list_threads(project, START, END)
    monkeypatch.setenv("CODEX_THREAD_ID", "invalid")
    assert adapter.current_thread_id() is None


def test_root_project_applies_only_for_same_directory_and_creator(example, monkeypatch):
    home, project, path = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        root, _ = add_thread(db, home, project)
        monkeypatch.setenv("CODEX_SESSION_ID", root)
        db.execute(
            "UPDATE threads SET project_id=NULL WHERE id=?",
            (adapter.current_thread_id(),),
        )
        add_thread(db, home, project, project_id="other-project")
        db.commit()
        (entry,) = adapter.list_threads(project, START, END)
        assert entry.path == path
        assert adapter.current_thread_id() != root
        for field, value in (
            ("creator_account_id", "another-account"),
            ("creator_user_id", "another-user"),
            ("cwd", str(project.parent)),
        ):
            other, _ = add_thread(db, home, project, **{field: value})
            db.commit()
            monkeypatch.setenv("CODEX_SESSION_ID", other)
            with pytest.raises(CapabilityUnavailable, match="Multiple project"):
                adapter.list_threads(project, START, END)
        monkeypatch.setenv("CODEX_SESSION_ID", root)
        db.execute(
            "UPDATE threads SET project_id='other-project' WHERE id=?",
            (adapter.current_thread_id(),),
        )
        db.commit()
        with pytest.raises(CapabilityUnavailable, match="Import a selected"):
            adapter.list_threads(project, START, END)


def test_recheck_marks_project_or_creator_changes_without_timestamp_change(example):
    home, project, path = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET project_id=NULL")
        db.commit()
        (entry,) = adapter.list_threads(project, START, END)
        assert adapter.check_source(path, project, entry.thread_id) == entry
        for field in ("project_id", "creator_user_id", "creator_account_id"):
            db.execute(f"UPDATE threads SET {field}='changed'")
            db.commit()
            changed = adapter.check_source(path, project, entry.thread_id)
            assert changed.updated_at == entry.updated_at
            assert changed.scope_sha256 != entry.scope_sha256
            entry = changed


def test_withdrawal_flags_other_grants_for_the_same_file(example):
    _, project, path = example

    def work(*args):
        return dispatch(["work", *args, "--project", str(project)], as_json=True)

    def save(*args):
        find = ("find", "--harness", "codex", *args)
        plan = work(*find, "--plan")
        return work(*find, "--digest", plan["digest"])["entries"][0]["id"]

    index = save("--since", "2026-10-20", "--until", "2026-10-21")
    other = save("--file", str(path))
    remove = ("forget", "--id", index)
    plan = work(*remove, "--plan")
    assert plan["remaining_same_file_ids"] == [other] and path.name not in str(plan)
    assert work("forget", "--all")["remaining_same_file_ids"] == []
    work(*remove, "--digest", plan["digest"])
    assert work("list")["entries"][0]["id"] == other
    assert work("forget", "--id", other)["remaining_same_file_ids"] == []


def test_work_find_and_timeline_pin_catalog_scope(example, monkeypatch):
    home, project, path = example

    def work(*args):
        return dispatch(["work", *args, "--project", str(project)], as_json=True)

    find = (
        "find",
        "--harness",
        "codex",
        "--since",
        "2026-10-20",
        "--until",
        "2026-10-21",
    )
    plan = work(*find, "--plan")
    assert plan["count"] == 1
    assert all(
        hidden not in str(plan)
        for hidden in (
            path.name,
            "Synthetic title",
            "Synthetic user text",
            "synthetic-project",
            "synthetic-user",
            "synthetic-account",
            "scope_sha256",
        )
    )
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET project_id='new'")
        db.commit()
        with pytest.raises(ValueError, match="reviewed plan"):
            work(*find, "--digest", plan["digest"])
        new = work(*find, "--plan")
        saved = work(*find, "--digest", new["digest"])
        key = saved["entries"][0]["id"]
        line = work("timeline", "--id", key)
        assert line["event_count"] == 2 and "renewal memo" not in str(line)
        db.execute("UPDATE threads SET project_id=NULL")
        db.commit()
    original = Path.open

    def no_rollout(target, *args, **kwargs):
        assert target != path
        return original(target, *args, **kwargs)

    monkeypatch.setattr(Path, "open", no_rollout)
    with pytest.raises(ValueError, match="Index entry changed"):
        work("timeline", "--id", key)
    monkeypatch.delenv("CODEX_THREAD_ID")
    with pytest.raises(CapabilityUnavailable, match="--file"):
        work(*find, "--plan")
    fallback = work("find", "--harness", "codex", "--file", str(path), "--plan")
    assert fallback["entries"][0]["kind"] == "export"


def test_separate_sqlite_home_and_rollout_id_suffix(example, monkeypatch):
    home, project, path = example
    db_root = home.parent / "database"
    db_root.mkdir()
    database = db_root / "state_5.sqlite"
    (home / database.name).rename(database)
    monkeypatch.setenv("CODEX_SQLITE_HOME", str(db_root))
    new_path = path.with_name(f"{path.stem}_{uuid4()}.jsonl")
    header = json.loads(path.read_bytes().splitlines()[0])["payload"]
    thread = header["id"]
    prefix = "\\\\?\\" if os.name == "nt" else ""
    cwd = prefix + str(project)
    header.update(session_id=thread, cwd=cwd)
    data = json.dumps({"type": "session_meta", "payload": header}).encode()
    new_path.write_bytes(data)
    with closing(sqlite3.connect(database)) as db:
        db.execute(
            "UPDATE threads SET cwd=?, rollout_path=? WHERE id=?",
            (cwd, prefix + str(new_path), thread),
        )
        db.commit()
    (entry,) = adapter.list_threads(project, START, END)
    assert entry.path == new_path
    assert adapter.check_source(new_path, project, thread) == entry
    adapter.check_header(data, project, thread)


def test_catalog_is_bounded_and_observes_committed_wal(example, monkeypatch):
    home, project, path = example
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("PRAGMA journal_mode=WAL")
        monkeypatch.setattr(catalog, "_LIMIT", 1)
        add_thread(db, home, project)
        assert [item.path for item in adapter.list_threads(project, START, END)] == [
            path
        ]
        db.commit()
        with pytest.raises(ValueError, match="Narrow"):
            adapter.list_threads(project, START, END)


def test_missing_or_unknown_index_does_not_trigger_fallback(example, monkeypatch):
    home, project, _ = example
    other = home.parent / "other-profile"
    other.mkdir()
    monkeypatch.setenv("CODEX_SQLITE_HOME", str(other))
    with pytest.raises(CapabilityUnavailable, match="Import a selected"):
        adapter.list_threads(project, START, END)
    assert not list(other.iterdir())
    db = other / "state_5.sqlite"
    db.write_bytes(b"not a SQLite index")
    with pytest.raises(CapabilityUnavailable):
        adapter.list_threads(project, START, END)
    assert db.read_bytes() == b"not a SQLite index"
    assert adapter.list_threads(project, START, END, home=home)


def test_cross_profile_rollout_path_never_appears_in_errors(example):
    home, project, path = example
    outside = home.parent / "other-profile" / path.relative_to(home)
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute("UPDATE threads SET rollout_path=?", (str(outside),))
        db.commit()
    with pytest.raises(ValueError, match="outside scope") as err:
        adapter.list_threads(project, START, END)
    assert "other-profile" not in str(err.value)


def test_linked_session_and_database_are_rejected(example):
    home, project, path = example
    (entry,) = adapter.list_threads(project, START, END)
    try:
        os.link(path, home / "elsewhere")
    except PermissionError:
        if os.name != "nt":
            raise
        pytest.skip("Windows host policy restricts creation of hard links")
    with pytest.raises(ValueError, match="outside scope"):
        adapter.check_source(path, project, entry.thread_id)
    os.link(home / "state_5.sqlite", home / "other_db")
    with pytest.raises(ValueError, match="outside scope"):
        adapter.list_threads(project, START, END)


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_linked_sqlite_files_rejected_before_connect(example, monkeypatch, suffix):
    home, project, _ = example
    target = home / ("state_5.sqlite" + suffix)
    original = Path.lstat

    def linked(path, *args, **kwargs):
        if path == target:
            return SimpleNamespace(st_mode=stat.S_IFREG, st_nlink=2)
        return original(path, *args, **kwargs)

    def abort(*_, **__):
        pytest.fail("opened an index with an unsafe database or sidecar")

    monkeypatch.setattr(Path, "lstat", linked)
    monkeypatch.setattr(sqlite3, "connect", abort)
    with pytest.raises(ValueError, match="outside scope"):
        adapter.list_threads(project, START, END)


def test_reject_intermediate_junction_before_inspecting_rollout(example, monkeypatch):
    home, project, path = example
    (entry,) = adapter.list_threads(project, START, END)
    original = Path.lstat

    def junction(candidate, *args, **kwargs):
        if candidate == home / "sessions":
            return SimpleNamespace(
                st_mode=stat.S_IFDIR,
                st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
            )
        assert candidate != path
        return original(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", junction)
    with pytest.raises(ValueError, match="outside scope"):
        adapter.check_source(path, project, entry.thread_id)
