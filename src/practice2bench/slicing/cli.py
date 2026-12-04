from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from .core import attest, freeze


def slice_command(args: argparse.Namespace) -> dict[str, Any]:
    if args.source == "attest":
        if args.slice_dir is None:
            raise ValueError("usage: p2b slice attest <slice-dir>")
        return attest(args.slice_dir)
    if args.slice_dir is not None or None in (
        args.t0,
        args.t1,
        args.test_point,
        args.out,
    ):
        raise ValueError(
            "slice requires an episode, --t0, --t1, --test-point and --out"
        )
    return freeze(
        Path(args.source),
        args.t0,
        args.t1,
        args.materials,
        args.final,
        args.test_point,
        args.out,
    )


def register(subparsers: argparse._SubParsersAction[Any]) -> None:
    parser = subparsers.add_parser(
        "slice",
        help="Freeze a decision interval, or explicitly attest its answerability",
        epilog="To record expert confirmation: p2b slice attest <slice-dir>",
    )
    parser.add_argument("source", metavar="EPISODE|attest")
    parser.add_argument(
        "slice_dir", nargs="?", type=Path, help="existing slice when attesting"
    )
    parser.add_argument("--t0", type=int)
    parser.add_argument("--t1", type=int)
    parser.add_argument(
        "--materials", nargs="+", action="extend", default=[], type=Path
    )
    parser.add_argument("--final", nargs="+", action="extend", default=[], type=Path)
    parser.add_argument("--test-point", choices=["first_decision", "full_delivery"])
    parser.add_argument("--out", type=Path)
    parser.set_defaults(handler=slice_command)
