"""Bind a local pre-reveal audit to the work and blind criteria actually reviewed."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import AwareDatetime

from .deliverables import read_deliverables
from .disclosure import disclosure_digest
from .models import Digest, Identifier, Model
from .pack import MATERIALS, authored_fields, read_criteria, read_task
from .storage import bundled_path, digest, fingerprint, load_json, tree

RECEIPT = "p2b/pre-reveal.json"


class BlindReceipt(Model):
    format: Literal[1] = 1
    task_id: Identifier
    audited_at: AwareDatetime
    transcript_sha256: Digest
    session_sha256: Digest | None
    author_session_sha256: Digest | None
    evidence_sha256: Digest
    criteria: dict[Identifier, Digest]
    disclosure_sha256: Digest | None = None


def _evidence(pack: Path, state: dict[str, Any]) -> str:
    task = read_task(pack)
    materials = {name: digest(p) for name, p in tree(bundled_path(pack, MATERIALS))}
    if materials != state["materials"]:
        raise ValueError("Material snapshot changed. Rebuild the task.")
    return fingerprint(
        {
            "identity": state["pack_origin"],
            "source": state["source"],
            "task": task.model_dump(
                mode="json",
                exclude={"usage_history", "first_validated_at", "scoring_eligible"},
            ),
            "instruction": digest(bundled_path(pack, "instruction.md")),
            "deliverables": read_deliverables(pack),
            "materials": materials,
            "conversation": state["blind_inputs"],
            "candidate": state["candidate_hashes"],
            "interview_notes": digest(bundled_path(pack, "p2b/interview.md")),
        }
    )


def receipt(pack: Path, state: dict[str, Any], audit: dict[str, Any]) -> dict[str, Any]:
    criteria = read_criteria(pack)
    if len({c.id for c in criteria}) != len(criteria):
        raise ValueError("Duplicate criterion at audit")
    summary = disclosure_digest(audit)
    return BlindReceipt.model_validate(
        {
            "task_id": read_task(pack).id,
            "audited_at": audit["audited_at"],
            "transcript_sha256": audit["transcript_sha256"],
            "session_sha256": audit.get("session_sha256"),
            "author_session_sha256": audit.get("author_session_sha256"),
            "evidence_sha256": _evidence(pack, state),
            "criteria": {c.id: authored_fields(c) for c in criteria},
            "disclosure_sha256": summary,
        }
    ).model_dump(
        mode="json", exclude={"disclosure_sha256"} if summary is None else set()
    )


def audit_current(pack: Path, state: dict[str, Any]) -> bool:
    records = state.get("transcript_audits", [])
    if not records:
        return False
    record = records[-1]
    expected = record.get("pre_reveal_sha256")
    path = bundled_path(pack, RECEIPT)
    if not expected or record.get("reveal_cutoff") or not path.is_file():
        return False
    snapshot = load_json(path)
    return bool(
        record["status"] in {"clean", "no_comparable_fragments"}
        and fingerprint(snapshot) == expected
        and snapshot == receipt(pack, state, record)
    )
