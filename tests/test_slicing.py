import argparse
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from practice2bench.episode.adapters.codex import import_codex
from practice2bench.slicing.cli import register
from practice2bench.slicing.core import freeze

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/travel-expense"


@pytest.fixture
def episode_file(tmp_path):
    ep = import_codex(EXAMPLE / "trace/session.jsonl")
    path = tmp_path / "episode.json"
    path.write_text(ep.model_dump_json(), encoding="utf-8")
    return path


def test_freeze_and_attest_through_cli(episode_file, tmp_path):
    parser = argparse.ArgumentParser()
    register(parser.add_subparsers(required=True))
    out = tmp_path / "slice"
    args = parser.parse_args(
        [
            "slice",
            str(episode_file),
            "--t0",
            "8",
            "--t1",
            "9",
            "--test-point",
            "full_delivery",
            "--materials",
            str(EXAMPLE / "materials"),
            "--final",
            str(EXAMPLE / "final"),
            "--out",
            str(out),
        ]
    )
    summary = args.handler(args)
    assert summary["fidelity"] == "full" and summary["answerable_attested"] is False
    meta = yaml.safe_load((out / "slice.yaml").read_bytes())
    assert (
        meta["episode_sha256"] == hashlib.sha256(episode_file.read_bytes()).hexdigest()
    )
    assert [msg["seq"] for msg in meta["context"]] == [1]
    assert max(e["seq"] for e in meta["episode_excerpt"]) == 8
    original = json.loads(episode_file.read_bytes())["events"][8]["text"]
    assert "2180" in original
    assert (out / "failed_output/output.md").read_bytes() == original.encode("utf-8")
    assert "1740" in (out / "final_candidate/review.md").read_text(encoding="utf-8")
    manifest = json.loads((out / "materials/manifest.json").read_bytes())
    for item in manifest["files"]:
        assert (
            item["sha256"]
            == hashlib.sha256(
                (out / "materials" / item["path"]).read_bytes()
            ).hexdigest()
        )
    attest = parser.parse_args(["slice", "attest", str(out)])
    assert attest.handler(attest) == {"answerable_attested": True}
    assert (
        yaml.safe_load((out / "slice.yaml").read_bytes())["answerable_attested"] is True
    )


def test_missing_materials_and_content_mismatches(episode_file, tmp_path):
    ep = json.loads(episode_file.read_bytes())
    ep["events"][2]["content_sha256"] = "0" * 64
    episode_file.write_text(json.dumps(ep), encoding="utf-8")
    result = freeze(
        episode_file,
        8,
        9,
        [EXAMPLE / "materials/报销制度.md"],
        [],
        "full_delivery",
        tmp_path / "slice",
    )
    assert result["fidelity"] == "partial" and result["missing_materials"] == [
        "报销明细.csv"
    ]
    assert result["changed_materials"] == ["报销制度.md"]


def test_opaque_read_cannot_report_full(episode_file, tmp_path):
    ep = json.loads(episode_file.read_bytes())
    ep["events"][1]["read_set_unknown"] = True
    episode_file.write_text(json.dumps(ep), encoding="utf-8")
    result = freeze(
        episode_file,
        8,
        9,
        [EXAMPLE / "materials"],
        [],
        "full_delivery",
        tmp_path / "slice",
    )
    assert result["fidelity"] == "partial" and result["unknown_read_calls"] == [2]


@pytest.mark.parametrize(("start", "end"), [(9, 8), (8, 11_000), (1, 2)])
def test_invalid_slice_leaves_no_output(episode_file, tmp_path, start, end):
    with pytest.raises(ValueError):
        freeze(
            episode_file,
            start,
            end,
            [EXAMPLE / "materials"],
            [],
            "full_delivery",
            tmp_path / "slice",
        )
    assert not (tmp_path / "slice").exists()


def test_collisions_fail_without_publishing(episode_file, tmp_path):
    directory = tmp_path / "materials"
    directory.mkdir()
    (directory / "manifest.json").write_text("private", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        freeze(episode_file, 8, 9, [directory], [], "full_delivery", tmp_path / "slice")
    assert not (tmp_path / "slice").exists()
