"""Replay the recorded synthetic interview against the published candidate."""

import json
import shutil
from pathlib import Path

import pytest

from practice2bench.taskpack.pack import read_state
from practice2bench.taskpack.transcript import audit_transcript

FIXTURE = Path(__file__).parent / "fixtures/authoring"
EXAMPLE = Path(__file__).parents[1] / "examples/travel-expense"


def test_replay_two_session_audit(tmp_path):
    task = tmp_path / "task"
    shutil.copytree(EXAMPLE / "task", task)
    clean = FIXTURE / "session-b.txt"
    expected = json.loads((FIXTURE / "audits.json").read_bytes())
    result = audit_transcript(task, clean)
    original = EXAMPLE / "final/review.md"
    row = next(line for line in original.read_bytes().splitlines() if b"R03" in line)
    bad = tmp_path / "contaminated.txt"
    bad.write_bytes(clean.read_bytes() + row + b"\n")
    with pytest.raises(ValueError, match="candidate_contamination"):
        audit_transcript(task, bad)
    other = read_state(task)["transcript_audits"][-1]
    for actual, reference in zip((result, other), expected, strict=True):
        for key in (
            "status",
            "transcript_sha256",
            "matched_fragments",
            "scanned_records",
            "candidate_fragments",
        ):
            assert actual[key] == reference[key]
