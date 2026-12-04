"""Replay the published, explicitly synthetic expert decisions."""

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from practice2bench.taskpack.storage import load_yaml, write_yaml


def register(commands: Any) -> None:
    parser = commands.add_parser(
        "demo", help="replay the published synthetic travel task"
    )
    parser.add_argument(
        "--example",
        type=Path,
        default=Path("examples/travel-expense"),
        help="synthetic example directory in the checkout",
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="new directory for replay artifacts"
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="grade the recordings locally and skip the live run",
    )
    parser.add_argument("--runs", type=int, default=1)
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> str | dict[str, Any]:
    from practice2bench.cli import dispatch

    def cli(*arguments: str | Path) -> dict[str, Any]:
        value = dispatch([str(x) for x in arguments], as_json=True)
        if not isinstance(value, dict):
            raise TypeError("Expected a structured command result")
        return value

    start = time.monotonic()
    out, ex = args.out.resolve(), args.example.resolve()
    if args.runs <= 0 or out.exists():
        raise ValueError("Choose a new replay directory and a positive run count")
    if ex.is_relative_to(out) or out.is_relative_to(ex):
        raise ValueError("Put the replay outside the source example")
    source = ex / "task"
    original = load_yaml(source / "p2b/task.yaml")
    if original["id"] != "travel-expense-001" or original["family"] != "travel-expense":
        raise ValueError("The demo replays the published synthetic travel family only")
    out.mkdir(parents=True)
    ep, sl, pack = out / "episode.json", out / "slice", out / "task"
    cli("import", ex / "trace/session.jsonl", "--agent", "codex", "--out", ep)
    summary = cli("episode", "show", ep)
    cut = cli(
        "slice",
        ep,
        "--t0",
        "8",
        "--t1",
        "9",
        "--materials",
        ex / "materials",
        "--final",
        ex / "final",
        "--test-point",
        "full_delivery",
        "--out",
        sl,
    )
    # The recorded simulated expert explicitly attested these two materials.
    cli("slice", "attest", sl)
    cli(
        "pack",
        "init",
        sl,
        "--id",
        original["id"],
        "--family",
        original["family"],
        "--out",
        pack,
    )
    if cli("author", "context", pack, "--plan")["revealed"] or cli(
        "author", "context", pack
    ).get("final_candidate"):
        raise ValueError("Candidate unexpectedly present in the blind context")
    for name in ("instruction.md", "p2b/criteria.yaml", "p2b/interview.md"):
        shutil.copyfile(source / name, pack / name)
    task_file = pack / "p2b/task.yaml"
    metadata = load_yaml(task_file)
    metadata["difficulty_source"] = original["difficulty_source"]
    write_yaml(task_file, metadata)
    shutil.copytree(source / "p2b/checks", pack / "p2b/checks", dirs_exist_ok=True)
    cli("author", "reveal", pack)
    if not cli("author", "context", pack, "--plan")["revealed"]:
        raise ValueError("Candidate was unavailable after reveal")
    for label in ("should_fail", "alt_correct", "adjacent"):
        shutil.copytree(
            source / "p2b/samples" / label,
            pack / "p2b/samples" / label,
            dirs_exist_ok=True,
        )
    shutil.copyfile(source / "p2b/fake-judge.json", pack / "p2b/fake-judge.json")
    validation = cli("pack", "validate", pack)
    samples = {}
    for label in ("should_pass", "should_fail", "alt_correct"):
        decision = cli("verify", pack, pack / "p2b/samples" / label, "--judge", "fake")
        if decision["outcome"] != ("valid_fail" if label == "should_fail" else "pass"):
            raise ValueError(f"Unexpected {label} outcome: {decision['outcome']}")
        samples[label] = {
            "outcome": decision["outcome"],
            "critical_failures": decision["critical_failures"],
        }
    live = None
    if not args.offline:
        with tempfile.TemporaryDirectory(prefix="p2b-profile-") as temp:
            roots = Path(temp)
            home = roots / "codex"
            home.mkdir()
            (home / "AGENTS.md").write_text(
                "Follow the supplied policy and document each adjustment.",
                encoding="utf-8",
            )
            (home / "config.toml").write_text(
                'model_reasoning_effort = "low"\n', encoding="utf-8"
            )
            snap = cli(
                "config",
                "snapshot",
                "--project",
                roots,
                "--user-root",
                roots,
                "--home",
                home,
                "--out",
                out / "config",
            )
        command = [
            "run",
            pack,
            "--config",
            out / "config",
            "--out",
            out / "runs",
            "--runs",
            str(args.runs),
            "--timeout",
            "120",
            "--budget",
            str(240 * args.runs),
        ]
        plan = cli(*command, "--plan")
        (out / "plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        live = cli(*command)
        report = cli(
            "report", out / "runs", "--aa", snap["config_sha256"], "--format", "json"
        )
        (out / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        if len(live["runs"]) != args.runs or any(
            r["outcome"] not in {"pass", "valid_fail"} for r in live["runs"]
        ):
            raise ValueError(
                f"Inspect the retained live results: {out / 'report.json'}"
            )
    elapsed = round(time.monotonic() - start, 2)
    if args.json:
        return {
            "episode": summary,
            "fidelity": cut["fidelity"],
            "criteria": validation["criteria_count"],
            "samples": samples,
            "live": live,
            "elapsed_seconds": elapsed,
        }
    lines = [
        f"Episode: {summary['episode_id']} ({summary['events']} events)",
        f"Material fidelity: {cut['fidelity']}",
        f"Frozen criteria: {validation['criteria_count']}",
    ]
    lines.extend(
        f"{label} {v['outcome']} {v['critical_failures']}"
        for label, v in samples.items()
    )
    if live is not None:
        lines.append(f"Live runs: {live['runs']}\nReport: {out / 'report.json'}")
    lines.append(f"Elapsed: {elapsed} seconds")
    return "\n".join(lines)
