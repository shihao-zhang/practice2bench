from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .judge import CodexJudge, FakeJudge
from .service import verify_task


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "verify", help="Score an artifact using a frozen task pack"
    )
    parser.add_argument("task", type=Path)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("--judge", choices=("codex", "fake"), default="codex")
    parser.add_argument(
        "--trust-checks",
        action="store_true",
        help="Allow this external pack's Python checks to execute with your user permissions",
    )
    parser.add_argument(
        "--plan", action="store_true", help="List judge transfers without scoring"
    )
    parser.set_defaults(handler=handle)


def handle(args: argparse.Namespace) -> dict[str, Any]:
    judge = FakeJudge.for_task(args.task) if args.judge == "fake" else CodexJudge()
    return verify_task(
        args.task, args.artifacts, judge, plan=args.plan, trust_checks=args.trust_checks
    )
