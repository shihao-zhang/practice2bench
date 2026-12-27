"""The local submission history and the two portable handoff formats."""

from __future__ import annotations

from typing import Any, Literal, Self

from pydantic import (
    AwareDatetime,
    Field,
    SerializerFunctionWrapHandler,
    StrictInt,
    model_serializer,
    model_validator,
)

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


class ReviewedSample(Model):
    artifact_sha256: Digest
    expected: Literal["pass", "valid_fail"]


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
    sample_evidence: dict[Identifier, ReviewedSample] = Field(default_factory=dict)

    @model_validator(mode="after")
    def complete_evidence(self) -> Self:
        if (
            "sample_evidence" in self.model_fields_set
            and self.sample_evidence.keys() != self.sample_outcomes.keys()
        ):
            raise ValueError("Review sample evidence must match the recorded outcomes")
        return self

    @model_serializer(mode="wrap")
    def preserve_legacy_entry(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # Adding even an empty map would change the digests of all later entries.
        entry: dict[str, Any] = handler(self)
        if "sample_evidence" not in self.model_fields_set:
            entry.pop("sample_evidence", None)
        return entry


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
