from __future__ import annotations

import argparse
import html
import re
from pathlib import Path
from typing import Any

from .core import build_report
from .diagnostics import diagnostic_lines


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    from . import pilot_cli

    pilot_cli.register(subparsers)
    parser = subparsers.add_parser(
        "report", help="Inspect runs and compare combinations"
    )
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument(
        "--aa", metavar="COMBO", help="Reference combination for repeated runs"
    )
    parser.add_argument("--ab", nargs="+", metavar="COMBO")
    parser.add_argument(
        "--baseline-runs",
        type=Path,
        action="append",
        metavar="DIR",
        help="Separate earlier A/A run directory (repeatable)",
    )
    parser.add_argument("--format", choices=("md", "html", "json"), default="md")
    parser.set_defaults(handler=handle)


def handle(args: argparse.Namespace) -> dict[str, Any] | str:
    ab = tuple(args.ab) if args.ab else None
    result = build_report(
        args.runs, aa=args.aa, ab=ab, baseline_roots=args.baseline_runs
    )
    return result if args.format == "json" or args.json else render(result, args.format)


def _record_line(name: str, counts: dict[str, int], rates: dict[str, Any]) -> str:
    prefix = (
        "完整通过率不可用"
        if not rates["full"]["available"]
        else f"passed {rates['full']['rate']} eligible"
    )
    return (
        f"{name} — {prefix}, "
        f"{counts['runs']} runs, {counts['valid_fail']} valid failures, "
        f"{counts['timeout']} timeout, {counts['infra_error']} infrastructure error, "
        f"{counts['undecidable']} undecidable"
    )


def render(result: dict[str, Any], fmt: str) -> str:
    sections: list[tuple[str, str]] = [
        ("h1", "Model and harness regression report"),
        ("p", result["heuristic"]),
    ]
    labels = {
        "B better": "B 更好",
        "B worse": "B 更差",
        "inconclusive": "差异不足以判断",
    }
    for alert in result.get("alerts", []):
        sections.append(("p", f"{alert['reason']} — {alert['action']}"))
    for task in result["tasks"]:
        sections.append(("h2", task["id"]))
        sections.extend(diagnostic_lines(task))
        for cfg, counts in task["combinations"].items():
            rates = task["score_views"][cfg]
            sections.append(("item", _record_line(cfg, counts, rates)))
            if rates["full"]["reason"] == "incomplete_judging":
                sections.append(
                    (
                        "p",
                        "判断式评分不完整。保留已确认的失败和原始计数，暂不展示完整通过率。",
                    )
                )
            if rate := rates["deterministic"]["rate"]:
                sections.append(
                    ("p", f"仅确定性判据 · {rate} 通过。该视图不替代完整判分。")
                )
        if aa := task["aa"]:
            early, late = aa["early"], aa["late"]
            sections.append(("h3", "A/A observations"))
            sections.append(
                (
                    "p",
                    (
                        f"{aa['config']} — early {early['passed']}/{early['eligible']}, "
                        f"late {late['passed']}/{late['eligible']}, observed spread "
                        + (aa["observed_spread"] or "unavailable")
                    )
                    if aa["score_views"]["full"]["available"]
                    else f"{aa['config']} — 完整基线不可用。",
                )
            )
            sections.append(("p", "Baseline source — " + aa["source"] + "."))
        for ab in task["comparisons"]:
            sections.append(("h3", "A/B comparison"))
            sections.append(
                (
                    "p",
                    (
                        f"{ab['config_a']} → {ab['config_b']} — "
                        + (
                            f"{ab['a']['passed']}/{ab['a']['eligible']} → "
                            f"{ab['b']['passed']}/{ab['b']['eligible']}. "
                            if ab["difference"] is not None
                            else "完整通过率比较不可用。"
                        )
                        + f"{labels[ab['conclusion']]} ({ab['conclusion']})."
                    ),
                )
            )
            if ab.get("p_value") is not None:
                sections.append(("p", f"Two-sided Fisher p = {ab['p_value']:.6g}."))
            reasons = {
                "same_effective_configuration": "有效设置相同，差异不足以归因。",
                "insufficient_samples": "样本不足。A/B 各需 5 次有效运行，A/A 至少 4 次。",
                "not_significant": "检验不显著。",
                "incomplete_judging": "本次试验或基线有缺失判分，请补齐后再比较。",
                "task_defect": "已确认题目缺陷，当前版本不参与比较。",
                "suspect_task": "该题待专家复核，已移出比较。",
                "within_aa_spread": "差异未超出 A/A 波动。",
                "model_not_reported": "实际模型未完整回报，请核对后再比较。",
                "model_changed": "同一组合实际使用了多个模型，请分开重跑。",
                "same_actual_model_and_settings": "请求名称不同，但实际模型和其余有效设置相同。",
                "independent_baseline_required": "当前复用了 A/B 作答。请用 --baseline-runs 指定更早的独立 A/A。",
            }
            if reason := reasons.get(ab.get("reason", "")):
                sections.append(("p", reason))
            if changes := ab.get("changes"):
                for key, values in changes["fields"].items():
                    sections.append(("item", f"{key} — {values['a']} → {values['b']}"))
                if files := changes["snapshot_files"]:
                    sections.append(
                        ("item", "Changed snapshot files — " + ", ".join(files))
                    )
                sections.append(("p", "Interpretation — " + changes["interpretation"]))
            if len(task["comparisons"]) > 1:
                ref = ab["reference"]
                sections.append(
                    (
                        "p",
                        f"Reference {ref['config']} — {ref['counts']['passed']}/{ref['counts']['eligible']} eligible, spread {ref['observed_spread'] or 'unavailable'}"
                        if ref["score_views"]["full"]["available"]
                        else f"Reference {ref['config']} — 完整基线不可用。",
                    )
                )
        sections.append(("h3", "Critical failures"))
        if not task["critical_failures"]:
            sections.append(("p", "None recorded."))
        for failure in task["critical_failures"]:
            sections.append(
                ("item", f"{failure['run_id']} — {failure['criterion_id']}")
            )
        sections.append(("h3", "Run details"))
        for run in task["runs"]:
            title = f"{run['id']} · {run['config']} · task v{run['task_version']} · {run['outcome']}"
            if run["phase"] == "baseline":
                title += " · A/A baseline"
            sections.append(("h4", title))
            if info := run.get("combination"):
                if attempts := info.get("policy_attempts"):
                    sections.append(
                        (
                            "p",
                            "已拦截工具尝试 · "
                            + ", ".join(a["tool"] for a in attempts),
                        )
                    )
                if audit := info.get("interview_audit"):
                    sections.append(("p", "访谈审计 · " + audit))
                sections.append(
                    (
                        "p",
                        (
                            f"Harness {info.get('harness')} {info.get('harness_version')} · "
                            f"requested {info.get('requested_model')} · actual {info.get('actual_model') or 'unreported'} · "
                            f"vendor {info.get('model_vendor') or 'unknown'} · {info.get('phase')} #{info.get('sequence')}"
                        ),
                    )
                )
            if run["reason"]:
                sections.append(("p", run["reason"]))
            for entry in run["criteria"]:
                review = (
                    " · human review required"
                    if entry.get("needs_human_review")
                    else ""
                )
                scored = (
                    " · excluded from scoring" if entry.get("scored") is False else ""
                )
                sections.append(
                    (
                        "item",
                        f"{entry['id']} v{entry['version']} — {entry['status']}{review}{scored}. "
                        + entry.get("reason", ""),
                    )
                )
                for loc in entry.get("artifact_evidence", []):
                    sections.append(
                        (
                            "item",
                            f"答卷依据 · {loc['file']} · L{loc['first_line']}-L{loc['last_line']}",
                        )
                    )
    lines: list[str] = []
    if fmt == "html":
        lines.extend(
            [
                "<!doctype html>",
                '<html lang="en"><head><meta charset="utf-8">',
                "<title>Model and harness regression report</title></head><body><main>",
            ]
        )
    in_list = False
    for tag, value in sections:
        if fmt == "html":
            if tag == "item" and not in_list:
                lines.append("<ul>")
                in_list = True
            if tag != "item" and in_list:
                lines.append("</ul>")
                in_list = False
            node = "li" if tag == "item" else tag
            lines.append(f"<{node}>{html.escape(value)}</{node}>")
        else:
            # Run metadata, file names, and judge text are all untrusted prose.
            safe = re.sub(
                r"([\\`*_\[\]#|])",
                r"\\\1",
                html.escape(" ".join(value.splitlines()), quote=False),
            )
            if lines and (tag != "item" or not in_list):
                lines.append("")
            prefix = (
                "-"
                if tag == "item"
                else "#" * int(tag[1])
                if tag.startswith("h")
                else ""
            )
            lines.append((prefix + " " if prefix else "") + safe)
            in_list = tag == "item"
    if fmt == "html":
        if in_list:
            lines.append("</ul>")
        lines.append("</main></body></html>")
    return "\n".join(lines)
