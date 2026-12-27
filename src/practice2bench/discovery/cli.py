"""Register the private project work list and scoped preview commands."""

from __future__ import annotations

import argparse


def _run(args: argparse.Namespace) -> object:
    from .project import execute

    return execute(args)


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    work = subparsers.add_parser(
        "work",
        help="Locate authorized project work, mark a clue or share selected excerpts",
    )
    actions = work.add_subparsers(required=True, dest="work_command")

    def command(name: str, help_text: str) -> argparse.ArgumentParser:
        parser = actions.add_parser(name, help=help_text, description=help_text)
        parser.add_argument(
            "--project", required=True, type=str, help="One local project directory"
        )
        parser.set_defaults(handler=_run)
        return parser

    def confirmation(parser: argparse.ArgumentParser) -> None:
        group = parser.add_mutually_exclusive_group()
        group.add_argument(
            "--plan", action="store_true", help="Preview scope only (default)"
        )
        group.add_argument(
            "--digest", help="Repeat with the digest of the reviewed plan"
        )

    def text_input(parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--text", required=True, help="Private text, or - for UTF-8 stdin"
        )

    command("list", "List saved aliases and dates without opening any source files")
    find = command(
        "find", "Plan a list of explicitly named exports or locate project sessions"
    )
    find.add_argument("--harness", required=True, help="User-selected trace source")
    find.add_argument(
        "--file", action="append", help="One authorized export (repeatable)"
    )
    find.add_argument(
        "--exclude-id",
        action="append",
        help="Omit a native alias from the plan (repeatable)",
    )
    find.add_argument(
        "--since",
        help="Inclusive update time, ISO date in UTC or timestamp with offset",
    )
    find.add_argument(
        "--until",
        help="Exclusive update time, ISO date in UTC or timestamp with offset",
    )
    confirmation(find)

    note = command("note", "Save one expert clue without starting an interview")
    note.add_argument("--harness", help="Current agent, if known")
    text_input(note)

    timeline = command(
        "timeline", "Read one selected session locally and list events without text"
    )
    timeline.add_argument("--id", required=True, help="Saved entry alias")
    timeline.add_argument(
        "--after", type=int, default=0, help="Page after this event number"
    )
    timeline.add_argument(
        "--contains",
        metavar="TEXT",
        action="append",
        help=(
            "Return matching event numbers on this page for an approved neutral "
            "phrase (case-insensitive literal, repeat to match any). Obtain permission "
            "to read the full file locally and disclose matches to the current agent."
        ),
    )

    describe = command(
        "describe", "Save a private description of a selected source version"
    )
    describe.add_argument("--id", required=True)
    describe.add_argument(
        "--source", required=True, help="Source SHA-256 from the timeline"
    )
    text_input(describe)

    materialize = command(
        "materialize", "Copy a complete selected Episode for local authoring"
    )
    materialize.add_argument("--id", required=True)
    materialize.add_argument(
        "--source", required=True, help="Source SHA-256 from the timeline"
    )
    materialize.add_argument("--out", required=True, help="New private Episode file")
    confirmation(materialize)

    show = command("show", "Plan which excerpts may be returned to the authoring agent")
    show.add_argument("--id", required=True)
    show.add_argument(
        "--source", help="Source SHA-256 from the timeline, except for notes"
    )
    show.add_argument(
        "--seq", type=int, action="append", help="An exact event number (repeatable)"
    )
    show.add_argument(
        "--preview-chars", type=int, help="1 to 240 characters per event (default 80)"
    )
    show.add_argument(
        "--summary", action="store_true", help="Share the saved description only"
    )
    show.add_argument(
        "--recipient", required=True, help="Intended agent/service receiving stdout"
    )
    confirmation(show)

    forget = command(
        "forget", "Revoke saved entries and remove their notes, summaries and receipts"
    )
    scope = forget.add_mutually_exclusive_group(required=True)
    scope.add_argument("--id", help="One saved entry alias")
    scope.add_argument("--all", action="store_true", help="All entries in this project")
    confirmation(forget)
    schema = actions.add_parser("schema", help="JSON schema for the private work list")
    schema.set_defaults(handler=_run)
