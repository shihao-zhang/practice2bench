"""Keep one chosen project local. Only a pinned show operation returns private text."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import ValidationError

from practice2bench.episode.models import Episode
from practice2bench.harness.base import (
    CapabilityUnavailable,
    ProjectCatalog,
    TraceImporter,
)
from practice2bench.harness.registry import get_harness
from practice2bench.taskpack.storage import fingerprint, pack_lock

from .models import (
    Description,
    Export,
    Indexed,
    Note,
    Receipt,
    Saved,
    WorkList,
    load,
    named_export,
    private_file,
    project_id,
    save,
)
from .sources import excerpts, read_episode, timeline


def _stamp(value: str) -> datetime:
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value), time(), UTC)
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError(
            "Use an ISO date in UTC or a timestamp with an explicit UTC offset."
        )
    return result.astimezone(UTC)


def _pin(plan: dict[str, Any], binding: object, expected: str | None) -> bool:
    plan["digest"] = fingerprint([plan, binding])
    if expected is None:
        return False
    if expected != plan["digest"]:
        raise ValueError("The reviewed plan no longer matches. Repeat --plan.")
    return True


def _view(entry: Saved) -> dict[str, Any]:
    # An allowlist is crucial: private locators, text and recipient names are not metadata.
    row: dict[str, Any] = {
        "id": entry.id,
        "kind": entry.kind,
        "harness": entry.harness,
        "disclosures": len(entry.receipts),
    }
    if isinstance(entry, Note):
        row.update(
            created_at=entry.created_at.isoformat(), linked=bool(entry.thread_sha256)
        )
    else:
        row.update(
            updated_at=entry.updated_at.isoformat(), has_summary=bool(entry.summary)
        )
        if isinstance(entry, Indexed):
            row["created_at"] = entry.created_at.isoformat()
    return row


def _identity(entry: Indexed | Export) -> dict[str, Any]:
    return entry.model_dump(mode="json", exclude={"summary", "receipts", "grant"})


def _locate(
    args: argparse.Namespace, project: Path, key: str
) -> list[Indexed | Export]:
    adapter = get_harness(args.harness)
    if not isinstance(adapter, TraceImporter):
        raise CapabilityUnavailable("Choose an adapter that can import a trace.")
    if args.file:
        if args.since or args.until or args.exclude_id:
            raise ValueError("Use named files or an indexed time window, not both.")
        return [named_export(Path(f), args.harness, key) for f in args.file]
    if not args.since or not args.until:
        raise ValueError("Select --file or specify --since and --until.")
    if not isinstance(adapter, ProjectCatalog):
        raise CapabilityUnavailable("No project index for this harness. Use --file.")
    since, until = _stamp(args.since), _stamp(args.until)
    if since >= until:
        raise ValueError("The start must precede the end.")
    rows = adapter.list_threads(project, since, until)
    entries = [
        Indexed(
            id="s-" + fingerprint([key, args.harness, row.thread_id])[:20],
            grant=uuid4().hex,
            harness=args.harness,
            path=row.path,
            thread_id=row.thread_id,
            scope_sha256=row.scope_sha256,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]
    excluded = set(args.exclude_id or [])
    if excluded - {e.id for e in entries}:
        raise ValueError("Unknown exclusion. Review the project window again.")
    return [entry for entry in entries if entry.id not in excluded]


def _find(
    args: argparse.Namespace, project: Path, state: WorkList, path: Path
) -> dict[str, Any]:
    candidates = _locate(args, project, state.project_sha256)
    ids = {c.id for c in candidates}
    if len(ids) != len(candidates):
        raise ValueError("Duplicate source in the project selection.")
    current = {item.id: item for item in state.entries}
    selected: list[Indexed | Export] = []
    replace: list[str] = []
    for candidate in candidates:
        old = current.get(candidate.id)
        if isinstance(old, (Indexed, Export)):
            if _identity(old) == _identity(candidate):
                candidate = old
            else:
                # A changed file needs a fresh grant and cannot reuse its old summary.
                replace.append(candidate.id)
                candidate.receipts = old.receipts
        selected.append(candidate)
    plan = {
        "stage": "plan",
        "operation": "find",
        "project": state.project_sha256[:16],
        "harness": args.harness,
        "since": args.since,
        "until": args.until,
        "excluded": sorted(set(args.exclude_id or [])),
        "entries": [_view(e) for e in selected],
        "replace": replace,
        "count": len(selected),
        "destination": "private work list",
    }
    binding = [state.project_sha256, state.generation, [_identity(e) for e in selected]]
    if _pin(plan, binding, args.digest):
        current.update((e.id, e) for e in selected)
        if state.entries != list(current.values()):
            state.entries = list(current.values())
            save(path, state)
        plan["stage"] = "saved"
    return plan


def _text(arg: str) -> str:
    if arg == "-":
        arg = sys.stdin.buffer.read().decode("utf-8-sig").rstrip("\r\n")
    if not arg.strip() or "\x00" in arg or len(arg) > 4000:
        raise ValueError("Supply 1 to 4000 characters of UTF-8 text.")
    return arg


def _note(args: argparse.Namespace, state: WorkList, path: Path) -> dict[str, Any]:
    thread = None
    if args.harness:
        current = getattr(get_harness(args.harness), "current_thread_id", None)
        if current is not None:
            thread = current()
    note = Note(
        id="n-" + uuid4().hex[:20],
        grant=uuid4().hex,
        harness=args.harness,
        created_at=datetime.now(UTC),
        thread_sha256=fingerprint(thread) if thread else None,
        text=_text(args.text),
    )
    state.entries.append(note)
    save(path, state)
    return {"stage": "saved", **_view(note)}


def _forget(args: argparse.Namespace, state: WorkList, path: Path) -> dict[str, Any]:
    targets = state.entries if args.all else [state.get(args.id)]
    ids = {e.id for e in targets}
    sources = {e.path for e in targets if not isinstance(e, Note)}
    other_grants = [
        e.id
        for e in state.entries
        if e.id not in ids and not isinstance(e, Note) and e.path in sources
    ]
    plan = {
        "operation": "forget",
        "stage": "plan",
        "project": state.project_sha256[:16],
        "all": args.all,
        "entries": [_view(e) for e in targets],
        "remaining_same_file_ids": other_grants,
        "count": len(ids),
    }
    if _pin(plan, [state.project_sha256, state.generation], args.digest):
        state.entries = [e for e in state.entries if e.id not in ids]
        # A fresh epoch invalidates pending plans even when the last entry was removed.
        save(path, state)
        plan["stage"] = "forgotten"
    return plan


def _show(
    args: argparse.Namespace,
    entry: Saved,
    state: WorkList,
    path: Path,
    items: list[dict[str, Any]],
    source: str,
) -> dict[str, Any]:
    if not args.recipient.strip() or len(args.recipient) > 200:
        raise ValueError("Specify the receiving agent or service.")
    if args.preview_chars is not None and (args.summary or isinstance(entry, Note)):
        raise ValueError("--preview-chars applies only to numbered events.")
    kind: Literal["note", "summary", "excerpt"]
    if isinstance(entry, Note):
        kind = "note"
    else:
        kind = "summary" if args.summary else "excerpt"
    fields = [
        {
            **{k: v for k, v in item.items() if k != "text"},
            "bytes": len(item["text"].encode()),
        }
        for item in items
    ]
    plan = {
        "operation": "show",
        "stage": "plan",
        "id": entry.id,
        "content": kind,
        "recipient": args.recipient,
        "source_sha256": source,
        "items": fields,
        "bytes": sum(int(row["bytes"]) for row in fields),
    }
    binding = [state.project_sha256, entry.grant, args.preview_chars, items]
    if _pin(plan, binding, args.digest):
        record = Receipt(
            at=datetime.now(UTC),
            content=kind,
            source_sha256=source,
            recipient=args.recipient,
            seqs=[item["seq"] for item in items if "seq" in item],
            digest=str(plan["digest"]),
            bytes=int(plan["bytes"]),
        )
        entry.receipts.append(record)
        save(path, state)
        plan.update(stage="shown", items=items)
    return plan


def _selected(
    args: argparse.Namespace, project: Path, state: WorkList, path: Path
) -> dict[str, Any]:
    entry = state.get(args.id)
    if isinstance(entry, Note):
        if args.work_command != "show" or args.summary or args.source or args.seq:
            raise ValueError(
                "Use work show with --id and --recipient alone for a note."
            )
        sha = hashlib.sha256(entry.text.encode()).hexdigest()
        return _show(args, entry, state, path, [{"text": entry.text}], sha)

    if args.work_command == "timeline":
        if args.after < 0:
            raise ValueError("Use a nonnegative --after value.")
        if any(not phrase.strip() or "\0" in phrase for phrase in args.contains or ()):
            raise ValueError("Use a nonblank literal for each --contains option.")
    elif not args.source or not re.fullmatch("[0-9a-f]{64}", args.source):
        raise ValueError("Provide the source digest from work timeline.")
    if args.work_command == "show" and bool(args.seq) == args.summary:
        raise ValueError("Select --seq values or a saved --summary.")
    episode = read_episode(project, entry)
    source = episode.source.sha256
    if args.work_command == "timeline":
        return {
            "id": entry.id,
            "summary_current": bool(
                entry.summary and entry.summary.source_sha256 == source
            ),
            **timeline(episode, args.after, contains=args.contains),
        }
    if source != args.source:
        raise ValueError("Source digest changed or missing. Repeat work timeline.")
    if args.work_command == "describe":
        entry.summary = Description(text=_text(args.text), source_sha256=source)
        save(path, state)
        return {"stage": "saved", **_view(entry)}
    if args.work_command == "materialize":
        return _materialize(args, state, entry, episode)
    if args.summary:
        if args.seq or entry.summary is None or entry.summary.source_sha256 != source:
            raise ValueError("Choose an existing, current summary without --seq.")
        items = [{"text": entry.summary.text}]
    else:
        limit = 80 if args.preview_chars is None else args.preview_chars
        items = excerpts(episode, args.seq or [], limit)
    return _show(args, entry, state, path, items, source)


def _materialize(
    args: argparse.Namespace, state: WorkList, entry: Indexed | Export, episode: Episode
) -> dict[str, Any]:
    """Bridge a selected source to the existing import/slice and brief commands."""
    out = Path(args.out).expanduser().absolute()
    if (
        out.drive.startswith("\\\\")
        or out.is_symlink()
        or out.exists()
        or out.parent.resolve() != out.parent
        or (os.name == "nt" and ":" in str(out)[len(out.drive) :])
    ):
        raise ValueError("Choose a new private Episode file outside the inputs.")
    data = (episode.model_dump_json(indent=2) + "\n").encode("utf-8")
    plan = {
        "operation": "materialize",
        "stage": "plan",
        "id": entry.id,
        "destination": "complete private Episode, including tool results and raw events",
        "source_sha256": episode.source.sha256,
        "episode_sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
    }
    if _pin(plan, [state.project_sha256, entry.grant, str(out)], args.digest):
        out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(
            out,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0),
            0o600,
        )
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
        except OSError:
            out.unlink(missing_ok=True)
            raise
        plan["stage"] = "saved"
    return plan


def _list(state: WorkList) -> dict[str, Any]:
    linked = {
        fingerprint(e.thread_id): e.id for e in state.entries if isinstance(e, Indexed)
    }
    rows = []
    for e in state.entries:
        row = _view(e)
        if isinstance(e, Note):
            row["session_entry"] = linked.get(e.thread_sha256 or "")
        rows.append(row)
    return {"project": state.project_sha256[:16], "entries": rows, "count": len(rows)}


def execute(args: argparse.Namespace) -> dict[str, Any]:
    if args.work_command == "schema":
        return WorkList.model_json_schema()
    try:
        requested = Path(args.project).expanduser()
        if not args.project.strip() or requested.drive.startswith("\\\\"):
            raise ValueError("Choose one local project directory.")
        allow_missing = args.work_command in {"list", "forget"}
        project = requested.resolve(strict=not allow_missing)
        if not allow_missing and not project.is_dir():
            raise ValueError("Choose a project directory.")
        key = project_id(project)
        path = private_file(key)
        if args.work_command == "list":
            return _list(load(path, key))
        # Plans never change the work list. Optimistic reads are checked again
        # under the writer lock when a reviewed digest is supplied.
        if args.work_command == "find" and args.digest is None:
            return _find(args, project, load(path, key), path)
        if args.work_command == "forget" and args.digest is None:
            return _forget(args, load(path, key), path)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with pack_lock(path):
            state = load(path, key)
            if args.work_command == "find":
                return _find(args, project, state, path)
            if args.work_command == "note":
                return _note(args, state, path)
            if args.work_command == "forget":
                return _forget(args, state, path)
            return _selected(args, project, state, path)
    except (OSError, RuntimeError, OverflowError, ValidationError, UnicodeError):
        raise ValueError(
            "Cannot process private work. Check the project, source and permissions."
        ) from None
