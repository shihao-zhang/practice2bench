"""Check the installed guide and its examples using the real CLI grammar."""

import re
import shlex
from pathlib import Path

import pytest

from practice2bench import cli
from practice2bench.taskpack.disclosure import Disclosure

DOCS = Path(__file__).parents[1] / "docs"
INLINE = re.compile(r"`(?:uv run --locked )?p2b ([^`\n]+)`")
SHELL = re.compile(r"^(?:uv run --locked )?p2b (.+)$", re.MULTILINE)


@pytest.fixture
def parse_examples(monkeypatch):
    """Let main handle --json anywhere, then capture options without running commands."""
    parse = cli.Parser.parse_args
    parsed = []

    def parse_only(parser, args):
        options = parse(parser, args)
        assert callable(options.handler)
        options.handler = parsed.append
        return options

    def examples(commands):
        assert commands
        monkeypatch.setattr(cli.Parser, "parse_args", parse_only)
        parsed.clear()
        numbers = {"N": "1", "M": "2"}
        for command in commands:
            args = [numbers.get(s, s) for s in shlex.split(command)]
            assert cli.main(args) == 0, command
        return parsed.copy()

    return examples


@pytest.mark.parametrize("name", ["expert.md", "expert.en.md"])
def test_expert_entry_and_offline_exercises(name, parse_examples):
    body = (DOCS / name).read_text(encoding="utf-8")
    assert any(
        "`p2b author guide`" in line
        for line in body.splitlines()
        if line.startswith(">")
    )
    commands = parse_examples(INLINE.findall(body))
    assert commands[0].author_command == "guide"
    assert not commands[0].example and not commands[0].schema
    assert {"diligence", "research"} <= {
        c.case for c in commands if getattr(c, "author_command", None) == "demo"
    }
    for target in re.findall(r"\]\(([^)]+)\)", body):
        if not target.startswith(("https://", "#")):
            assert (DOCS / target.split("#")[0]).is_file(), target


def test_guide_keeps_the_blind_steps_in_order(parse_examples):
    # Only the guide itself should run. Every command it teaches is parsed only.
    guide = cli.dispatch(["author", "guide"], as_json=True)["text"]
    commands = parse_examples(INLINE.findall(guide))
    stages = [(c.command, getattr(c, f"{c.command}_command", None)) for c in commands]
    steps = [
        ("work", "find"),
        ("work", "timeline"),
        ("work", "show"),
        ("author", "confirm"),
        ("author", "context"),
        ("author", "audit-transcript"),
        ("author", "reveal"),
        ("pack", "validate"),
        ("pack", "calibrate"),
        ("pack", "triage"),
        ("pack", "preflight"),
        ("pack", "review"),
    ]
    positions = [stages.index(step) for step in steps]
    assert positions == sorted(positions)
    for action in ("find", "show", "materialize", "forget"):
        assert commands[stages.index(("work", action))].plan
    context = commands[stages.index(("author", "context"))]
    assert context.plan and context.interview and context.include_materials
    audit = stages.index(("author", "audit-transcript"))
    assert commands[audit].disclosure
    assert any(getattr(c, "schema", None) == "disclosure" for c in commands[:audit])
    assert commands[stages.index(("pack", "calibrate"))].plan
    plan, answers, labels = [
        c for c in commands if getattr(c, "pack_command", None) == "triage"
    ]
    assert plan.plan and answers.seed and answers.seed == labels.seed
    assert answers.digest and answers.digest == labels.reveal
    assert commands.index(labels) < stages.index(("pack", "preflight"))


@pytest.mark.parametrize(
    "name", ["discovery.md", "authoring.md", "submission.md", "practice.md"]
)
def test_documented_shell_examples(name, parse_examples):
    body = (DOCS / name).read_text(encoding="utf-8")
    parse_examples(SHELL.findall(body))
    if name == "authoring.md":
        records = [
            block
            for block in re.findall(
                r"(?:~~~|```)json\n(.*?)\n(?:~~~|```)", body, re.DOTALL
            )
            if '"initial_answer"' in block
        ]
        assert records
        for record in records:
            Disclosure.model_validate_json(record)
