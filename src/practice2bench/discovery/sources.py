"""Select one immutable snapshot, then expose only the requested public event fields."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from practice2bench.episode.models import Episode, FileEffect, Intervention, Message
from practice2bench.harness.base import (
    CapabilityUnavailable,
    CatalogEntry,
    ProjectCatalog,
    TraceImporter,
)
from practice2bench.harness.registry import get_harness

from .models import Export, Indexed, local_file, version

_PAGE_SIZE = 100


def read_episode(project: Path, entry: Indexed | Export) -> Episode:
    adapter = get_harness(entry.harness)
    if not isinstance(adapter, TraceImporter):
        raise CapabilityUnavailable("This source cannot import a trace.")
    path = entry.path
    if isinstance(entry, Indexed):
        if not isinstance(adapter, ProjectCatalog):
            raise CapabilityUnavailable("No project catalog for this source.")
        row = adapter.check_source(path, project, entry.thread_id)
        if row != CatalogEntry(
            entry.thread_id,
            path,
            entry.created_at,
            entry.updated_at,
            entry.scope_sha256,
        ):
            raise ValueError("Index entry changed. Run work find again.")

    before = version(local_file(path))
    if isinstance(entry, Export) and entry.file_version != before:
        raise ValueError("Selected file changed. Run work find again.")
    with path.open("rb") as stream:
        if version(os.fstat(stream.fileno())) != before:
            raise ValueError("File changed while opening the source.")
        raw = stream.read()
        if (
            version(os.fstat(stream.fileno())) != before
            or version(local_file(path)) != before
        ):
            raise ValueError("File changed during local processing.")
    if isinstance(entry, Indexed) and isinstance(adapter, ProjectCatalog):
        adapter.check_header(raw, project, entry.thread_id)
    try:
        return adapter.import_trace(path, data=raw)
    except (
        ValidationError,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OverflowError,
        RecursionError,
    ):
        # Parser diagnostics may contain the very text that the plan must hide.
        raise ValueError(
            "Cannot import the selected file. Check its format and harness."
        ) from None


def _spread(numbers: list[int], maximum: int) -> list[int]:
    """Keep endpoints and sample by position so late edits cannot crowd out a handoff."""
    if len(numbers) <= maximum:
        return numbers
    return [numbers[i * (len(numbers) - 1) // (maximum - 1)] for i in range(maximum)]


def timeline(
    episode: Episode, after: int = 0, *, contains: list[str] | None = None
) -> dict[str, Any]:
    """Keep suggestions positional. Approved literal matches disclose only event numbers."""
    rows: list[dict[str, Any]] = []
    positions: list[int] = []
    messages: list[int] = []
    outputs: list[int] = []
    terms = {phrase.casefold() for phrase in contains or ()}
    matched: list[int] = []
    next_after = None
    for event in episode.events:
        if isinstance(event, (Message, Intervention)):
            messages.append(event.seq)
            if event.kind != "assistant_message":
                positions.append(event.seq)
        elif isinstance(event, FileEffect):
            if event.op in {"write", "edit"}:
                outputs.append(event.seq)
        else:
            continue
        if event.seq <= after:
            continue
        if len(rows) == _PAGE_SIZE:
            next_after = rows[-1]["seq"]
            continue
        row: dict[str, Any] = {"seq": event.seq, "kind": event.kind}
        if event.ts is not None:
            row["at"] = event.ts.isoformat()
        if isinstance(event, FileEffect):
            row["op"] = event.op
        rows.append(row)
        if terms:
            text = event.path if isinstance(event, FileEffect) else event.text
            folded = text.casefold()
            if any(term in folded for term in terms):
                matched.append(event.seq)

    suggestions = set(_spread(positions, 5) + _spread(outputs, 3) + messages[-1:])
    # Offer a separate check outside the proposal, even without a correction signal.
    other = [n for n in positions if n not in suggestions]
    if not other:
        other = [n for n in messages if n not in suggestions]
    return {
        "source_sha256": episode.source.sha256,
        "timeline": rows,
        "next_after": next_after,
        "suggested_seqs": sorted(suggestions),
        "spot_check_seq": other[len(other) // 2] if other else None,
        "event_count": len(episode.events),
        **({"matched_seqs": matched} if terms else {}),
    }


def excerpts(episode: Episode, seqs: list[int], limit: int) -> list[dict[str, Any]]:
    if not seqs or not 1 <= limit <= 240:
        raise ValueError(
            "Select one or more --seq values and 1 to 240 characters per event."
        )
    chosen = set(seqs)
    result = []
    for event in episode.events:
        if event.seq not in chosen:
            continue
        if isinstance(event, FileEffect):
            text = event.path
        elif isinstance(event, (Message, Intervention)):
            text = " ".join(event.text.split())
        else:
            continue
        result.append(
            {
                "seq": event.seq,
                "kind": event.kind,
                "text": text[:limit],
                "truncated": len(text) > limit,
            }
        )
    if len(result) != len(chosen):
        raise ValueError(
            "Missing or unsupported event. Choose numbers from work timeline."
        )
    return result
