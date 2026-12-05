"""Configuration and run commands."""

import argparse
import os
from pathlib import Path
from typing import Any

from practice2bench.run.config import discover_roots, restore, snapshot
from practice2bench.run.service import run_batch


def _config(args: argparse.Namespace) -> dict[str, Any]:
    if args.operation == "snapshot":
        return snapshot(args.out, args.home, args.project, args.user_root)
    return restore(
        args.directory, discover_roots(args.home, args.project, args.user_root)
    )


def _run(args: argparse.Namespace) -> dict[str, Any]:
    return run_batch(
        args.task,
        args.config,
        args.out,
        args.runs,
        args.timeout,
        args.budget,
        plan_only=args.plan,
        fake_judge=args.judge == "fake",
        trust_checks=args.trust_checks,
    )


def register(subparsers: Any) -> None:
    config = subparsers.add_parser(
        "config", help="inventory or restore Codex configuration"
    )
    actions = config.add_subparsers(dest="operation", required=True)
    snap = actions.add_parser(
        "snapshot", help="snapshot effective configuration sources"
    )
    snap.add_argument("--out", type=Path, required=True)
    snap.add_argument("--agent", choices=["codex"], default="codex")
    restore_cmd = actions.add_parser(
        "restore", help="restore a snapshot to the selected roots"
    )
    restore_cmd.add_argument("directory", type=Path)
    for cmd in (snap, restore_cmd):
        cmd.add_argument(
            "--home",
            type=Path,
            default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")),
            help="Codex configuration directory",
        )
        cmd.add_argument(
            "--project",
            type=Path,
            default=Path.cwd(),
            help="working directory for project configuration",
        )
        cmd.add_argument(
            "--user-root", type=Path, help="user root for .agents/skills discovery"
        )
        cmd.set_defaults(handler=_config)
    run = subparsers.add_parser(
        "run", help="run Codex on a task and retain per-run evidence"
    )
    run.add_argument("task", type=Path)
    run.add_argument(
        "--trust-checks",
        action="store_true",
        help="Allow this external pack's Python checks to execute with your user permissions",
    )
    run.add_argument("--agent", choices=["codex"], default="codex")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--runs", type=int, default=1)
    run.add_argument(
        "--timeout", type=float, default=120, help="wall seconds per SUT call"
    )
    run.add_argument(
        "--budget", type=float, default=600, help="wall seconds for the complete batch"
    )
    run.add_argument("--out", type=Path, default=Path("runs"))
    run.add_argument(
        "--plan",
        action="store_true",
        help="list inputs and destination without execution",
    )
    run.add_argument("--judge", choices=["codex", "fake"], default="codex")
    run.set_defaults(handler=_run)
