"""Portable task and rubric schemas."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    TypeAdapter,
    model_validator,
)

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")]
Nonblank = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
PositiveVersion = Annotated[StrictInt, Field(ge=1)]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Availability = Literal["yes", "no", "unknown"]
Difficulty = Literal["domain_judgment", "ambiguity", "trap", "missing_material"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Model):
    episode_sha256: Digest
    t0: Annotated[StrictInt, Field(ge=0)]
    t1: Annotated[StrictInt, Field(ge=0)]

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.t0 > self.t1:
            raise ValueError("t0 must precede t1")
        return self


class WorkMaterial(Model):
    file: Nonblank
    origin: Literal["original", "adapted", "constructed"]
    note: Nonblank


class WorkBrief(Model):
    id: Identifier
    family: Identifier
    title: Nonblank
    role: Nonblank
    goal: Nonblank
    recipient: Nonblank
    instruction: Nonblank
    difficulty_source: Difficulty
    test_point: Literal["first_decision", "full_delivery"] = "full_delivery"
    deliverables: list[Nonblank] = Field(min_length=1)
    materials: list[WorkMaterial] = Field(min_length=1)
    assumptions: list[Nonblank] = Field(default_factory=list)
    open_questions: list[Nonblank] = Field(default_factory=list)
    noted_at: AwareDatetime | None = None


class EpisodeReference(Model):
    harness: Nonblank
    trace_sha256: Digest
    episode_sha256: Digest


class WorkSource(Model):
    kind: Literal["reconstructed"]
    brief_sha256: Digest
    episodes: list[EpisodeReference]


class WorkSnapshot(Model):
    brief: WorkBrief
    episodes: list[EpisodeReference]
    materials: dict[str, Digest]
    candidate: dict[str, Digest]
    prepared_at: AwareDatetime


class WorkConfirmation(Model):
    snapshot: WorkSnapshot
    note: Nonblank
    confirmed_at: AwareDatetime


class UsageHistory(Model):
    disclosed_to: list[str] = Field(default_factory=list)
    purposes: list[str] = Field(default_factory=list)
    used_for_training_or_tuning: bool | None = None
    exclusive_until: AwareDatetime | None = None
    licensed_to: list[str] = Field(default_factory=list)


class Task(Model):
    tools: Literal["none", "sandboxed"] = "none"
    id: Identifier
    family: Identifier
    version: PositiveVersion
    test_point: Literal["first_decision", "full_delivery"]
    fidelity: Literal["full", "partial"]
    answerable_attested: StrictBool
    difficulty_source: Difficulty
    source: Source | WorkSource
    usage_history: UsageHistory
    noted_at: AwareDatetime
    first_validated_at: AwareDatetime | None
    scoring_eligible: StrictBool

    @property
    def eligible(self) -> bool:
        return (
            self.fidelity == "full"
            and self.answerable_attested
            and self.difficulty_source == "domain_judgment"
        )


class Anchor(Model):
    file: Nonblank
    quote: Nonblank


class EvidenceLocation(Model):
    file: Nonblank
    first_line: PositiveVersion
    last_line: PositiveVersion
    quote_sha256: Digest


class Criterion(Model):
    id: Identifier
    statement: Nonblank
    basis: Literal["hard_constraint", "org_convention", "personal_preference"]
    source_anchor: Anchor
    additional_anchors: list[Anchor] = Field(default_factory=list)
    defect_anchor: Anchor | None
    method: Literal["deterministic", "judged"]
    check: str | None
    weight: StrictInt
    clarifiable: StrictBool
    version: PositiveVersion
    validated: StrictBool
    drafted_after_reveal: StrictBool = False
    basis_available_at_t0: Availability | None = None
    claim_quote: Nonblank | None = None
    feedback_only: StrictBool = False

    @property
    def scored(self) -> bool:
        return not self.feedback_only and (
            not self.drafted_after_reveal or self.basis_available_at_t0 == "yes"
        )

    @property
    def anchors(self) -> list[Anchor]:
        return [self.source_anchor, *self.additional_anchors]

    def frozen_fields(self) -> dict[str, object]:
        # Keep the byte identity of a v0.2 criterion with one source.
        fields = self.model_dump(mode="json")
        if not self.additional_anchors:
            del fields["additional_anchors"]
        if self.claim_quote is None:
            del fields["claim_quote"]
        if not self.feedback_only:
            del fields["feedback_only"]
        return fields

    @model_validator(mode="after")
    def check_method(self) -> Self:
        if self.feedback_only and (
            self.basis != "personal_preference"
            or self.method != "judged"
            or self.weight != 0
            or self.claim_quote is not None
        ):
            raise ValueError(
                f"{self.id}: feedback_only requires a zero-weight judged "
                "personal preference without a claim_quote"
            )
        if self.claim_quote is not None and self.method != "judged":
            raise ValueError(f"{self.id}: claim_quote requires a judged criterion")
        if self.method == "deterministic" and not self.check:
            raise ValueError(f"{self.id}: deterministic criterion requires a check")
        if self.method == "judged" and self.check is not None:
            raise ValueError(f"{self.id}: judged criterion must set check to null")
        return self


criteria_schema = TypeAdapter(list[Criterion])
