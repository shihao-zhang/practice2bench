"""Prepare the published synthetic example for a local Harbor Oracle trial."""

from __future__ import annotations

import argparse
import re
import shutil
import tempfile
import tomllib
from pathlib import Path

from practice2bench.demo import published_checks
from practice2bench.taskpack.pack import validate_pack
from practice2bench.taskpack.storage import tree

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/travel-expense/task"


def copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8"))


def runtime_constraints() -> str:
    packages = {
        p["name"]: p
        for p in tomllib.loads((ROOT / "uv.lock").read_text("utf-8"))["package"]
    }
    pins = {}
    todo = [d["name"] for d in packages["practice2bench"]["dependencies"]]
    while todo:
        name = todo.pop()
        if name in pins:
            continue
        package = packages[name]
        pins[name] = package["version"]
        todo.extend(d["name"] for d in package.get("dependencies", []))
    return "".join(f"{name}=={version}\n" for name, version in sorted(pins.items()))


def prepare(output: Path) -> None:
    output = output.resolve()
    if output.exists():
        raise ValueError("choose a new output directory")
    if any(output.is_relative_to(directory) for directory in (ROOT / "src", EXAMPLE)):
        raise ValueError(
            "choose a directory outside the source package and example task"
        )
    # Only this checked-in, synthetic task has the recorded oracle response.
    validate_pack(EXAMPLE, persist=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        bundle = Path(staging) / "bundle"
        env = bundle / "environment"
        verifier = bundle / "tests/task"
        for name, path in tree(EXAMPLE / "environment/materials"):
            copy_file(path, env / "materials" / name)
            copy_file(path, verifier / "environment/materials" / name)
        for name in (
            "instruction.md",
            "p2b/task.yaml",
            "p2b/criteria.yaml",
            "p2b/authoring.json",
            "p2b/context.json",
            "p2b/episode-excerpt.json",
            "p2b/fake-judge.json",
        ):
            copy_file(EXAMPLE / name, verifier / name)
        checks = verifier / "p2b/checks"
        checks.mkdir(parents=True)
        for name, data in published_checks(EXAMPLE).items():
            (checks / name).write_bytes(data)
        for directory in ("p2b/failed_output",):
            for name, path in tree(EXAMPLE / directory):
                if "__pycache__" not in Path(name).parts:
                    copy_file(path, verifier / directory / name)
        # Keep the agent image free of the rubric, example outputs and tests.
        copy_file(ROOT / "LICENSE", env / "runtime/LICENSE")
        # This isolated runtime intentionally omits authoring guides and answers.
        project = (ROOT / "pyproject.toml").read_text("utf-8")
        metadata = re.sub(
            r"(?ms)^\[tool\.setuptools\.data-files\]\s*\n.*?(?=^\[|\Z)", "", project
        )
        write(env / "runtime/pyproject.toml", metadata)
        write(
            env / "runtime/README.md",
            "practice2bench runtime for the synthetic Harbor trial.\n",
        )
        for name, path in tree(ROOT / "src/practice2bench"):
            if name.endswith(".py") and "__pycache__" not in Path(name).parts:
                copy_file(path, env / "runtime/src/practice2bench" / name)
        write(env / "runtime/constraints.txt", runtime_constraints())
        write(
            env / "Dockerfile",
            "FROM python:3.11-slim-bookworm\nWORKDIR /app\n"
            "COPY runtime/ /opt/p2b/\n"
            "RUN python -m pip install --no-cache-dir -c /opt/p2b/constraints.txt /opt/p2b\n"
            "COPY materials/ /app/materials/\nRUN mkdir -p /app/artifacts\n",
        )
        instruction = (EXAMPLE / "instruction.md").read_text("utf-8").strip()
        write(
            bundle / "instruction.md",
            instruction
            + "\n\n材料位于 /app/materials/。请将审核结果写入 /app/artifacts/review.md。\n",
        )
        write(
            bundle / "task.toml",
            (EXAMPLE / "task.toml").read_text("utf-8").rstrip()
            + '\n\n[environment]\nnetwork_mode = "no-network"\n\n[verifier]\ntimeout_sec = 120.0\n',
        )
        copy_file(
            EXAMPLE / "p2b/samples/should_pass/review.md", bundle / "solution/review.md"
        )
        solve = bundle / "solution/solve.sh"
        write(
            solve,
            "#!/bin/sh\nset -eu\nmkdir -p /app/artifacts\ncp /solution/review.md /app/artifacts/review.md\n",
        )
        solve.chmod(0o755)
        verify = bundle / "tests/test.sh"
        script = (EXAMPLE / "tests/test.sh").read_text("utf-8")
        write(verify, script.replace("p2b verify ", "p2b verify --trust-checks "))
        verify.chmod(0o755)
        validate_pack(verifier, persist=False)
        bundle.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, required=True, help="new task directory to create"
    )
    options = parser.parse_args()
    try:
        prepare(options.out)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(options.out.resolve())


if __name__ == "__main__":
    main()
