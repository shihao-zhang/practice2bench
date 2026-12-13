"""Exercise the public quickstart and command entry points with synthetic data."""

import csv
import json
import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples/travel-expense"
CLI = Path(sysconfig.get_path("scripts")) / ("p2b.exe" if os.name == "nt" else "p2b")


def command(*parts, env=None):
    result = subprocess.run(
        [str(part) for part in parts],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        env=env,
        timeout=120,
    )
    assert result.returncode == 0, (result.stdout + result.stderr).decode(
        "utf-8", "replace"
    )
    return result.stdout.decode("utf-8")


def cli(*args, env=None):
    return json.loads(command(CLI, *args, "--json", env=env))


def test_public_quickstart_and_runner(tmp_path):
    replay = tmp_path / "replayed"
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "CODEX_HOME": str(tmp_path / "empty-profile"),
    }
    log = command(
        sys.executable,
        EXAMPLE / "quickstart.py",
        "--offline",
        "--out",
        replay,
        "--p2b",
        CLI,
        env=env,
    )
    assert (
        "should_pass pass" in log
        and "should_fail valid_fail" in log
        and "alt_correct pass" in log
    )
    pack = replay / "task"
    rules = yaml.safe_load((pack / "p2b/criteria.yaml").read_bytes())
    assert sorted((r["basis"], r["method"]) for r in rules) == sorted(
        [("hard_constraint", "deterministic")] * 4
        + [("org_convention", "judged")] * 2
        + [("personal_preference", "deterministic")]
    )
    candidate = cli("author", "context", pack)["final_candidate"]
    assert len(candidate) == 1 and "1740" in candidate[0]["text"]
    verdict = cli("verify", pack, pack / "p2b/samples/should_fail", "--judge", "fake")
    expected_critical = {
        r["id"]
        for r in rules
        if r["basis"] == "hard_constraint" and r["id"] != "format"
    }
    assert (
        verdict["outcome"] == "valid_fail"
        and set(verdict["critical_failures"]) == expected_critical
    )

    # Run the real subprocess adapter against a local stand-in. Its PATH cannot resolve a live Codex.
    programs = tmp_path / "programs"
    programs.mkdir()
    script = programs / "codex-stub.py"
    recorded = (pack / "p2b/samples/should_pass/review.md").read_text("utf-8")
    script.write_text(
        "import json, sys\n"
        "if '--version' in sys.argv:\n"
        "    print('codex-cli synthetic-test')\n"
        "else:\n"
        "    prompt=json.loads(sys.stdin.buffer.read())\n"
        "    assert 'materials' in prompt and 'instruction.md' in prompt\n"
        "    assert not {'criteria', 'final_candidate', 'failed_output'} & prompt.keys()\n"
        f"    print(json.dumps({{'document': {recorded!r}}}))\n",
        encoding="utf-8",
    )
    if os.name == "nt":
        # Answer metadata queries in cmd itself. Keep its source ASCII so a
        # non-ASCII checkout works with any active Windows console code page.
        (programs / "codex.cmd").write_bytes(
            b'@echo off\r\nif "%~1"=="--version" (\r\n'
            b"  echo codex-cli synthetic-test\r\n  exit /b 0\r\n)\r\n"
            b'python.exe "%~dp0codex-stub.py" %*\r\n'
        )
    else:
        binary = programs / "codex"
        binary.write_text(
            f"#!{sys.executable}\n" + script.read_text("utf-8"), encoding="utf-8"
        )
        binary.chmod(0o755)
    env.update(PATH=os.pathsep.join((str(programs), str(Path(sys.executable).parent))))
    profile = tmp_path / "test-home"
    profile.mkdir()
    env["CODEX_HOME"] = str(profile)
    for name in ("CODEX_API_KEY", "OPENAI_API_KEY"):
        env.pop(name, None)
    cfg = tmp_path / "config"
    snapshot = cli(
        "config",
        "snapshot",
        "--home",
        profile,
        "--user-root",
        profile,
        "--project",
        profile,
        "--out",
        cfg,
        env=env,
    )
    runs = tmp_path / "runs"
    args = (
        "run",
        pack,
        "--config",
        cfg,
        "--out",
        runs,
        "--runs",
        "2",
        "--judge",
        "fake",
    )
    plan = cli(*args, "--plan", env=env)
    assert not runs.exists() and all(
        "samples/" not in f["file"] for f in plan["task_files"]
    )
    results = cli(*args, env=env)
    assert [r["outcome"] for r in results["runs"]] == ["pass", "pass"], results
    for row in results["runs"]:
        meta = json.loads((runs / row["run_id"] / "meta.json").read_bytes())
        assert meta["canary_intact"] and meta["data_flow_plan"] == plan
    report = cli("report", runs, "--aa", snapshot["config_sha256"], "--format", "json")
    assert len(report["tasks"]) == 1 and len(report["tasks"][0]["runs"]) == 2
    assert all(len(row["criteria"]) == 7 for row in report["tasks"][0]["runs"])


def test_adjacent_city_changes_only_one_input_and_decision():
    base = EXAMPLE / "task"
    contract = json.loads((base / "p2b/samples/adjacent/case.json").read_bytes())
    adjacent = EXAMPLE / contract["variant"]
    source = "environment/materials/报销明细.csv"
    original, variant = (
        list(csv.DictReader((task / source).read_text("utf-8").splitlines()))
        for task in (base, adjacent)
    )
    assert len(original) == len(variant) == 10
    changes = [
        (a["行号"], key, a[key], b[key])
        for a, b in zip(original, variant, strict=True)
        for key in a
        if a[key] != b[key]
    ]
    assert changes == [("R03", "城市", "成都", "上海")]
    verdict = cli(
        "verify",
        adjacent,
        adjacent / "p2b/samples/should_pass",
        "--judge",
        "fake",
        "--trust-checks",
    )
    assert verdict["outcome"] == "pass" and len(verdict["criteria"]) == 7
    sample = (adjacent / "p2b/samples/should_pass/review.md").read_text("utf-8")
    assert "1940" in sample and "| R03 | 乙 | 600 |" in sample
