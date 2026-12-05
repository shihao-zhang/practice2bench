import json
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_oracle_bundle_separates_stages_and_scores_replay(tmp_path):
    bundle = tmp_path / "harbor-task"
    args = [
        sys.executable,
        str(ROOT / "scripts/harbor_bundle.py"),
        "--out",
        str(bundle),
    ]
    made = subprocess.run(args, capture_output=True, check=False, timeout=60)
    assert made.returncode == 0, made.stderr.decode("utf-8", "replace")
    config = tomllib.loads((bundle / "task.toml").read_text("utf-8"))
    assert config["environment"]["network_mode"] == "no-network"
    answer = (bundle / "solution/review.md").read_bytes()
    files = [p for p in (bundle / "environment").rglob("*") if p.is_file()]
    assert all(answer not in p.read_bytes() for p in files)
    assert not {
        "criteria.yaml",
        "authoring.json",
        "fake-judge.json",
        "interview.md",
    } & {p.name for p in files}
    assert "cp /solution/review.md /app/artifacts/review.md" in (
        bundle / "solution/solve.sh"
    ).read_text("utf-8")
    assert "p2b verify" in (bundle / "tests/test.sh").read_text("utf-8")
    assert (bundle / "environment/runtime/src/practice2bench/cli.py").is_file()
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "review.md").write_bytes(answer)
    checked = subprocess.run(
        [
            sys.executable,
            "-m",
            "practice2bench.cli",
            "verify",
            str(bundle / "tests/task"),
            str(artifacts),
            "--trust-checks",
            "--judge",
            "fake",
            "--json",
        ],
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert checked.returncode == 0, checked.stderr.decode("utf-8", "replace")
    assert json.loads(checked.stdout)["outcome"] == "pass"
    again = subprocess.run(args, capture_output=True, check=False, timeout=60)
    assert (
        again.returncode != 0 and (bundle / "solution/review.md").read_bytes() == answer
    )
