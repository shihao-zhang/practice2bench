"""Track the author's declarations separately from candidate contamination."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, StrictBool, StrictInt, ValidationError

from .models import Identifier, Model, Nonblank
from .storage import fingerprint

Source = Literal[
    "expert_earlier", "assistant_prompt", "first_answer", "followup", "unknown"
]
Exposure = Literal["none", "prompted", "unknown"]
AnswerBasis = Literal["user_message", "labeled_text", "declared_excerpt"]


@dataclass(frozen=True)
class Turn:
    role: Literal["user", "assistant"]
    text: str
    labeled: bool = False


class Entry(Model):
    source: Literal["assistant_shown", "expert", "private_note"]
    text: Nonblank


class Disclosure(Model):
    """Private input, one entry per relevant excerpt in chronological order."""

    entries: list[Entry]
    initial_answer: Nonblank
    first_user_is_handoff: StrictBool = False
    prior_exposure: Exposure = "unknown"
    criterion_sources: dict[Identifier, Source] = Field(default_factory=dict)


class Summary(Model):
    """Only these fields may reach the reviewer."""

    status: Literal[
        "discovery_echo", "prompted", "private_overlap", "unknown", "no_echo_detected"
    ]
    prior_exposure: Exposure
    criterion_sources: dict[Identifier, Source]
    initial_answer_recorded: StrictBool
    initial_answer_basis: AnswerBasis
    skipped_handoff: StrictBool
    initial_answer_echo: StrictBool
    compared_fragments: StrictInt
    shown_matches: StrictInt
    private_matches: StrictInt


def _record(state: dict[str, Any]) -> dict[str, Any] | None:
    expected = state.get("pre_reveal_sha256")
    for row in reversed(state.get("transcript_audits", [])):
        digest = row.get("pre_reveal_sha256")
        if (
            digest
            and row.get("reveal_cutoff") is None
            and (not expected or digest == expected)
        ):
            return dict(row)
    return None


def disclosure_summary(state: dict[str, Any]) -> dict[str, Any] | None:
    """Return the summary bound before reveal, even after a later audit."""
    row = _record(state)
    if row is None or "disclosure" not in row:
        return None
    try:
        return Summary.model_validate(row["disclosure"]).model_dump()
    except ValidationError:
        raise ValueError("Invalid disclosure summary in audit ledger") from None


def disclosure_digest(audit: dict[str, Any]) -> str | None:
    keys = ("disclosure", "entry_sha256", "initial_answer_sha256", "overlap_sha256")
    if not any(key in audit for key in keys):
        return None
    if not all(key in audit for key in keys):
        raise ValueError("Incomplete disclosure in audit ledger")
    return fingerprint({key: audit[key] for key in keys})


def check_disclosure(state: dict[str, Any], receipt: dict[str, Any]) -> None:
    if not isinstance(receipt, dict):
        raise TypeError("Invalid pre-reveal receipt")
    record = _record(state) or {}
    if disclosure_digest(record) != receipt.get("disclosure_sha256"):
        raise ValueError("Disclosure changed since audit. Restore the audited record.")


def _compact(text: str) -> str:
    return " ".join(text.split())


def _phrases(entries: list[Entry], shared: Iterable[str]) -> tuple[set[str], set[str]]:
    """Exclude shared work and anything the expert had already volunteered."""
    public = [_compact(text) for text in shared]
    shown: set[str] = set()
    private: set[str] = set()
    for item in entries:
        if item.source == "expert":
            public.append(_compact(item.text))
            continue
        for line in item.text.splitlines():
            phrase = _compact(line)
            if len(phrase) < 8 or any(phrase in text for text in public):
                continue
            if item.source == "assistant_shown":
                shown.add(phrase)
            else:
                private.add(phrase)
    return shown, private - shown


def _load_private(pack: Path, path: Path) -> Disclosure:
    try:
        if path.resolve().is_relative_to(pack.resolve()):
            raise ValueError("Keep --disclosure outside the task pack")
        return Disclosure.model_validate_json(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValidationError):
        raise ValueError(
            "Invalid private disclosure. See author guide --schema disclosure."
        ) from None


def _check_sources(declared: Disclosure, criteria: Iterable[str]) -> dict[str, Source]:
    sources = declared.criterion_sources
    mapping: dict[str, Source] = {cid: sources.get(cid, "unknown") for cid in criteria}
    if sources.keys() - mapping.keys():
        raise ValueError("Unknown criterion in the disclosure record")
    roles = {e.source for e in declared.entries}
    if "expert_earlier" in sources.values() and "expert" not in roles:
        raise ValueError("expert_earlier requires an expert discovery entry")
    if "assistant_prompt" in sources.values() and "assistant_shown" not in roles:
        raise ValueError("assistant_prompt requires an assistant_shown discovery entry")
    return mapping


def _check_repeat(state: dict[str, Any], new: dict[str, Any]) -> None:
    """Re-auditing may fill a gap, but cannot silently remove earlier evidence."""
    prior = _record(state)
    old = disclosure_summary(state)
    if not prior or not old:
        return
    if prior["initial_answer_sha256"] != new["initial_answer_sha256"]:
        raise ValueError("First answer changed. Start a new interview pack.")
    entries = prior["entry_sha256"]
    if new["entry_sha256"][: len(entries)] != entries:
        raise ValueError("Keep the original discovery entries in order.")
    if set(prior["overlap_sha256"]) - set(new["overlap_sha256"]):
        raise ValueError(
            "Re-audit lost an earlier discovery match. Check the full transcript."
        )
    summary = new["disclosure"]
    strength = {"declared_excerpt": 0, "labeled_text": 1, "user_message": 2}
    if strength[summary["initial_answer_basis"]] < strength[
        old["initial_answer_basis"]
    ] or (
        old["initial_answer_basis"] != "declared_excerpt"
        and old["skipped_handoff"] != summary["skipped_handoff"]
    ):
        raise ValueError("Keep the original first-answer evidence and handoff.")
    # A private phrase can later be documented as shown. Preserve its hash and
    # the overall match count, while never demoting a previously shown match.
    if (
        summary["shown_matches"] < old["shown_matches"]
        or summary["shown_matches"] + summary["private_matches"]
        < old["shown_matches"] + old["private_matches"]
        or (old["initial_answer_echo"] and not summary["initial_answer_echo"])
        or (old["status"] == "discovery_echo" and summary["status"] != "discovery_echo")
    ):
        raise ValueError("Keep the earlier discovery matches and first-answer echo.")
    if (
        old["prior_exposure"] == "prompted" and summary["prior_exposure"] != "prompted"
    ) or (old["prior_exposure"] == "none" and summary["prior_exposure"] == "unknown"):
        raise ValueError("Keep the previously reported exposure.")
    # A criterion may disappear from one draft and return under its original ID.
    current = summary["criterion_sources"]
    for audit in state.get("transcript_audits", []):
        previous = audit.get("disclosure", {}).get("criterion_sources", {})
        for cid, source in previous.items():
            if source != "unknown" and cid in current and current[cid] != source:
                raise ValueError("Keep the recorded source of each original criterion.")


def _is_handoff(body: str, prompt: str) -> bool:
    if prompt in body:
        return True
    if not body.lstrip().startswith("{"):
        return False
    try:
        context = json.loads(body)
    except ValueError:
        return False
    return isinstance(context, dict) and context.get("interview_prompt") == prompt


def _first_answer(
    declared: Disclosure, turns: Iterable[Turn], plain: str | None, prompt: str
) -> tuple[AnswerBasis, bool]:
    """A leading handoff can precede the interviewer's opening question."""
    excerpt = declared.initial_answer.replace("\r\n", "\n")
    skipped = asked = False
    for turn in turns:
        if turn.role == "assistant":
            asked = True
            continue
        if _is_handoff(turn.text, prompt) or (
            not skipped and declared.first_user_is_handoff
        ):
            if asked or skipped:
                raise ValueError("The handoff must precede the first interviewer turn")
            skipped = True
            continue
        if skipped and not asked:
            raise ValueError("Expected an interviewer turn after the handoff")
        if excerpt.strip() != turn.text.replace("\r\n", "\n").strip():
            break
        return ("labeled_text" if turn.labeled else "user_message"), skipped
    else:
        if not (asked or skipped or declared.first_user_is_handoff) and (
            plain is not None and excerpt in plain
        ):
            return "declared_excerpt", False
    raise ValueError(
        "initial_answer must match the first expert reply. "
        "For unlabelled text supply a verbatim excerpt."
    )


def audit_disclosure(
    pack: Path,
    state: dict[str, Any],
    path: Path | None,
    *,
    texts: list[str],
    shared: Iterable[str],
    criteria: Iterable[str],
    turns: Iterable[Turn],
    plain: str | None,
    prompt: str,
) -> dict[str, Any]:
    """Bind a private declaration to a pre-reveal audit without copying quotes."""
    if path is None:
        if not state["revealed_at"] and disclosure_summary(state):
            raise ValueError("Repeat the pre-reveal audit with --disclosure")
        return {}
    declared = _load_private(pack, path)
    excerpt = declared.initial_answer.replace("\r\n", "\n")
    basis, skipped = _first_answer(declared, turns, plain, prompt)
    mapping = _check_sources(declared, criteria)
    shown, private = _phrases(declared.entries, shared)
    # A reply can span several lines or message blocks in the raw log.
    initial = _compact(excerpt)
    remaining = shown | private
    matched = {phrase for phrase in remaining if phrase in initial}
    remaining -= matched
    for text in texts:
        if not remaining:
            break
        compact = _compact(text)
        matched.update(phrase for phrase in remaining if phrase in compact)
        remaining -= matched
    exposure = declared.prior_exposure
    summary = Summary(
        status="unknown",
        prior_exposure=exposure,
        criterion_sources=mapping,
        initial_answer_recorded=True,
        initial_answer_basis=basis,
        skipped_handoff=skipped,
        initial_answer_echo=any(t in initial for t in shown),
        compared_fragments=len(shown) + len(private),
        shown_matches=len(shown & matched),
        private_matches=len(private & matched),
    )
    if summary.shown_matches:
        summary.status = "discovery_echo"
    elif (
        exposure == "prompted"
        or "assistant_prompt" in mapping.values()
        or any(
            h.get("disclosure", {}).get("status") == "prompted"
            for h in state.get("transcript_audits", [])
        )
    ):
        summary.status = "prompted"
    elif summary.private_matches:
        summary.status = "private_overlap"
    elif exposure == "none" and shown:
        summary.status = "no_echo_detected"

    evidence = {
        "disclosure": summary.model_dump(),
        "entry_sha256": [fingerprint(item.model_dump()) for item in declared.entries],
        "initial_answer_sha256": fingerprint(excerpt),
        "overlap_sha256": sorted(fingerprint(text) for text in matched),
    }
    _check_repeat(state, evidence)
    return evidence
