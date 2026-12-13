"""Refresh the legacy Chinese entry from the default README."""

from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    (root / "README.zh-CN.md").write_bytes((root / "README.md").read_bytes())


if __name__ == "__main__":
    main()
