"""Local pilot entries contain opaque references, never answer text."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from practice2bench.taskpack.deliverables import read_deliverables
from practice2bench.taskpack.handoff import export_pack, inspect_export
from practice2bench.taskpack.pack import validate_pack
from practice2bench.taskpack.samples import sample_digest
from practice2bench.taskpack.storage import bundled_path, load_json, tree
from practice2bench.taskpack.submission import Rationale

from .pilot import Entry, report


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "pilot", help="Track private expert effort and independently retested families"
    )
    actions = parser.add_subparsers(required=True, dest="pilot_command")
    schema = actions.add_parser(
        "schema", help="Show the JSON schema for a private pilot record"
    )
    schema.set_defaults(handler=lambda _: Entry.model_json_schema())
    add = actions.add_parser(
        "record",
        help="Start an unconfirmed private record, including for an abandoned assignment",
    )
    add.add_argument("--id", required=True, help="Unique local assignment code")
    add.add_argument("--workflow", required=True, choices=["usual", "assisted"])
    add.add_argument("--task", type=Path, help="Frozen task to bind to the record")
    add.add_argument("--solver", type=Path, help="Solver export received by the peer")
    add.add_argument(
        "--answer", type=Path, help="Peer submission, hashed locally without copying"
    )
    add.add_argument(
        "--synthetic", action="store_true", help="Mark any practice entry as synthetic"
    )
    add.add_argument(
        "--out",
        type=Path,
        required=True,
        help="New private JSON file outside the inputs",
    )
    add.set_defaults(handler=_record)
    show = actions.add_parser(
        "report",
        help="Compare effort and verified family counts without pooling model scores",
    )
    show.add_argument(
        "entries", nargs="+", type=Path, help="Private pilot record files"
    )
    show.add_argument(
        "--runs",
        action="append",
        default=[],
        type=Path,
        help="Complete independent A/B run directory (repeatable)",
    )
    show.add_argument(
        "--baseline-runs",
        action="append",
        default=[],
        type=Path,
        help="Earlier, separate A/A run directory (repeatable)",
    )
    show.set_defaults(handler=_report)


def _record(args: argparse.Namespace) -> dict[str, Any]:
    out: Path = args.out
    if out.exists() or out.is_symlink():
        raise ValueError("Choose a new private JSON file")
    if bool(args.solver) != bool(args.answer) or (args.solver and not args.task):
        raise ValueError("Supply --solver and --answer together with --task")
    for folder in (args.task, args.solver, args.answer):
        if folder and out.resolve().is_relative_to(folder.resolve()):
            raise ValueError("Keep the pilot record outside all input directories")
    entry = Entry(id=args.id, workflow=args.workflow, synthetic=args.synthetic)
    if args.task:
        task: Path = args.task
        frozen = validate_pack(task, persist=False)
        entry.task_id = frozen["id"]
        entry.family = frozen["family"]
        entry.pack_revision = frozen["revision_sha256"]
        note = bundled_path(task, "p2b/rationale.json")
        if note.is_file() and Rationale.model_validate(load_json(note)).synthetic:
            entry.synthetic = True
        if args.solver:
            checked = inspect_export(args.solver)
            if checked["audience"] != "solver":
                raise ValueError("Only the solver handoff is suitable for blind review")
            export_pack(
                task,
                out,
                "solver",
                plan=True,
                draft=checked["stage"] == "draft",
                expected=checked["manifest_sha256"],
            )
            members = dict(tree(args.answer))
            if set(members) != set(read_deliverables(task)) or any(
                p.stat().st_size == 0 for p in members.values()
            ):
                raise ValueError(
                    "Answer must contain the declared nonempty deliverables"
                )
            entry.solver_sha256 = checked["manifest_sha256"]
            entry.answer_sha256 = sample_digest(args.answer)
        if validate_pack(task, persist=False)["revision_sha256"] != entry.pack_revision:
            raise ValueError("Task changed while preparing the pilot entry")
    data = Entry.model_validate(entry.model_dump()).model_dump(mode="json")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return {
        "out": str(out),
        "entry": data,
        "next": "Confirm actual minutes, intake and peer evidence before pilot report",
    }


def _report(args: argparse.Namespace) -> dict[str, Any] | str:
    result = report(args.entries, args.baseline_runs, args.runs)
    if args.json:
        return result
    lines = [
        "合成试点演练" if result["synthetic"] else "机构试点记录",
        "仅描述所选记录。工时和机构决定由人提供，区分信号需有效的独立复测。",
    ]
    for key, label in (("usual", "原流程"), ("assisted", "助手流程")):
        row = result["workflows"][key]
        if not row["assignments"]:
            continue
        minutes = row["expert_minutes"]
        effort = f"专家投入 {minutes} 分钟" if minutes is not None else "工时待补"
        rate = row["confirmed_per_100h"]
        signal = (
            f"每百专家小时 {rate:g} 族" if rate is not None else "每百小时产出待核实"
        )
        lines.append(
            f"{label}　{row['assignments']} 份委托，{effort}，新增收录 {row['new_accepted_families']} 族，"
            f"复测有区分信号 {row['confirmed_families']} 族，{signal}"
        )
        if row["missing_minutes"]:
            lines.append("  待补工时　" + "、".join(row["missing_minutes"]))
    if result["shared_families"]:
        lines.append(
            "两组共有，单列不重复计入　" + "、".join(result["shared_families"])
        )
    for row in result["entries"]:
        if row["gaps"]:
            notes = [_GAPS.get(g, "需复核试验条件") for g in row["gaps"]]
            lines.append(f"{row['id']}　" + "，".join(dict.fromkeys(notes)))
    return "\n".join(lines)


_GAPS = {
    "decision_pending": "等待机构决定",
    "decision_rejected": "未收录",
    "decision_abandoned": "未成题",
    "missing_intake_evidence": "缺收录凭据",
    "missing_family": "题族待定",
    "unknown_novelty": "尚未对照存量题库",
    "existing_family": "已有题族",
    "shared_family": "两流程共有",
    "independent_review_unconfirmed": "同行独立试做未确认",
    "peer_pending": "同行复核未完成",
    "peer_disagreement": "同行分歧未解决",
    "peer_missing_evidence": "缺少作答依据",
    "peer_task_defect": "题目有缺陷",
    "missing_retest_review": "复测条件与失败原因待核实",
    "missing_retest": "尚未提供独立复测记录",
    "recorded_judge": "预录评审不能用于独立复测",
    "incomplete_judging": "评审不完整",
    "discarded_attempts": "有作废运行，保留全部记录",
    "pack_mismatch": "题族或冻结版本不符",
    "missing_baseline": "缺单独的 A/A 基线",
    "missing_comparison": "缺 A/B 复测",
    "unmatched_conditions": "模型之外的条件未对齐",
    "model_identity": "实际模型身份不足或发生变化",
    "incomparable_runs": "运行版本、先后或配置不可比",
    "insufficient_samples": "重复次数不足",
    "not_significant": "本次未观察到明确差异",
    "within_aa_spread": "差异未超出基线波动",
}
