"""The local submission history and the two portable handoff formats."""

from __future__ import annotations

from typing import Literal

from pydantic import AwareDatetime, Field, StrictInt

from .models import Digest, Identifier, Model, Nonblank

Decision = Literal["return", "revise", "approve"]
Audience = Literal["solver", "reviewer"]


class Rationale(Model):
    synthetic: bool = False
    decision: Nonblank
    plausible_error: Nonblank
    consequence: Nonblank
    accepted_alternative: Nonblank
    counterfactual: Nonblank


class ReviewEntry(Model):
    at: AwareDatetime
    decision: Decision
    note: Nonblank
    criterion: Identifier | None = None
    reviewed_sha256: Digest
    evidence_sha256: Digest
    revision_sha256: Digest
    sample_outcomes: dict[
        Identifier,
        Literal["pass", "valid_fail", "undecidable", "infra_error", "timeout"] | None,
    ]


class ReviewHistory(Model):
    format: Literal[1] = 1
    task_id: Identifier
    entries: list[ReviewEntry] = Field(default_factory=list)
    entries_sha256: Digest | None = None


class Member(Model):
    path: Nonblank
    bytes: StrictInt = Field(ge=0)
    sha256: Digest


class Manifest(Model):
    format: Literal[1] = 1
    audience: Audience
    stage: Literal["draft", "approved"]
    files: list[Member] = Field(min_length=1)
