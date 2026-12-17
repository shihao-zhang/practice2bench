"""Keep both front doors short, bilingual and tied to the packaged version."""

import re
import tomllib
from pathlib import Path

from practice2bench import __version__

ROOT = Path(__file__).parents[1]
SECTIONS = [
    ("五分钟体验", "Five-minute walkthrough"),
    ("它怎么工作", "How it works"),
    ("出你的第一道题", "Author your first task"),
    ("题出好之后", "Use the finished task"),
    ("支持的工具", "Supported harnesses"),
    ("数据去向与安全", "Data flow and safety"),
    ("验证范围", "Evidence and limits"),
    ("兼容性", "Compatibility"),
]


def test_chinese_entry_matches_the_default():
    assert (ROOT / "README.md").read_bytes() == (
        ROOT / "README.zh-CN.md"
    ).read_bytes(), "Run python scripts/sync_readme.py"


def test_bilingual_structure_and_commands():
    scripts = []
    for language, name in enumerate(["README.md", "README.en.md"]):
        body = (ROOT / name).read_text(encoding="utf8")
        headings = re.findall("^## (.+)$", body, re.MULTILINE)
        assert headings == [pair[language] for pair in SECTIONS]
        assert len(body.splitlines()) <= 80
        assert len(re.findall(r"^(?:~~~|```)", body, re.MULTILINE)) <= 6
        commands = re.findall(r"~~~sh\n(.*?)\n~~~", body, re.DOTALL)
        candidate = "rc" in __version__
        ref = "v" + __version__
        assert commands and f"--branch {ref} " in commands[0]
        assert f"v{__version__}" in body
        assert "p2b author demo --case research --out runs/paper" in body
        assert "p2b author demo --case repair" in body
        assert "p2b pilot report" in body
        guide = "expert.en.md" if language else "expert.md"
        assert f"](docs/{guide})" in body
        assert "p2b author demo" in commands[0] and len(commands[0].splitlines()) == 3
        assert body.index("p2b author demo") < body.index(
            "](docs/images/architecture.png)"
        )
        if candidate:
            assert f"docs/release-v{__version__}.md" in body
            assert "/releases/tag/v0.3.1" in body
            assert "docs/try-v0.5.md" in body
            assert "docs/discovery.md" in body
            assert "docs/submission.md" in body
            assert "p2b pack triage" in body
            assert "p2b author guide" in body
        assert f"/releases/tag/v{__version__}" in body
        scripts.append(commands)
        for link in re.findall(r"\]\(([^)]+)\)", body):
            if not link.startswith("https://"):
                assert (ROOT / link.split("#", 1)[0]).is_file(), link
    assert scripts[0] == scripts[1]
    assert (
        tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
        == __version__
    )
