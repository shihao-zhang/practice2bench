from __future__ import annotations

import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pydantic import ValidationError

from practice2bench.harness.base import CapabilityUnavailable, TraceImporter
from practice2bench.harness.cli import harness_name, selection
from practice2bench.harness.registry import get_harness

from .models import Episode, FileEffect, Intervention, Message


def parse_episode(data: bytes) -> Episode:
    try:
        return Episode.model_validate_json(data)
    except ValidationError as error:
        location = ".".join(map(str, error.errors(include_input=False)[0]["loc"]))
        raise ValueError(f"invalid episode at {location or 'root'}") from None


def import_session(args: argparse.Namespace) -> dict[str, Any]:
    source, out = Path(args.session_file), Path(args.out)
    if source.resolve() == out.resolve():
        raise ValueError("output must differ from the session file")
    harness = get_harness(harness_name(args))
    if not isinstance(harness, TraceImporter):
        raise CapabilityUnavailable(f"{harness.name} cannot import traces")
    episode = harness.import_trace(source)
    out.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=out.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_bytes((episode.model_dump_json(indent=2) + "\n").encode("utf-8"))
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    return episode.summary()


def show(args: argparse.Namespace) -> dict[str, Any]:
    episode = parse_episode(Path(args.episode).read_bytes())
    result: dict[str, Any] = dict(episode.summary())
    if not 0 <= args.preview_chars <= 240 or (args.preview_chars and not args.timeline):
        raise ValueError("Use --timeline with --preview-chars between 0 and 240")
    if args.timeline:
        rows = []
        for event in episode.events:
            item: dict[str, Any] = {"seq": event.seq, "kind": event.kind}
            if event.ts is not None:
                item["at"] = event.ts.isoformat()
            if isinstance(event, FileEffect):
                item["op"] = event.op
                if args.preview_chars:
                    item["preview"] = event.path[: args.preview_chars]
            elif args.preview_chars and isinstance(event, (Message, Intervention)):
                item["preview"] = " ".join(event.text.split())[: args.preview_chars]
            rows.append(item)
        result["timeline"] = rows
    return result


def register(subparsers: argparse._SubParsersAction[Any]) -> None:
    parser = subparsers.add_parser(
        "import", help="Convert an explicitly selected trace to an Episode"
    )
    parser.add_argument("session_file", type=Path)
    selection(parser)
    parser.add_argument("--out", required=True, type=Path)
    parser.set_defaults(handler=import_session)
    episode = subparsers.add_parser("episode", help="Inspect an imported Episode")
    commands = episode.add_subparsers(required=True)
    summary = commands.add_parser(
        "show", help="Show counts without displaying message contents"
    )
    summary.add_argument("episode", type=Path)
    summary.add_argument(
        "--timeline", action="store_true", help="List event numbers, kinds and times"
    )
    summary.add_argument(
        "--preview-chars",
        type=int,
        default=0,
        help="Also show up to 240 characters per message, intervention or file path",
    )
    summary.set_defaults(handler=show)
