"""Check the recorded blind interview for candidate-specific text."""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from practice2bench.episode.models import Episode, Intervention, Message
from practice2bench.harness.records import rows, timestamp

from .author import INTERVIEW_PROMPT
from .blind import _strings, candidate_matches, check_blind_inputs
from .commitment import RECEIPT, receipt
from .deliverables import read_deliverables
from .disclosure import Turn, audit_disclosure, check_disclosure
from .pack import MATERIALS, STATE_FILE, read_criteria, read_state
from .storage import bundled_path, fingerprint, load_json, pack_lock, write_json


@dataclass(frozen=True)
class AuditRecord:
    texts: list[str]
    timestamp: datetime | None = None
    turn: Turn | None = None
    plain: bool = False


def _text_turn(line: str) -> Turn | None:
    match = re.match(
        r"\s*(?:(user|expert|用户|(?:模拟)?专家答?)|"
        r"assistant|interviewer|主持者|访谈者|(?:出题)?助手问?)\s*[:：，,]\s*(.*)",
        line,
        re.IGNORECASE,
    )
    if match:
        return Turn("user" if match[1] else "assistant", match[2], labeled=True)
    return None


def _json_turn(row: object) -> Turn | None:
    """Read message bodies only. Tool arguments and metadata are still leak-scanned."""
    if not isinstance(row, dict):
        return None
    message = row
    for key in ("message", "payload"):
        if isinstance(row.get(key), dict):
            message = row[key]
            break
    role = None
    for part in (row, message):
        for field in ("role", "kind", "type"):
            value = part.get(field)
            if value in (None, "message"):
                continue
            if value in ("user", "user_message", "intervention"):
                speaker = "user"
            elif value in ("assistant", "assistant_message"):
                speaker = "assistant"
            else:
                return None
            if role and role != speaker:
                return None
            role = speaker
    body = message.get("content", message.get("text", message.get("message")))
    if isinstance(body, list):
        body = "\n".join(
            block["text"]
            for block in body
            if isinstance(block, dict)
            and block.get("type") in (None, "text", "input_text", "output_text")
            and isinstance(block.get("text"), str)
        )
    if role is None or not isinstance(body, str) or not body.strip():
        return None
    return Turn("user" if role == "user" else "assistant", body)


def _timestamp(value: object) -> datetime | None:
    if isinstance(value, str):
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError:
            return None
        if stamp.tzinfo is not None:
            return stamp
    return None


def _records(body: str, *, jsonl: bool) -> Iterator[AuditRecord]:
    for index, line in enumerate(body.splitlines(), start=1):
        if not line.strip():
            continue
        # Even a plain export can contain lines of JSON-escaped messages.
        try:
            node = json.loads(line)
        except ValueError:
            if jsonl:
                raise ValueError(f"Malformed JSONL record at line {index}") from None
            turn = _text_turn(line)
            # A speaker label must not mask a candidate-only line.
            yield AuditRecord(
                [line, turn.text] if turn else [line], turn=turn, plain=True
            )
            continue
        if jsonl and not isinstance(node, dict):
            raise ValueError(f"Expected a JSONL object at line {index}")
        stamp = (
            _timestamp(node.get("timestamp"))
            if jsonl and isinstance(node, dict)
            else None
        )
        yield AuditRecord([line, *_strings(node)], stamp, _json_turn(node))


def _record_texts(texts: list[str]) -> Iterator[str]:
    for text in texts:
        yield text
        # Tool calls in a JSONL record can themselves encode arbitrary JSON.
        if text.startswith(("{", "[")):
            try:
                payload = json.loads(text)
            except ValueError:
                continue
            yield from _strings(payload)


def _shared_texts(pack: Path, state: dict[str, Any]) -> Iterator[str]:
    """Exclude the common interview bundle from discovery overlap checks."""
    yield INTERVIEW_PROMPT
    yield bundled_path(pack, "instruction.md").read_text(encoding="utf-8-sig")
    yield from _strings(load_json(bundled_path(pack, "p2b/context.json")))
    yield from read_deliverables(pack)
    for name in state["materials"]:
        yield name
        yield bundled_path(pack, MATERIALS + "/" + name).read_text(
            encoding="utf-8-sig", errors="replace"
        )


def audit_records(
    pack: Path,
    records: Iterable[AuditRecord],
    transcript_sha256: str,
    *,
    session_id: str | None = None,
    author_session_id: str | None = None,
    harness: str | None = None,
    disclosure: Path | None = None,
    turns: Iterable[Turn] | None = None,
    plain: str | None = None,
) -> dict[str, Any]:
    """Shared boundary for plain logs, JSONL and adapter-supplied records."""
    if any(v is not None and not v.strip() for v in (session_id, author_session_id)):
        raise ValueError("Session identifiers cannot be empty")
    if author_session_id and (
        not session_id or session_id.strip() == author_session_id.strip()
    ):
        raise ValueError("The interview requires a separate session from its author")
    with pack_lock(pack):
        state = read_state(pack)
        audits = state.setdefault("transcript_audits", [])
        if not isinstance(audits, list) or not all(
            isinstance(item, dict) for item in audits
        ):
            raise ValueError("Invalid transcript audit ledger")
        cutoff = _timestamp(state.get("revealed_at"))
        markers = set(state["candidate_only_fragments"])
        prefixes = state.get("candidate_line_prefixes", {})
        found: set[str] = set()
        texts: list[str] = []
        messages: list[Turn] = []
        scanned = ignored = undated = 0
        for record in records:
            stamp = record.timestamp
            if stamp is None or stamp.tzinfo is None:
                undated += 1
            elif cutoff is not None and stamp >= cutoff:
                ignored += 1
                continue
            scanned += 1
            if disclosure is not None:
                if record.turn is not None:
                    messages.append(record.turn)
                if not record.plain:
                    plain = None
            for text in _record_texts(record.texts):
                found.update(candidate_matches(text, markers, prefixes))
                if disclosure is not None:
                    texts.append(text)
        if not scanned:
            raise ValueError("Transcript has no pre-reveal records to audit")
        status = "clean" if markers else "no_comparable_fragments"
        if found:
            status = "contaminated"
        result: dict[str, Any] = {
            "status": status,
            "transcript_sha256": transcript_sha256,
            "audited_at": datetime.now(UTC).isoformat(),
            "reveal_cutoff": state.get("revealed_at"),
            "scanned_records": scanned,
            "undated_records": undated,
            "ignored_after_reveal": ignored,
            "candidate_fragments": len(markers),
            "matched_fragments": len(found),
        }
        if harness:
            result["harness"] = harness
        if session_id:
            result["session_sha256"] = fingerprint(session_id.strip())
        if author_session_id:
            result["author_session_sha256"] = fingerprint(author_session_id.strip())
        if not found and disclosure is not None and state["revealed_at"]:
            raise ValueError("A disclosure must be recorded before reveal")
        previous: Path | None = None
        saved = None
        if not found and state["revealed_at"] is None:
            check_blind_inputs(pack, state)
            previous = bundled_path(pack, RECEIPT)
            if previous.is_file():
                saved = load_json(previous)
                check_disclosure(state, saved)
            result.update(
                audit_disclosure(
                    pack,
                    state,
                    disclosure,
                    texts=texts,
                    shared=_shared_texts(pack, state),
                    criteria=(c.id for c in read_criteria(pack)),
                    turns=messages if turns is None else turns,
                    plain=plain,
                    prompt=INTERVIEW_PROMPT,
                )
            )
            snapshot = receipt(pack, state, result)
            result["pre_reveal_sha256"] = fingerprint(snapshot)
            write_json(previous, snapshot)
        audits.append(result)
        try:
            write_json(bundled_path(pack, STATE_FILE), state)
        except (OSError, ValueError):
            # One file is atomic, not the pair. Keep the prior audit retryable.
            if previous is not None:
                if saved is None:
                    previous.unlink(missing_ok=True)
                else:
                    write_json(previous, saved)
            raise
        if found:
            raise ValueError(
                f"candidate_contamination: {len(found)} candidate-only fragments in blind transcript"
            )
        return result


def _source_rows(data: bytes) -> Iterator[Any]:
    # An exported JSON session is a container. JSONL carries one record per line.
    try:
        obj = json.loads(data)
    except ValueError:
        yield from rows(data)
        return
    if isinstance(obj, dict) and isinstance(obj.get("messages"), list):
        yield {k: v for k, v in obj.items() if k != "messages"}
        yield from obj["messages"]
    else:
        yield obj


def _source_stamp(record: Any) -> datetime | None:
    if isinstance(record, dict):
        for key in ("timestamp", "created_at"):
            if key in record:
                return timestamp(record[key])
        info = record.get("info")
        times = (info if isinstance(info, dict) else record).get("time")
        if isinstance(times, dict):
            return timestamp(times.get("created"))
    return None


def _native_records(data: bytes, episode: Episode) -> Iterator[AuditRecord]:
    # The work Episode intentionally omits reasoning and some metadata. Scan
    # those fields locally, without copying them into the task or audit output.
    normalized: dict[datetime | None, list[str]] = defaultdict(list)
    for event in episode.events:
        normalized[event.ts].extend(_strings(event.model_dump(mode="json")))
    for record in _source_rows(data):
        stamp = _source_stamp(record)
        yield AuditRecord(_strings(record) + normalized.pop(stamp, []), stamp)
    for stamp, texts in normalized.items():
        yield AuditRecord(texts, stamp)


def audit_transcript(
    pack: Path,
    transcript: Path,
    *,
    format: str = "auto",
    harness: str | None = None,
    session_id: str | None = None,
    author_session_id: str | None = None,
    disclosure: Path | None = None,
) -> dict[str, Any]:
    if harness:
        from practice2bench.harness.base import CapabilityUnavailable, TraceImporter
        from practice2bench.harness.registry import get_harness

        if format != "auto":
            raise ValueError(
                "Select either a native harness or a plain transcript format"
            )
        adapter = get_harness(harness)
        if not isinstance(adapter, TraceImporter):
            raise CapabilityUnavailable(f"{harness} cannot import a native transcript")
        episode = adapter.import_trace(transcript)
        data = transcript.read_bytes()
        if hashlib.sha256(data).hexdigest() != episode.source.sha256:
            raise ValueError("Transcript changed during import")
        records = _native_records(data, episode)
        return audit_records(
            pack,
            records,
            episode.source.sha256,
            session_id=session_id,
            author_session_id=author_session_id,
            harness=harness,
            disclosure=disclosure,
            turns=(
                Turn(
                    "assistant" if event.kind == "assistant_message" else "user",
                    event.text,
                )
                for event in episode.events
                if isinstance(event, (Intervention, Message)) and event.text.strip()
            ),
        )
    if format not in {"auto", "jsonl", "text"}:
        raise ValueError("Expected auto, jsonl or text transcript format")
    jsonl = format == "jsonl" or (
        format == "auto" and transcript.suffix.lower() == ".jsonl"
    )
    data = transcript.read_bytes()
    body = data.decode("utf-8-sig")
    return audit_records(
        pack,
        _records(body, jsonl=jsonl),
        hashlib.sha256(data).hexdigest(),
        session_id=session_id,
        author_session_id=author_session_id,
        disclosure=disclosure,
        plain=None if jsonl else body.replace("\r\n", "\n"),
    )
