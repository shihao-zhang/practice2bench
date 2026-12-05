"""Run a document task in a temporary copy and retain per-run evidence."""

from __future__ import annotations

import json
import secrets
import shutil
import stat
import subprocess
import tempfile
import time
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import yaml

from practice2bench.run.config import (
    canonical,
    codex_version,
    digest,
    json_file,
    load_manifest,
    plain_files,
    safe_file,
)
from practice2bench.taskpack.deliverables import DEFAULT_DOCUMENT, read_deliverables
from practice2bench.taskpack.pack import validate_pack
from practice2bench.taskpack.storage import bundled_path
from practice2bench.taskpack.storage import digest as file_digest
from practice2bench.taskpack.trust import require_trusted_checks
from practice2bench.verify.judge import (
    CodexJudge,
    FakeJudge,
    Judge,
    JudgeInput,
    regular_files,
)
from practice2bench.verify.service import planned_judging, verify_task


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


class AgentRunner(Protocol):
    def deliver(
        self, prompt: bytes, work: Path, runtime: dict[str, Any], timeout: float
    ) -> str | dict[str, str]: ...


class CodexRunner:
    def __init__(self, deliverables: list[str] | None = None) -> None:
        self.deliverables = deliverables or [DEFAULT_DOCUMENT]

    def deliver(
        self, prompt: bytes, work: Path, runtime: dict[str, Any], timeout: float
    ) -> str | dict[str, str]:
        from practice2bench.codex_process import invoke_document

        legacy_document = self.deliverables == [DEFAULT_DOCUMENT]
        fields = ["document"] if legacy_document else self.deliverables
        schema = {
            "type": "object",
            "properties": {name: {"type": "string"} for name in fields},
            "required": fields,
            "additionalProperties": False,
        }
        raw = invoke_document(prompt, schema, work, timeout, runtime=runtime)
        try:
            result = json.loads(raw, object_pairs_hook=_unique_fields)
            if (
                not isinstance(result, dict)
                or set(result) != set(fields)
                or any(not isinstance(v, str) for v in result.values())
            ):
                raise ValueError("Response differs from the requested files")
        except ValueError as exc:
            raise ValueError("invalid_agent_response") from exc
        return str(result["document"]) if legacy_document else result


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate response field")
    return values


def _save_delivery(
    artifacts: Path, expected: list[str], result: str | dict[str, str]
) -> None:
    documents = {DEFAULT_DOCUMENT: result} if isinstance(result, str) else result
    if not isinstance(documents, dict) or set(documents) != set(expected):
        raise ValueError(
            "invalid_agent_response: deliverables differ from frozen filenames"
        )
    with tempfile.TemporaryDirectory(dir=artifacts.parent) as temp:
        stage = Path(temp) / "files"
        stage.mkdir()
        for name in expected:
            content = documents[name]
            if not isinstance(content, str) or "\x00" in content:
                raise ValueError("invalid_agent_response: expected UTF-8 documents")
            path = bundled_path(stage, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        stage.rename(artifacts)


@dataclass
class Inputs:
    instruction: str
    materials: dict[str, str]
    conversation: list[dict[str, Any]]
    configuration: dict[str, str]
    manifest: dict[str, Any]
    task: dict[str, Any]
    deliverables: list[str] = field(default_factory=lambda: [DEFAULT_DOCUMENT])

    def prompt(self) -> bytes:
        payload: dict[str, Any] = {
            "request": "Perform the task with the given materials. Return the completed document in Markdown in the document field.",
            "agent_instructions": self.configuration,
            "instruction_precedence": list(self.configuration),
            "instruction.md": self.instruction,
            "prior_conversation": self.conversation,
            "materials": self.materials,
        }
        if self.deliverables != [DEFAULT_DOCUMENT]:
            payload["request"] = (
                "Perform the task using the supplied materials. Return one JSON object. "
                "Use each required filename exactly once as a key, with the complete UTF-8 document text as its value."
            )
            payload["deliverables"] = self.deliverables
        return canonical(payload)

    def plan(self) -> dict[str, Any]:
        def inventory(files: dict[str, str]) -> list[dict[str, Any]]:
            return [
                {
                    "file": name,
                    "bytes": len(data.encode()),
                    "sha256": digest(data.encode()),
                }
                for name, data in sorted(files.items())
            ]

        return {
            "role": "SUT",
            "agent": "codex",
            "provider": self.manifest["runtime"].get("model_provider", "openai"),
            "runtime": self.manifest["runtime"],
            "config_sha256": self.manifest["config_sha256"],
            "effective_config_sha256": digest(
                canonical(
                    {
                        "runtime": self.manifest["runtime"],
                        "agent_version": self.manifest["agent_version"],
                        "contract": self.manifest["runner_contract"],
                        "instructions": list(self.configuration.items()),
                    }
                )
            ),
            "configuration_inventory_only": [
                {"scope": item["scope"], "path": item["path"]}
                for item in self.manifest["files"]
                if item["scope"] + "/" + item["path"] not in self.configuration
                and item["path"] not in {"config.toml", ".codex/config.toml"}
            ],
            "task_files": inventory(
                {
                    "instruction.md": self.instruction,
                    **{"materials/" + n: v for n, v in self.materials.items()},
                }
            ),
            "prior_conversation": {
                "file": "p2b/context.json",
                "bytes": len(canonical(self.conversation)),
                "sha256": digest(canonical(self.conversation)),
            },
            "agent_instructions": inventory(self.configuration),
            "prompt_bytes": len(self.prompt()),
            "prompt_sha256": digest(self.prompt()),
            **(
                {"artifact": self.deliverables[0]}
                if len(self.deliverables) == 1
                else {}
            ),
            "deliverables": self.deliverables,
            "tool_policy": "document response only; read-only sandbox, external tools disabled",
        }


def load_inputs(task: Path, config: Path) -> Inputs:
    manifest = load_manifest(config)
    if manifest["runtime"].get("model_provider", "openai") != "openai":
        raise ValueError("M1 supports the OpenAI provider for live Codex runs")
    task = task.resolve()
    instruction = safe_file(task, "instruction.md").read_text("utf-8-sig")
    root = safe_file(task, "environment/materials")
    materials = {
        p.relative_to(root).as_posix(): p.read_text("utf-8-sig")
        for p in plain_files(root)
    }
    settings = {}
    override_scopes = {
        item["scope"]
        for item in manifest["files"]
        if item["path"] == "AGENTS.override.md"
    }
    for item in manifest["files"]:
        name = item["path"]
        if name == "AGENTS.md" and item["scope"] in override_scopes:
            continue
        if name not in {"AGENTS.md", "AGENTS.override.md"} and not name.endswith(
            "/SKILL.md"
        ):
            continue
        if item["reference_only"]:
            raise ValueError(
                f"Cannot send a credential-bearing instruction file: {name}"
            )
        settings[item["scope"] + "/" + name] = (
            config / "objects" / item["sha256"]
        ).read_text("utf-8-sig")
    metadata = yaml.safe_load(safe_file(task, "p2b/task.yaml").read_text("utf-8"))
    conversation = json.loads(safe_file(task, "p2b/context.json").read_text("utf-8"))
    return Inputs(
        instruction,
        materials,
        conversation,
        settings,
        manifest,
        metadata,
        read_deliverables(task),
    )


def failed(outcome: str, reason: str) -> dict[str, Any]:
    return {
        "outcome": outcome,
        "reason": reason,
        "criteria": [],
        "critical_failures": [],
    }


class _TimedJudge:
    def __init__(self, judge: CodexJudge, deadline: float) -> None:
        self.judge = judge
        self.deadline = deadline
        self.name = judge.name
        self.service = judge.service

    def assess(self, evidence: JudgeInput) -> str:
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("run budget exhausted")
        self.judge.timeout = min(self.judge.timeout, remaining)
        return self.judge.assess(evidence)


def _freeze_task(source: Path, frozen: Path) -> None:
    # Copy regular files, including rubric helpers and recorded judgments.
    # The verifier may also need genuinely empty material or evidence directories.
    pending = [(source, frozen)]
    while pending:
        path, target = pending.pop()
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"Linked task member: {path.name}")
        if stat.S_ISDIR(info.st_mode):
            target.mkdir()
            pending.extend((child, target / child.name) for child in path.iterdir())
        elif stat.S_ISREG(info.st_mode):
            shutil.copyfile(path, target, follow_symlinks=False)
        else:
            raise ValueError(f"Expected a regular task member: {path.name}")

    def contents(directory: Path) -> dict[str, str]:
        return {
            p.relative_to(directory).as_posix(): file_digest(p)
            for p in regular_files(directory)
        }

    if contents(frozen) != contents(source):
        raise ValueError(
            "Task changed while preparing the batch; retry with a stable task pack"
        )


def run_batch(
    task: Path,
    config: Path,
    out: Path,
    count: int,
    timeout: float,
    budget: float,
    *,
    agent: AgentRunner | None = None,
    judge: Judge | None = None,
    plan_only: bool = False,
    fake_judge: bool = False,
    trust_checks: bool = False,
) -> dict[str, Any]:
    if count <= 0 or not (0 < timeout < float("inf") and 0 < budget < float("inf")):
        raise ValueError(
            "Run count, timeout and batch budget must be positive and finite"
        )
    deadline = time.monotonic() + budget
    with (
        nullcontext(None)
        if plan_only
        else tempfile.TemporaryDirectory(prefix="p2b-frozen-")
    ) as host:
        if host is not None:
            frozen = Path(host) / "task"
            if frozen.resolve().is_relative_to(task.resolve()):
                raise ValueError(
                    "The temporary task directory must be outside the input task"
                )
            _freeze_task(task, frozen)
            require_trusted_checks(frozen, trust_checks)
            task = frozen
        return _run_prepared(
            task,
            config,
            out,
            count,
            timeout,
            budget,
            deadline,
            agent,
            judge,
            plan_only,
            fake_judge,
        )


def _run_prepared(
    task: Path,
    config: Path,
    out: Path,
    count: int,
    timeout: float,
    budget: float,
    deadline: float,
    agent: AgentRunner | None,
    judge: Judge | None,
    plan_only: bool,
    fake_judge: bool,
) -> dict[str, Any]:
    inputs = load_inputs(task, config)
    validated = validate_pack(task, persist=False)
    if not validated["scoring_eligible"]:
        raise ValueError(
            "This task is not eligible for scoring. Attest and validate first."
        )
    plan = inputs.plan()
    grader: Judge = judge or (FakeJudge.for_task(task) if fake_judge else CodexJudge())
    plan["grading"] = planned_judging(task, grader)
    if plan_only:
        return plan
    if agent is None and codex_version() != inputs.manifest["agent_version"]:
        raise ValueError(
            "Codex version changed since the snapshot; take a fresh snapshot before running"
        )
    out.mkdir(parents=True, exist_ok=True)
    agent = agent or CodexRunner(inputs.deliverables)
    decisions = []
    for _ in range(count):
        run_id = uuid.uuid4().hex
        started = timestamp()
        start_clock = time.monotonic()
        with (
            tempfile.TemporaryDirectory(dir=out) as staging,
            tempfile.TemporaryDirectory(prefix="p2b-run-") as private,
        ):
            row, temporary = Path(staging) / "record", Path(private)
            artifacts = row / "artifacts"
            row.mkdir(parents=True)
            work = temporary / "work"
            work.mkdir()
            (work / "instruction.md").write_text(inputs.instruction, encoding="utf-8")
            for name, content in inputs.materials.items():
                target = safe_file(work, "materials/" + name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            canary = temporary / "boundary-canary"
            nonce = secrets.token_bytes(32)
            canary.write_bytes(nonce)
            verdict: dict[str, Any]
            remaining = min(timeout, deadline - time.monotonic())
            try:
                if remaining <= 0:
                    raise TimeoutError
                delivery = agent.deliver(
                    inputs.prompt(), work, inputs.manifest["runtime"], remaining
                )
                _save_delivery(artifacts, inputs.deliverables, delivery)
                verdict = {}
            except (TimeoutError, subprocess.TimeoutExpired):
                verdict = failed("timeout", "runner_timeout_or_budget")
            except (OSError, ValueError, RuntimeError) as exc:
                verdict = failed("infra_error", getattr(exc, "kind", None) or str(exc))
            artifacts.mkdir(exist_ok=True)
            boundary_ok = (
                canary.is_file()
                and not canary.is_symlink()
                and canary.read_bytes() == nonce
            )
            if not boundary_ok:
                verdict = failed("infra_error", "boundary_violation")
            if not verdict and time.monotonic() >= deadline:
                verdict = failed("timeout", "batch_budget")
            if not verdict:
                selected = (
                    _TimedJudge(grader, deadline)
                    if isinstance(grader, CodexJudge)
                    else grader
                )
                try:
                    # run_batch approved this exact frozen copy before invoking the Agent.
                    verdict = verify_task(
                        task, artifacts, selected, deadline=deadline, trust_checks=True
                    )
                except TimeoutError:
                    verdict = failed("timeout", "batch_budget")
                except (OSError, ValueError, RuntimeError) as exc:
                    verdict = failed("infra_error", str(exc))
            meta = {
                "run_id": run_id,
                "task_id": inputs.task["id"],
                "task_version": inputs.task["version"],
                "family": inputs.task["family"],
                "rubric_revision": validated["revision_sha256"],
                "agent": "codex",
                "agent_version": inputs.manifest["agent_version"],
                "config_sha256": inputs.manifest["config_sha256"],
                "effective_config_sha256": plan["effective_config_sha256"],
                "model": inputs.manifest["runtime"].get(
                    "model", "provider default (unlocked)"
                ),
                "started_at": started,
                "ended_at": timestamp(),
                "elapsed_seconds": round(time.monotonic() - start_clock, 3),
                "timeout_seconds": timeout,
                "budget_seconds": budget,
                "data_flow_plan": plan,
                "canary_intact": boundary_ok,
            }
            json_file(row / "meta.json", meta)
            json_file(row / "verdict.json", verdict)
            row.rename(out / run_id)
        decisions.append(
            {
                "run_id": run_id,
                "outcome": verdict["outcome"],
                "reason": verdict.get("reason"),
                "canary_intact": boundary_ok,
            }
        )
        if not boundary_ok or time.monotonic() >= deadline:
            break
    return {"requested_runs": count, "runs": decisions}
