"""Run the repository's synthetic example with the installed p2b executable."""

import argparse
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--p2b", default="p2b", help="path to the installed CLI")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument(
        "--offline", action="store_true", help="score the saved documents locally"
    )
    parser.add_argument("--runs", type=int, default=1)
    args = parser.parse_args()
    command = [
        args.p2b,
        "demo",
        "--example",
        str(Path(__file__).resolve().parent),
        "--out",
        str(args.out),
        "--runs",
        str(args.runs),
    ]
    if args.offline:
        command.append("--offline")
    return subprocess.run(command, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
