"""Register pack and author subcommands."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from practice2bench.resources import resource

from .author import author_context, reveal
from .coverage import calibrate
from .pack import init_pack, validate_pack
from .review import resolve_task
from .transcript import audit_transcript
from .work import author_status, confirm_work, prepare_work


def _guide(args: argparse.Namespace) -> dict[str, Any] | str:
    if args.schema:
        from .models import WorkBrief, criteria_schema

        return (
            WorkBrief.model_json_schema()
            if args.schema == "brief"
            else criteria_schema.json_schema()
        )
    name = (
        "examples/repair-handoff/brief.yaml"
        if args.example
        else "skills/p2b-author/SKILL.md"
    )
    text = resource(name).read_text(encoding="utf-8")
    return {"resource": name, "text": text} if args.json else text


def _prepare(args: argparse.Namespace) -> dict[str, Any]:
    return prepare_work(
        args.brief,
        args.materials,
        args.out,
        episodes=args.episode,
        final=args.final,
        plan=args.plan,
    )


def _confirm(args: argparse.Namespace) -> dict[str, Any]:
    return confirm_work(args.work, args.out, args.digest, args.note)


def _status(args: argparse.Namespace) -> dict[str, Any]:
    return author_status(args.folder)


def _init(args: argparse.Namespace) -> dict[str, Any]:
    return init_pack(args.slice_dir, args.out, args.id, args.family, args.noted_at)


def _validate(args: argparse.Namespace) -> dict[str, Any]:
    return validate_pack(args.task_dir)


def _context(args: argparse.Namespace) -> dict[str, Any]:
    return author_context(
        args.task_dir,
        plan=args.plan,
        recipient=args.recipient,
        include_materials=args.include_materials,
        interview=args.interview,
    )


def _reveal(args: argparse.Namespace) -> dict[str, Any]:
    return reveal(args.task_dir, args.slice)


def _audit(args: argparse.Namespace) -> dict[str, Any]:
    return audit_transcript(
        args.task_dir, args.transcript, format=args.format, harness=args.harness
    )


def _calibrate(args: argparse.Namespace) -> dict[str, Any]:
    return calibrate(
        args.task_dir,
        judge=args.judge,
        trust_checks=args.trust_checks,
        adjacent=args.adjacent_task,
        side=args.adjacent_side,
        plan=args.plan,
    )


def _review(args: argparse.Namespace) -> dict[str, Any]:
    return resolve_task(args.task_dir, args.resolve)


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    pack = subparsers.add_parser(
        "pack", help="Create and validate a self-contained task"
    )
    actions = pack.add_subparsers(required=True, dest="pack_command")
    init = actions.add_parser(
        "init", help="Initialize a blinded task from a frozen slice"
    )
    init.add_argument("slice_dir", type=Path)
    init.add_argument("--id", required=True)
    init.add_argument("--family", required=True)
    init.add_argument("--out", type=Path, required=True)
    init.add_argument(
        "--noted-at", help="Time the expert noted the incident, including UTC offset"
    )
    init.set_defaults(handler=_init)
    validate = actions.add_parser(
        "validate", help="Check evidence and freeze the rubric revision"
    )
    validate.add_argument("task_dir", type=Path)
    validate.set_defaults(handler=_validate)
    sample_check = actions.add_parser(
        "calibrate", help="Measure which samples exercised each criterion"
    )
    sample_check.add_argument("task_dir", type=Path)
    sample_check.add_argument(
        "--judge",
        metavar="HARNESS:MODEL|fake",
        help="Choose an independent judge or local replay",
    )
    sample_check.add_argument(
        "--plan", action="store_true", help="Preview the per-sample judge disclosures"
    )
    sample_check.add_argument(
        "--trust-checks",
        action="store_true",
        help="Allow the selected packs' Python checks to execute",
    )
    sample_check.add_argument(
        "--adjacent-task",
        type=Path,
        help="Explicitly include a distinct adjacent pack in the same family",
    )
    sample_check.add_argument(
        "--adjacent-side",
        choices=("inside", "outside"),
        default="inside",
        help="Which adjacent sample to assess",
    )
    sample_check.set_defaults(handler=_calibrate)
    task = subparsers.add_parser(
        "task", help="Record an expert's decision on a suspect task"
    )
    review = task.add_subparsers(required=True, dest="task_command").add_parser(
        "review", help="Resolve a reviewed task revision"
    )
    review.add_argument("task_dir", type=Path)
    review.add_argument(
        "--resolve", required=True, help="Record your findings and decision"
    )
    review.set_defaults(handler=_review)
    author = subparsers.add_parser("author", help="Conduct a blind expert interview")
    actions = author.add_subparsers(required=True, dest="author_command")
    guide = actions.add_parser(
        "guide", help="Print the authoring Skill, a synthetic brief or a JSON schema"
    )
    guide_mode = guide.add_mutually_exclusive_group()
    guide_mode.add_argument(
        "--example", action="store_true", help="Print a complete synthetic brief"
    )
    guide_mode.add_argument(
        "--schema", choices=("brief", "criteria"), help="Print an authoring schema"
    )
    guide.set_defaults(handler=_guide)
    prepare = actions.add_parser(
        "prepare", help="Stage an assignment from explicitly named materials"
    )
    prepare.add_argument("brief", type=Path, help="Work brief in YAML or JSON")
    prepare.add_argument(
        "--materials", type=Path, required=True, help="Root for named UTF-8 inputs"
    )
    prepare.add_argument(
        "--episode",
        type=Path,
        action="append",
        default=[],
        help="Optional imported Episode (digest only, repeatable)",
    )
    prepare.add_argument("--final", type=Path, help="Private candidate directory")
    prepare.add_argument(
        "--out", type=Path, required=True, help="Fresh private work directory"
    )
    prepare.add_argument(
        "--plan",
        action="store_true",
        help="Inspect the local inventory without writing",
    )
    prepare.set_defaults(handler=_prepare)
    confirm = actions.add_parser(
        "confirm",
        help="Record the expert's confirmation of the work and its answerability",
    )
    confirm.add_argument("work", type=Path)
    confirm.add_argument("--digest", required=True, help="Digest of the reviewed work")
    confirm.add_argument(
        "--note",
        required=True,
        help="Expert's explicit confirmation of the domain decision and materials",
    )
    confirm.add_argument(
        "--out", required=True, type=Path, help="Fresh private task directory"
    )
    confirm.set_defaults(handler=_confirm)
    status = actions.add_parser(
        "status", help="Resume a work brief or task without opening its solution"
    )
    status.add_argument("folder", type=Path)
    status.set_defaults(handler=_status)
    context = actions.add_parser(
        "context", help="Show the material available at this interview stage"
    )
    context.add_argument("task_dir", type=Path)
    context.add_argument(
        "--interview",
        action="store_true",
        help="Blind handoff with interview prompts, omitting evaluated answers and later events",
    )
    context.add_argument(
        "--include-materials",
        action="store_true",
        help="Include frozen UTF-8 material text for a separate blind interview",
    )
    context.add_argument(
        "--plan", action="store_true", help="List disclosures without their contents"
    )
    context.add_argument(
        "--recipient",
        default="authoring Agent (stdout; provider configured by the caller)",
        help="Identify the actual Agent/service that will receive stdout",
    )
    context.set_defaults(handler=_context)
    opening = actions.add_parser(
        "reveal", help="Record the expert's reveal and copy the candidate"
    )
    opening.add_argument("task_dir", type=Path)
    opening.add_argument(
        "--slice", type=Path, help="Original slice if the task has moved"
    )
    opening.set_defaults(handler=_reveal)
    audit = actions.add_parser(
        "audit-transcript",
        help="Audit session B's pre-reveal text against candidate fingerprints",
    )
    audit.add_argument("task_dir", type=Path)
    audit.add_argument("transcript", type=Path)
    audit.add_argument("--format", choices=["auto", "text", "jsonl"], default="auto")
    audit.add_argument(
        "--harness", help="read a native transcript using this harness's importer"
    )
    audit.set_defaults(handler=_audit)
