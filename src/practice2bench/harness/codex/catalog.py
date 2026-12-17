"""Read only eligible metadata from the local Codex thread index."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import stat
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..base import CapabilityUnavailable, CatalogEntry
from ..records import rows

_LIMIT = 500
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MS = timedelta(milliseconds=1)
_UNAVAILABLE = "Codex project index unavailable. Import a selected rollout with --file."
_MISMATCH = (
    "Selected Codex session changed or outside scope. "
    "Select it again or import a reviewed rollout with --file."
)
_UUID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
_CWD_COLLATION = "NOCASE" if os.name == "nt" else "BINARY"
_DIRECTORY = f"cwd COLLATE {_CWD_COLLATION} IN (:cwd, :alternate)"


def default_home() -> Path:
    return Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))


def current_thread_id() -> str | None:
    # CODEX_SESSION_ID can be shared by an entire tree of spawned threads.
    value = os.environ.get("CODEX_THREAD_ID", "")
    return value if re.fullmatch(_UUID, value) else None


def _local(value: object) -> Path:
    if not isinstance(value, str) or "\0" in value:
        raise ValueError(_MISMATCH)
    if os.name == "nt":
        value = value.removeprefix("\\\\?\\")
    path = Path(value)
    if (
        not path.is_absolute()
        or ".." in path.parts
        or path.drive.startswith("\\\\")
        or value.startswith("//")
    ):
        raise ValueError(_MISMATCH)
    return path


def _same_directory(value: object, project: Path) -> bool:
    # Windows can preserve a different case in the index. Confirm an alternate
    # spelling refers to the same directory, including on case-sensitive NTFS.
    path = _local(value)
    return path == project and (str(path) == str(project) or path.samefile(project))


def _regular(path: Path, *, optional: bool = False) -> None:
    """Reject links, reparse points, devices and files with multiple names."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return
        raise
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or path.resolve(strict=True) != path
    ):
        raise ValueError(_MISMATCH)


def _check_parents(path: Path) -> None:
    # Do not stat a file through an intermediate symlink or a Windows junction.
    for parent in reversed(path.parents):
        info = parent.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(_MISMATCH)


def _database(home: Path | None) -> Path:
    if home is None:
        home = Path(os.environ.get("CODEX_SQLITE_HOME") or default_home())
    db = _local(str(home)) / "state_5.sqlite"
    _check_parents(db)
    _regular(db)
    # SQLite may use the WAL and its shared-memory index even in read-only mode.
    for suffix in ("-wal", "-shm", "-journal"):
        _regular(db.with_name(db.name + suffix), optional=True)
    return db


def _rollout(home: Path, location: str, thread: str) -> Path:
    # Lexical check only. The user has not yet selected this rollout for reading.
    path = _local(location)
    root = _local(str(home)) / "sessions"
    if (
        not path.is_relative_to(root)
        or not isinstance(thread, str)
        or not re.fullmatch(_UUID, thread)
    ):
        raise ValueError(_MISMATCH)
    name = (
        r"\d{4}/\d{2}/\d{2}/rollout-\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-"
        rf"{thread}(?:_{_UUID})?\.jsonl"
    )
    if not re.fullmatch(name, path.relative_to(root).as_posix(), re.ASCII):
        raise ValueError(_MISMATCH)
    return path


def _query(
    project: Path,
    home: Path | None,
    *,
    since_ms: int = 0,
    until_ms: int = 2**63 - 1,
    thread_id: str | None = None,
) -> tuple[list[CatalogEntry], tuple[str, str]]:
    active = current_thread_id()
    root = os.environ.get("CODEX_SESSION_ID") or active
    if not active or not root or not re.fullmatch(_UUID, root):
        raise CapabilityUnavailable(_UNAVAILABLE)
    try:
        project = _local(str(project.absolute()))
        if not project.is_dir():
            raise CapabilityUnavailable(_UNAVAILABLE)
        project = project.resolve(strict=True)
        cwd = str(project)
        # Rust can store the Windows verbatim spelling of the same absolute path.
        alternate = "\\\\?\\" + cwd if os.name == "nt" else cwd
        uri = _database(home).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only = ON")
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("BEGIN")
            tables = db.execute(
                "SELECT name FROM sqlite_schema WHERE type='table' "
                "AND name IN ('threads', 'thread_spawn_edges')"
            ).fetchall()
            if len(tables) != 2:
                raise CapabilityUnavailable(_UNAVAILABLE)
            current = db.execute(
                "SELECT creator_user_id, creator_account_id "
                "FROM threads WHERE id COLLATE BINARY = ? AND archived = 0",
                (active,),
            ).fetchone()
            if current is None or not all(
                isinstance(item, str) and item.strip() for item in current
            ):
                raise CapabilityUnavailable(_UNAVAILABLE)
            user, account = current
            scope = {
                "cwd": cwd,
                "alternate": alternate,
                "active": active,
                "root": root,
                "user": user,
                "account": account,
            }
            # A spawned agent can lack its parent's project ID. Only use the
            # root's ID within the same directory and creator pair.
            anchors = db.execute(
                "SELECT cwd, project_id FROM threads "
                "WHERE id COLLATE BINARY IN (:active, :root) "
                f"AND {_DIRECTORY} AND project_id IS NOT NULL "
                "AND creator_user_id COLLATE BINARY = :user "
                "AND creator_account_id COLLATE BINARY = :account",
                scope,
            )
            identities = {
                identity
                for directory, identity in anchors
                if _same_directory(directory, project)
            }
            if len(identities) > 1:
                raise CapabilityUnavailable(_UNAVAILABLE)
            project_id = next(iter(identities), None)
            if project_id is not None and not (
                isinstance(project_id, str) and project_id.strip()
            ):
                raise CapabilityUnavailable(_UNAVAILABLE)
            # Use the creator pair recorded on the current thread. Titles,
            # previews, message text and credentials stay out of the projection.
            selected = db.execute(
                "SELECT id, rollout_path, created_at_ms, updated_at_ms, project_id, cwd "
                f"FROM threads WHERE {_DIRECTORY} AND archived = 0 "
                """
                  AND id COLLATE BINARY NOT IN (:active, :root)
                  AND creator_user_id COLLATE BINARY = :user
                  AND creator_account_id COLLATE BINARY = :account
                  AND (:project IS NULL OR project_id COLLATE BINARY = :project)
                  AND updated_at_ms >= :since AND updated_at_ms < :until
                  AND (:thread IS NULL OR id COLLATE BINARY = :thread)
                  AND source IN ('cli', 'vscode', '{"custom":"atlas"}', '{"custom":"chatgpt"}')
                  AND (thread_source IS NULL OR thread_source IN ('user','agent_created_thread'))
                  AND attached_thread_parent_id IS NULL
                  AND NOT EXISTS (
                    SELECT 1 FROM thread_spawn_edges WHERE child_thread_id = threads.id
                  )
                ORDER BY updated_at_ms DESC, id DESC LIMIT :maximum
                """,
                {
                    **scope,
                    "project": project_id,
                    "since": since_ms,
                    "until": until_ms,
                    "thread": thread_id,
                    "maximum": _LIMIT + 1,
                },
            ).fetchall()
        if len(selected) > _LIMIT:
            raise ValueError(
                f"More than {_LIMIT} Codex threads. Narrow the time window."
            )
        projects = {row[4] for row in selected}
        if len(projects) > 1:
            raise CapabilityUnavailable(
                "Multiple project identities share this directory. "
                "Import a selected rollout with --file."
            )
        entries = []
        for thread, location, created, updated, identity, directory in selected:
            if not (
                type(created) is int
                and type(updated) is int
                and 0 <= created <= updated
                and _same_directory(directory, project)
                and (
                    identity is None or (isinstance(identity, str) and identity.strip())
                )
            ):
                raise CapabilityUnavailable(_UNAVAILABLE)
            # Bind the exact selected scope, including an unknown project ID.
            # A recheck by thread ID cannot infer it from other search results.
            binding = json.dumps([cwd, identity, user, account, thread]).encode()
            entries.append(
                CatalogEntry(
                    thread,
                    _rollout(home or default_home(), location, thread),
                    _EPOCH + created * _MS,
                    _EPOCH + updated * _MS,
                    hashlib.sha256(binding).hexdigest(),
                )
            )
        return entries, (user, account)
    except (sqlite3.Error, OSError, TypeError, OverflowError, RuntimeError):
        raise CapabilityUnavailable(_UNAVAILABLE) from None


def list_threads(
    project: Path, since: datetime, until: datetime, *, home: Path | None = None
) -> list[CatalogEntry]:
    """Locate top-level sessions updated in [since, until), without opening rollouts."""
    if (
        since.utcoffset() is None
        or until.utcoffset() is None
        or since.astimezone(UTC) >= until.astimezone(UTC)
    ):
        raise ValueError("Use an increasing time window with explicit UTC offsets.")
    # Both bounds must round up to the next representable DB millisecond.
    lower, upper = (-((_EPOCH - stamp) // _MS) for stamp in (since, until))
    entries, _ = _query(project, home, since_ms=lower, until_ms=upper)
    return entries


def check_source(
    path: Path, project: Path, thread_id: str, *, home: Path | None = None
) -> CatalogEntry:
    """Recheck the private locator before the caller reads a selected session."""
    entries, _ = _query(project, home, thread_id=thread_id)
    if len(entries) != 1 or str(entries[0].path) != str(path):
        raise ValueError(_MISMATCH)
    try:
        _check_parents(path)
        _regular(path)
    except (OSError, RuntimeError):
        raise ValueError(_MISMATCH) from None
    return entries[0]


def check_header(
    raw: bytes, project: Path, thread_id: str, *, home: Path | None = None
) -> None:
    """Inspect the caller's authorized bytes, before any excerpts can be shown."""
    entries, owner = _query(project, home, thread_id=thread_id)
    if len(entries) != 1:
        raise ValueError(_MISMATCH)
    cwd = project.resolve(strict=True)
    records = rows(raw)
    header = next(records, None)
    if not isinstance(header, dict) or header.get("type") != "session_meta":
        raise ValueError(_MISMATCH)
    meta = header.get("payload")
    if (
        not isinstance(meta, dict)
        or meta.get("id") != thread_id
        or meta.get("parent_thread_id") is not None
        or meta.get("forked_from_id") is not None
        or meta.get("forked_from_ordinal_exclusive") is not None
        or meta.get("subagent_history_start_ordinal") is not None
        or meta.get("history_base") is not None
        or meta.get("attached_thread")
        or meta.get("thread_source") not in (None, "user", "agent_created_thread")
        or meta.get("source")
        not in ("cli", "vscode", {"custom": "atlas"}, {"custom": "chatgpt"})
        or meta.get("session_id", thread_id) != thread_id
        or (meta.get("creator_user_id"), meta.get("creator_account_id")) != owner
        or not _same_directory(meta.get("cwd"), cwd)
    ):
        raise ValueError(_MISMATCH)
    for record in records:
        if not isinstance(record, dict):
            continue
        if record.get("type") == "session_meta":
            raise ValueError(_MISMATCH)
        info = record.get("payload")
        if record.get("type") == "turn_context" and (
            not isinstance(info, dict) or not _same_directory(info.get("cwd"), cwd)
        ):
            raise ValueError(_MISMATCH)
