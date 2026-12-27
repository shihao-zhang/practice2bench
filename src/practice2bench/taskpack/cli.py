"""Register pack and author subcommands."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from practice2bench.author_demo import CASES, demo
from practice2bench.resources import resource

from .author import author_context, reveal
from .coverage import calibrate
from .disclosure import Disclosure
from .handoff import export_pack, inspect_export
from .pack import init_pack, validate_pack
from .preflight import preflight, review_submission
from .review import resolve_task
from .transcript import audit_transcript
from .triage import triage
from .work import author_status, confirm_work, prepare_work


def _guide(args: argparse.Namespace) -> dict[str, Any] | str:
    if args.case and not args.example:
        raise ValueError("Use --case with --example")
    if args.schema:
        from .models import WorkBrief, criteria_schema
        from .submission import Rationale

        if args.schema == "rationale":
            return Rationale.model_json_schema()
        if args.schema == "disclosure":
            return Disclosure.model_json_schema()

        return (
            WorkBrief.model_json_schema()
            if args.schema == "brief"
            else criteria_schema.json_schema()
        )
    name = (
        f"examples/{CASES[args.case or 'diligence']}/brief.yaml"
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


def _demo(args: argparse.Namespace) -> dict[str, Any] | str:
    result = demo(args.out, case=args.case, variant=args.variant)
    if args.json:
        return result
    return (
        "合成演练已完成 · 等待人工复核\n"
        "请先看委托和材料，记下你的判断，再比较答卷和复核记录。\n"
        f"请打开本机审题页 {result['html']}\n"
        "仅离线重放，未调用模型、批准或提交题目。"
    )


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
        args.task_dir,
        args.transcript,
        format=args.format,
        harness=args.harness,
        session_id=args.session_id,
        author_session_id=args.author_session_id,
        disclosure=args.disclosure,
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
    return resolve_task(
        args.task_dir, args.resolve, decision=args.decision, criteria=args.criterion
    )


def _triage(args: argparse.Namespace) -> dict[str, Any]:
    return triage(
        args.task_dir,
        seed=args.seed,
        reveal=args.reveal,
        plan=args.plan,
        digest=args.digest,
    )


def _preflight(args: argparse.Namespace) -> dict[str, Any]:
    report = preflight(args.task_dir)
    if args.html is not None:
        from .review_page import save_report

        save_report(args.task_dir, report, args.html)
        report["html"] = str(args.html)
    return report


def _submission(args: argparse.Namespace) -> dict[str, Any]:
    return review_submission(
        args.task_dir, args.decision, args.digest, args.note, args.criterion
    )


def _export(args: argparse.Namespace) -> dict[str, Any]:
    return export_pack(
        args.task_dir,
        args.out,
        args.audience,
        draft=args.draft,
        plan=args.plan,
        expected=args.digest,
    )


def _inspect(args: argparse.Namespace) -> dict[str, Any]:
    return inspect_export(args.directory, args.digest)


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
    pre = actions.add_parser(
        "preflight",
        help="Review a frozen task and existing evidence without running any checks",
    )
    pre.add_argument("task_dir", type=Path)
    pre.add_argument(
        "--html",
        type=Path,
        help="Write a new private Chinese review page outside the task",
    )
    pre.set_defaults(handler=_preflight)
    sample_review = actions.add_parser(
        "triage", help="Review numbered answers before revealing calibration evidence"
    )
    sample_review.add_argument("task_dir", type=Path)
    sample_review.add_argument("--seed", help="Reuse the random seed from the plan")
    mode = sample_review.add_mutually_exclusive_group()
    mode.add_argument(
        "--plan", action="store_true", help="Show counts and sizes only (default)"
    )
    mode.add_argument(
        "--digest", help="Show the numbered answers from the approved plan"
    )
    mode.add_argument(
        "--reveal", metavar="DIGEST", help="Reveal evidence after the expert responds"
    )
    sample_review.set_defaults(handler=_triage)
    review = actions.add_parser(
        "review", help="Record an explicit human decision on a preflight digest"
    )
    review.add_argument("task_dir", type=Path)
    review.add_argument(
        "--decision", required=True, choices=("return", "revise", "approve")
    )
    review.add_argument(
        "--digest", required=True, help="Digest from the reviewed preflight"
    )
    review.add_argument(
        "--note",
        required=True,
        help="Human decision or author's response, kept private",
    )
    review.add_argument(
        "--criterion", help="Optional criterion ID the decision concerns"
    )
    review.set_defaults(handler=_submission)
    export = actions.add_parser(
        "export", help="Prepare one local solver or reviewer directory"
    )
    export.add_argument("task_dir", type=Path)
    export.add_argument("--audience", choices=("solver", "reviewer"), required=True)
    export.add_argument(
        "--draft",
        action="store_true",
        help="Produce an explicitly unapproved trial or review copy",
    )
    export.add_argument(
        "--out", type=Path, required=True, help="New directory outside the task"
    )
    export.add_argument(
        "--plan",
        action="store_true",
        help="Preview the complete file list and hashes without writing",
    )
    export.add_argument(
        "--digest", help="Require the manifest SHA-256 returned by --plan"
    )
    export.set_defaults(handler=_export)
    inspect = actions.add_parser(
        "inspect", help="Check a local handoff against its manifest without running it"
    )
    inspect.add_argument("directory", type=Path)
    inspect.add_argument(
        "--digest",
        help="Expected manifest SHA-256 from a separately obtained plan or receipt",
    )
    inspect.set_defaults(handler=_inspect)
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
    review.add_argument(
        "--decision",
        choices=("genuine_difficulty", "task_defect", "reviewed"),
        default="reviewed",
        help="Record a persistent decision on this revision, or clear existing runs only",
    )
    review.add_argument(
        "--criterion",
        action="append",
        help="Limit a difficulty decision to the specified failing criteria (repeatable)",
    )
    review.set_defaults(handler=_review)
    author = subparsers.add_parser("author", help="Conduct a blind expert interview")
    actions = author.add_subparsers(required=True, dest="author_command")
    demo = actions.add_parser(
        "demo", help="Replay one entirely synthetic review and revision offline"
    )
    demo.add_argument(
        "--out",
        type=Path,
        help="New local directory, defaults to a fresh run under runs/",
    )
    demo.add_argument(
        "--case",
        choices=tuple(CASES),
        default="diligence",
        help="Commercial diligence (default), research review or legacy repair",
    )
    demo.add_argument(
        "--variant",
        action="store_true",
        help="Change just the contract evidence or the research claim",
    )
    demo.set_defaults(handler=_demo)
    guide = actions.add_parser(
        "guide", help="Print the authoring Skill, a synthetic brief or a JSON schema"
    )
    guide.add_argument(
        "--case", choices=tuple(CASES), help="Choose the brief shown by --example"
    )
    guide_mode = guide.add_mutually_exclusive_group()
    guide_mode.add_argument(
        "--example", action="store_true", help="Print a complete synthetic brief"
    )
    guide_mode.add_argument(
        "--schema",
        choices=("brief", "criteria", "rationale", "disclosure"),
        help="Print an authoring schema",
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
    audit.add_argument(
        "--disclosure",
        type=Path,
        help="Private record of prior prompts, first answer and criterion sources",
    )
    audit.add_argument("--format", choices=["auto", "text", "jsonl"], default="auto")
    audit.add_argument(
        "--harness", help="read a native transcript using this harness's importer"
    )
    audit.add_argument(
        "--session-id",
        help="Optional session B identifier, stored only as a local digest",
    )
    audit.add_argument(
        "--author-session-id",
        help="Compare a session A identifier with --session-id, retaining digests only",
    )
    audit.set_defaults(handler=_audit)
