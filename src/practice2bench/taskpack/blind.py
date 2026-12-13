"""Freeze the sources allowed in an author's blind context."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .models import WorkConfirmation
from .storage import bundled_path, digest, fingerprint, load_json, load_yaml, tree


def audit_status(state: dict[str, Any]) -> str:
    audits = state.get("transcript_audits", [])
    if not audits:
        return "not_audited"
    latest = audits[-1]
    if latest["status"] == "contaminated" or any(
        item["status"] == "contaminated" and item.get("reveal_cutoff")
        for item in audits
    ):
        return "contaminated"
    if not latest.get("candidate_fragments"):
        return "no_comparable_fragments"
    return str(latest["status"])


def require_uncontaminated(state: dict[str, Any]) -> None:
    if audit_status(state) == "contaminated":
        raise ValueError(
            "candidate_contamination: repeat the blind interview in a fresh session "
            "before reveal. If already revealed, rebuild from the source."
        )


def _fragments(text: str) -> set[str]:
    # Exact lines plus long identifiers catch text pasted into an edited prompt.
    # Exclude ordinary words to avoid confusing a shared vocabulary with a leak.
    lines = {line.strip() for line in text.splitlines() if len(line.strip()) >= 8}
    identifiers = re.findall(
        r"\b(?=[\w-]{8,}\b)[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)+\b", text
    )
    return {fingerprint(line) for line in lines.union(identifiers)}


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    if isinstance(value, dict):
        return [s for item in value.values() for s in _strings(item)]
    return []


def frozen_inputs(pack: Path) -> dict[str, str]:
    failed = {
        f"p2b/failed_output/{name}": digest(path)
        for name, path in tree(bundled_path(pack, "p2b/failed_output"))
    }
    for name in ("p2b/episode-excerpt.json", "p2b/context.json"):
        failed[name] = digest(bundled_path(pack, name))
    return failed


def blind_record(
    pack: Path, candidate: Path, context: object, excerpt: object
) -> dict[str, Any]:
    t0 = _strings(context)
    for _, path in tree(pack / "environment/materials"):
        t0.append(path.read_bytes().decode("utf-8-sig", errors="replace"))
    inputs = _strings(excerpt)
    for _, path in tree(pack / "p2b/failed_output"):
        inputs.append(path.read_bytes().decode("utf-8-sig", errors="replace"))
    public_fragments = set().union(*(_fragments(text) for text in t0 + inputs))
    candidate_only: set[str] = set()
    for _, path in tree(candidate):
        try:
            answer = path.read_bytes().decode("utf-8-sig").strip()
        except UnicodeDecodeError:
            continue
        if not answer:
            continue
        if any(answer in text for text in inputs) and not any(
            answer in text for text in t0
        ):
            raise ValueError(
                "Complete candidate already present in blind Episode or failed output"
            )
        candidate_only.update(_fragments(answer) - public_fragments)
    return {
        "blind_inputs": frozen_inputs(pack),
        "candidate_only_fragments": sorted(candidate_only),
    }


def check_blind_inputs(pack: Path, state: dict[str, Any]) -> None:
    if state.get("revealed_at") and (expected := state.get("pre_reveal_sha256")):
        saved = load_json(bundled_path(pack, "p2b/pre-reveal.json"))
        if (
            fingerprint(saved) != expected
            or saved.get("criteria") != state["blind_criteria"]
        ):
            raise ValueError(
                "Pre-reveal receipt differs from the audit. Restore its original copy."
            )
    source = state.get("source", {})
    if source.get("kind") == "reconstructed":
        work = load_json(bundled_path(pack, "p2b/work.json"))
        if fingerprint(work) != source["brief_sha256"]:
            raise ValueError("The confirmed work record changed")
        approved = WorkConfirmation.model_validate(work)
        brief = approved.snapshot.brief
        metadata = load_yaml(bundled_path(pack, "p2b/task.yaml"))
        if (
            any(
                metadata.get(name) != getattr(brief, name)
                for name in ("id", "family", "test_point", "difficulty_source")
            )
            or metadata.get("source") != source
            or approved.snapshot.materials != state["materials"]
            or approved.snapshot.candidate != state["candidate_hashes"]
            or load_json(bundled_path(pack, "p2b/deliverables.json"))
            != brief.deliverables
            or bundled_path(pack, "instruction.md").read_text("utf-8")
            != brief.instruction + "\n"
        ):
            raise ValueError(
                "Work scope changed. Prepare and confirm the revised brief again."
            )
    if frozen_inputs(pack) != state["blind_inputs"]:
        raise ValueError(
            "Frozen interview input changed; restore the original slice evidence"
        )
    if state["revealed_at"] is None:
        text = bundled_path(pack, "instruction.md").read_text(encoding="utf-8-sig")
        if _fragments(text).intersection(state["candidate_only_fragments"]):
            raise ValueError(
                "Edited instruction includes text exclusive to the unopened candidate"
            )
