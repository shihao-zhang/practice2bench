"""An offline, private review sheet. No script, network request or executable content."""

from __future__ import annotations

import csv
import io
from html import escape
from pathlib import Path
from typing import Any

from .pack import MATERIALS, read_state
from .preflight import preflight
from .samples import SAMPLES
from .storage import bundled_path, load_json

_STATE = {
    "blocked": "有待修正",
    "awaiting_review": "待人复核",
    "returned": "已退回",
    "resubmitted": "返修后待复核",
    "changed": "内容有变，需复核",
    "approved": "本机已批准",
}
_KIND = {
    "should_pass": "参考解",
    "alt_correct": "另一种合理做法",
    "should_fail": "貌似合理的错答",
    "wrong_numbers": "数字有误",
}
_ACTION = {"return": "退回", "revise": "回应", "approve": "批准"}
_RESULT = {
    "pass": "通过",
    "valid_fail": "拒绝",
    "undecidable": "无法判定",
    "infra_error": "运行故障",
    "timeout": "超时",
    None: "未试做",
}
_BASIS = {
    "hard_constraint": "硬约束",
    "org_convention": "机构约定",
    "personal_preference": "个人偏好",
}
_RATIONALE = {
    "plausible_error": "容易犯的错",
    "consequence": "实际后果",
    "accepted_alternative": "也应接受",
    "counterfactual": "只改一个事实",
}
_ISSUE = {
    "confirmed_task_defect": "专家已确认本版有题目缺陷。修订并重新核对后再提交。",
    "sample_calibration_stale": "样本、判据或录音有变化，需要重新校准。",
    "samples_not_calibrated": "还没有本版的试做记录。",
    "missing_sample": "缺少对照答卷",
    "calibrate": "需要校准答卷",
    "accepted_alternative_rejected": "有应通过的答卷被判错，检查判据是否误伤合理做法。",
    "counterexample_accepted": "错答被放过，核查是否遗漏关键约束。",
    "unexpected_result": "答卷结果与预期不符",
    "sample_delivery_mismatch": "样本交付文件不符合约定",
    "ineligible_task": "检查材料完整性、可答性和难度来源。",
    "unfinished_interview": "盲访谈还未结束。",
    "missing_interview_audit": "尚未审计访谈记录。",
    "no_scored_criteria": "没有可计分的判据。",
    "inside_not_independently_tested": "另一种合理做法仍需独立专家或独立模型试做。",
    "no_comparable_fragments": "没有可比对的候选稿片段，无法用这项检查证明盲态。",
    "not_audited": "尚未审计访谈。",
    "recorded_judge_only": "含预录判断，不能据此推断真实模型表现。",
    "judge_needs_human_review": "这条判断仍需人工复核",
    "explain_professional_decision": "请补充哪条事实会改变处置，以及误判的后果。",
    "missing_interview_notes": "缺少访谈笔记。",
    "ambiguous_quote": "同一引文出现多次，列出的是首处",
    "excluded_from_scoring": "此项已排除计分",
    "personal_preference": "请核实个人偏好是否应计分",
    "no_decision_rule": "找不到能区分专业判断的必检项。只看偏好或可澄清项无法验证核心能力。",
    "missing_accepted_alternative": "补一份不同但合格的解法，确认这条判据能接受它",
    "missing_counterexample": "这条要求还没拒绝过对应错答。试试结论碰巧对、理由却错的答卷",
    "check_rejection_basis": "错答缺少这条判据的证据位置。若漏交内容无从定位，请注明",
    "inside_only": "只测过应满足的一侧",
    "outside_only": "只测过应拒绝的一侧",
    "unobserved": "尚未触及判据边界",
    "unresolved_judgments": "部分判据仍有未决观测。",
    "no_answer_locations": "缺少答卷行号",
    "review_adjacent_task_separately": "相邻题需另行查看原包。",
}


def _issues(issues: list[str]) -> str:
    items = []
    for note in issues:
        key, _, detail = note.partition(":")
        text = _ISSUE.get(key, key)
        if detail:
            text += " · " + _KIND.get(detail, detail)
        items.append(f"<li>{escape(text)}</li>")
    return (
        "<ul>" + "".join(items) + "</ul>"
        if items
        else "<p>自动预检没有发现阻断项。</p>"
    )


def _text(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(24577)
    if b"\x00" in raw:
        return "请在原文件中查看内容。"
    suffix = "\n… 页面仅展示开头，请核对原文件。" if len(raw) > 24576 else ""
    return raw[:24576].decode("utf-8-sig", errors="replace") + suffix


def _document(name: str, path: Path) -> str:
    source = _text(path)
    label = f'<h3 class="file">{escape(name)}</h3>'
    if name.lower().endswith(".csv"):
        try:
            rows = list(csv.reader(io.StringIO(source)))
        except csv.Error:
            rows = []
        if (
            rows
            and 1 <= len(rows[0]) <= 7
            and len(rows) <= 40
            and all(len(r) == len(rows[0]) for r in rows)
        ):
            lines = []
            for i, row in enumerate(rows):
                tag = "td" if i else "th"
                lines.append(
                    "<tr>"
                    + "".join(f"<{tag}>{escape(v)}</{tag}>" for v in row)
                    + "</tr>"
                )
            return (
                label
                + '<div class="roll"><table class="compact">'
                + "".join(lines)
                + "</table></div>"
            )
    return label + f"<pre>{escape(source)}</pre>"


def _work(task: Path, report: dict[str, Any]) -> str:
    instruction = escape(_text(bundled_path(task, "instruction.md")).strip())
    names = sorted(
        read_state(task)["materials"], key=lambda n: (n.lower().endswith(".csv"), n)
    )
    docs = "".join(
        "<div>" + _document(n, bundled_path(task, f"{MATERIALS}/{n}")) + "</div>"
        for n in names
    )
    context = bundled_path(task, "p2b/context.json")
    prior = ""
    if load_json(context):
        prior = (
            "<details><summary>作答前可见的对话</summary><pre>"
            + escape(_text(context))
            + "</pre></details>"
        )
    brief = f'<pre class="brief">{instruction}</pre>'
    parts = instruction.split("\n\n", 2)
    if (
        (report.get("rationale") or {}).get("synthetic")
        and len(parts) == 3
        and parts[1].startswith("“")
        and parts[1].endswith("”")
    ):
        brief = (
            f'<div class="brief"><pre>{parts[0]}</pre>'
            f'<p class="claim">{parts[1]}</p>'
            f"<details><summary>查看交付要求和底稿格式</summary>"
            f"<pre>{parts[2]}</pre></details></div>"
        )
    return (
        f'<section class="case">{brief}{prior}<div class="grid">{docs}</div></section>'
    )


def _outcome(value: str | None, expected: str) -> str:
    kind = "good" if value == expected else "risk"
    return f'<span class="{kind}">{_RESULT[value]}</span>'


def _lines(row: dict[str, Any]) -> str:
    end = f"–{row['last_line']}" if row["first_line"] != row["last_line"] else ""
    return f"{escape(row['file'])} · 第 {row['first_line']}{end} 行"


def _samples(task: Path, r: dict[str, Any]) -> str:
    before = next(
        (h for h in reversed(r["history"]) if h["decision"] == "return"), None
    )
    header = "<th>退回时</th>" if before else ""
    rows = []
    answers = []
    order = ["should_pass", "alt_correct", "should_fail"]
    for s in sorted(r["samples"], key=lambda x: order.index(x["kind"])):
        name = s["sample"]
        label = _KIND[s["kind"]] + (" · " + escape(name) if name != s["kind"] else "")
        if name in r["independent_alternatives"]:
            provenance = (
                "独立模型试答" if s["origin"] == "independent_model" else "专家亲写"
            )
            label = provenance + " · " + escape(name)
        if name == "wrong_numbers":
            label = _KIND[name]
        expected = s["expected"]
        old = (
            f"<td>{_outcome(before['sample_outcomes'].get(name), expected)}</td>"
            if before
            else ""
        )
        rows.append(
            f"<tr><td>{label}</td><td>{_RESULT[expected]}</td>{old}<td>{_outcome(s['outcome'], expected)}</td></tr>"
        )
        details = []
        for member in r["deliverables"]:
            path = bundled_path(task, f"{SAMPLES}/{name}/{member}")
            if path.is_file():
                details.append("<div>" + _document(member, path) + "</div>")
        locations = "".join(
            f"<li>{escape(cid)} · " + "、".join(_lines(row) for row in locs) + "</li>"
            for cid, locs in s["evidence"].items()
        )
        answers.append(
            f'<details><summary>{label} <small>答卷和判分位置</small></summary><div class="grid">{"".join(details)}</div><ul class="note">{locations}</ul></details>'
        )
    caption = "对照答卷用于发现判分问题。记录来自这一版的样本校准。"
    if "fake" in r["judges"]:
        caption += "专业理由来自预录判断。新的答卷需要另行评审。"
    if before:
        caption += " 退回时一列采用最近一次退回时保存的结果。"
    matrix = f'<figure data-role="primary-visual"><div class="roll"><table><thead><tr><th>答卷</th><th>应当</th>{header}<th>本次判定</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div><figcaption>{caption}</figcaption></figure>'
    history = "".join(
        f"<p><b>{_ACTION[h['decision']]}</b>　{escape(h['note'])}</p>"
        for h in r["history"]
    )
    return (
        (matrix if rows else "<p>尚无可对照的答卷。</p>") + history + "".join(answers)
    )


def _basis(task: Path, r: dict[str, Any]) -> str:
    rows = []
    if r["rationale"]:
        rows.append(
            "<dl>"
            + "".join(
                f"<dt>{label}</dt><dd>{escape(r['rationale'][key])}</dd>"
                for key, label in _RATIONALE.items()
            )
            + "</dl>"
        )
    notes = _text(bundled_path(task, "p2b/interview.md")).strip()
    if notes:
        rows.append(
            f"<details><summary>查看访谈笔记</summary><pre>{escape(notes)}</pre></details>"
        )
    for c in r["criteria"]:
        sources = "".join(
            f'<blockquote><span class="meta">{_lines(row)}</span><br>{escape(row["quote"])}</blockquote>'
            for row in c["sources"]
        )
        method = "确定性检查" if c["method"] == "deterministic" else "判断式评分"
        if c.get("claim_quote"):
            sources = (
                f"<blockquote>待审主张 · instruction.md<br>{escape(c['claim_quote'])}</blockquote>"
                + sources
            )
        state = "计分" if c["scored"] else "不计分"
        if c.get("feedback_only"):
            state = "只给人反馈，不发给 judge"
        rows.append(
            f'<article><h3>{escape(c["statement"])}</h3><div class="meta">{escape(c["id"])} · v{c["version"]}　{_BASIS[c["basis"]]} / {method} / {state}</div><details><summary>核对 {len(c["sources"])} 处依据</summary>{sources}</details></article>'
        )
    return "".join(rows)


def _practice(task: Path, report: dict[str, Any]) -> str:
    """Invite a judgment before revealing the synthetic calibration table."""
    why = report["rationale"] or {}
    samples = {s["sample"]: s for s in report["samples"]}
    if not (
        why.get("synthetic")
        and "memo.md" in report["deliverables"]
        and samples.get("alt_correct", {}).get("kind") == "alt_correct"
        and samples.get("should_fail", {}).get("kind") == "should_fail"
    ):
        return ""
    names = ["alt_correct", "should_fail"]
    # Use a stable permutation, independent of the label or the verdict.
    names.sort(key=lambda name: samples[name]["artifact_sha256"])
    keep = "甲乙"[names.index("alt_correct")]
    reject = "甲乙"[names.index("should_fail")]
    answers = []
    for label, name in zip("甲乙", names, strict=True):
        path = bundled_path(task, f"{SAMPLES}/{name}/memo.md")
        if not path.is_file():
            return ""
        answers.append(
            f"<div><h3>答卷{label}</h3><p>{escape(_text(path).strip())}</p></div>"
        )
    choices = "".join(
        f'<label><input type="radio" name="choice" autocomplete="off" value="{label}"> {label}</label>'
        for label in ("采用甲", "采用乙", "保留意见")
    )
    return f"""<details class="practice">
<summary>先当一次审题人　<small>比较两份匿名意见，再看评分</small></summary>
<div class="grid">{"".join(answers)}</div>
<fieldset><legend>只看论证，你愿意采用哪一份？</legend>
{choices}
<p class="meta">选择只在本页显示，不会记录为审批或提交。</p>
<div class="response" aria-live="polite">
<p><strong>演练保留{keep}，退回{reject}。</strong> {escape(why["plausible_error"])}</p>
<p>{escape(why["accepted_alternative"])}</p>
<p>如果你的判断不同，请指出哪条证据或哪项要求需要再核实。下方可以对照返修前后的记录。</p>
</div></fieldset></details>"""


def _render(task: Path, r: dict[str, Any]) -> str:
    rationale = r["rationale"] or {}
    title = escape(rationale.get("decision", r["id"]))
    kind = "合成演练" if rationale.get("synthetic") else "私有审题单"
    status = _STATE[r["stage"]]
    scope = "首个判断" if r["test_point"] == "first_decision" else "完整交付"
    problem = f"有 {len(r['blockers'])} 个阻断项" if r["blockers"] else "未发现阻断项"
    limit = "本页含访谈、参考解和私有意见。只向试做者提供作答目录。"
    css = Path(__file__).with_name("review.css").read_text(encoding="utf-8")
    action = {
        "approved": "本机已记录批准。交接前请分别核对作答版和评审版的文件清单。",
        "returned": "对照退回意见修改后，重新冻结、校准，并记录回应。",
        "blocked": "先解决阻断项，再交给另一位审题人独立复核。",
        "changed": "材料已发生变化。请先核对差异，再决定是否批准。",
    }.get(
        r["stage"],
        "请让另一位专家仅凭作答材料试做。先记下独立判断，再核对判据并决定是否退回。",
    )
    open_panel = "" if rationale.get("synthetic") else " open"
    invitation = ""
    if rationale.get("synthetic"):
        invitation = """<details class="start"><summary>换一份自己的委托，从哪里开始？</summary>
<p>将下面这段话交给能调用本机终端的出题助手。只提供获准使用的材料。首次在源码目录试用时，用 <code>uv run --locked p2b</code> 代替 <code>p2b</code>。</p>
<blockquote>请先运行 <code>p2b author guide</code>，按它陪我出一道题。先听我讲一件工作，复述你的理解，指出最值得核实的一件事。每次只问一个会改变判断的问题。等我确认后再制作题目，所有文件留在私有目录。未经同意不要外发、代我批准或扫描其他项目。</blockquote>
<p>如果暂时说不清从哪里开始，就先讲一次你发现交付看起来没问题，却仍决定退回或叫停的经历。</p></details>"""
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{title} · practice2bench</title><style>{css}</style></head>
<body id="top"><a class="skip" href="#case">跳至题面</a>
<header><strong>practice<span>2</span>bench</strong><small>命题复核　 / 　{kind}　 · 　仅供本机查阅</small></header>
<main id="case">
<div class="line"><div class="eyebrow">{scope}　/　{escape(r["id"])}</div><span class="tag">{status}</span></div>
<h1>{title}</h1>
<p class="intro" data-role="essence">请先读委托和材料，想想自己会怎么判断。再看答卷和评分，找出可能被误判的做法。</p>
{_work(task, r)}
{_practice(task, r)}
<details class="fold"{open_panel}><summary>查看命题与复核记录　<small>{len(r["samples"])} 份答卷　·　{len(r["criteria"])} 条判据　·　{problem}</small></summary>
<section><h2><span class="num">01</span>哪些答卷应该被接受？</h2>{_samples(task, r)}</section>
<section><h2><span class="num">02</span>专家的判断依据是什么？</h2>{_basis(task, r)}</section>
<section><h2><span class="num">03</span>交接前还要确认什么？</h2>
{_issues(r["blockers"])}
{_issues(r["warnings"]) if r["warnings"] else ""}
{_issues(r["calibration_gaps"]) if r["calibration_gaps"] else ""}
<div class="end"><h3>{status}</h3>{action}</div>
<p data-role="boundary">{limit} 本机批准只记录交接决定。题目是否收录、能否区分目标模型，需要机构另行验证。</p>
<details><summary>核对本次复核指纹</summary><p>判据与材料</p><code>{r["revision_sha256"]}</code><p>本次复核（含历史）</p><code>{r["digest"]}</code></details>
</section></details>{invitation}</main>
<footer><span>本机快照　·　请勿将此页作为题面发送</span><a href="#top">回到题面 ↑</a></footer>
</body></html>"""


def save_report(task: Path, report: dict[str, Any], output: Path) -> None:
    if (
        output.suffix.lower() != ".html"
        or output.exists()
        or output.is_symlink()
        or output.resolve().is_relative_to(task.resolve())
    ):
        raise ValueError("Choose a new .html file outside the task")
    page = _render(task, report)
    if preflight(task)["digest"] != report["digest"]:
        raise ValueError("Review evidence changed during rendering. Repeat preflight.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as html:
        html.write(page)
