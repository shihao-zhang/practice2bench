"""Linux trial with two native CLIs and a local Qwen inference server."""

import json
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

root = Path("examples/travel-expense")
server = "http://127.0.0.1:8080"


def check_server():
    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    deadline = time.monotonic() + 120
    while True:
        try:
            with urllib.request.urlopen(server + "/health", timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def cli(*args):
    command = ["p2b", *map(str, args), "--json"]
    proc = subprocess.run(
        command, capture_output=True, encoding="utf-8", timeout=760, check=False
    )
    if proc.returncode:
        raise RuntimeError(
            f"{command[1]} failed: {proc.stdout[-700:]} {proc.stderr[-700:]}"
        )
    return json.loads(proc.stdout)


def create_profile(harness, temp):
    home = temp / "home"
    home.mkdir()
    model = "qwen3-4b"
    if harness == "claude-code":
        filename = "settings.json"
        content = {"env": {"ANTHROPIC_BASE_URL": server}, "model": model}
    else:
        filename = "opencode.json"
        content = {
            "providers": {
                "local": {
                    "package": "@opencode/ai/providers/openai-compatible",
                    "settings": {"baseURL": server + "/v1"},
                    "models": {model: {"name": model}},
                }
            },
            "model": "local/" + model,
        }
        model = "local/" + model
    (home / filename).write_text(json.dumps(content), encoding="utf-8")
    snapshot = temp / "snapshot"
    combo = temp / "combo.yaml"
    cli(
        "snapshot",
        "--harness",
        harness,
        "--home",
        home,
        "--user-root",
        temp,
        "--project",
        temp,
        "--out",
        snapshot,
    )
    cli(
        "combo",
        "create",
        "--harness",
        harness,
        "--snapshot",
        snapshot,
        "--model",
        model,
        "--out",
        combo,
    )
    return combo


def trial(harness, mode, temp, adjacent=False):
    combo = create_profile(harness, temp)
    task = root / ("task" if mode == "none" else "task-sandboxed")
    if adjacent:
        task = root / "task-adjacent"
    out = temp / "runs"
    args = [
        "run",
        task,
        "--combo",
        combo,
        "--out",
        out,
        "--trust-checks",
        "--timeout",
        "600",
        "--budget",
        "680",
    ]
    plan = cli(*args, "--plan")
    run = cli(*args)["runs"][0]
    folder = out / run["run_id"]
    meta = json.loads((folder / "meta.json").read_text())
    verdict = json.loads((folder / "verdict.json").read_text())
    log = folder / "tool-events.jsonl"
    sequence = (
        [json.loads(row)["tool"] for row in log.read_text().splitlines()]
        if log.exists()
        else []
    )
    print(
        json.dumps(
            {
                "harness": harness,
                "harness_version": meta["harness_version"],
                "mode": mode,
                "actual_model": meta["actual_model"],
                "outcome": verdict["outcome"],
                "canary": meta["canary_intact"],
                "tool_calls": sequence,
                "plan_match": meta["data_flow_plan"] == plan,
                "criteria": len(verdict["criteria"]),
            }
        )
    )
    assert meta["canary_intact"] and meta["data_flow_plan"] == plan
    assert "qwen3-4b" in meta["actual_model"].lower()
    assert (folder / "artifacts/review.md").stat().st_size
    if mode == "none":
        print(
            "SYNTHETIC_DOCUMENT "
            + json.dumps(
                {
                    "task": task.name,
                    "revision": meta["rubric_revision"],
                    "harness": harness,
                    "model": meta["actual_model"],
                    "prompt_sha256": plan["prompt_sha256"],
                    "text": (folder / "artifacts/review.md").read_text("utf-8"),
                }
            )
        )
    assert len(verdict["criteria"]) == 6
    if mode == "sandboxed":
        assert {"read_file", "run_sql", "write_file"} <= set(sequence)


if __name__ == "__main__":
    check_server()
    failures = []
    for harness in ("claude-code", "opencode"):
        for mode in ("none", "sandboxed", "adjacent"):
            if mode == "adjacent" and harness != "opencode":
                continue
            with tempfile.TemporaryDirectory() as work:
                print(harness, mode, flush=True)
                try:
                    trial(
                        harness,
                        "none" if mode == "adjacent" else mode,
                        Path(work),
                        mode == "adjacent",
                    )
                except (
                    AssertionError,
                    OSError,
                    RuntimeError,
                    ValueError,
                    KeyError,
                    AttributeError,
                ) as exc:
                    failures.append(f"{harness}/{mode}: {exc}")
                    print(failures[-1], flush=True)
    if failures:
        raise SystemExit("\n".join(failures))
