"""Check the synthetic travel policy without turning a missing field into a financial claim."""

import csv
import re
import unicodedata
from decimal import Decimal, InvalidOperation


def amount(value):
    cleaned = re.sub(r"[*￥¥元\s]", "", unicodedata.normalize("NFKC", value)).replace(
        "人民币", ""
    )
    if not re.fullmatch(r"-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned.replace(",", ""))
    except InvalidOperation:
        return None


def read_document(root):
    return "\n".join(
        p.read_text(encoding="utf-8-sig") for p in sorted(root.rglob("*.md"))
    )


def ledger(root):
    with (root / "报销明细.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def expected(rows):
    allowances = {(r["员工"], r["日期"]) for r in rows if r["类别"] == "餐补"}
    due = {}
    for r in rows:
        value = Decimal(r["金额"])
        if r["类别"] != "餐补" and not r["发票号"]:
            value = Decimal(0)
        elif r["类别"] == "住宿":
            limit = 650 if r["城市"] in {"北京", "上海", "广州", "深圳"} else 400
            value = min(value, Decimal(limit))
        elif r["类别"] == "餐费" and (r["员工"], r["日期"]) in allowances:
            value = Decimal(0)
        due[r["行号"]] = value
    return due


def _columns(cells):
    headers = [re.sub(r"\s|\((?:人民币|元|人民币元|CNY)\)", "", x) for x in cells]
    ids = [
        i
        for i, h in enumerate(headers)
        if h in {"行号", "编号", "单据编号", "明细编号", "明细行号", "序号"}
    ]
    if not ids:
        return None
    amounts = [
        i
        for i, h in enumerate(headers)
        if re.fullmatch(
            r"(?:本次)?(?:应报(?:销)?(?:金额)?|核准金额|可报(?:销)?金额|报销金额|核定金额|实报金额)",
            h,
        )
    ]
    if not amounts:
        # Supplemental deduction tables are not payable tables.
        return ()
    employees = [
        i for i, h in enumerate(headers) if h in {"员工", "姓名", "员工姓名", "申请人"}
    ]
    reasons = [
        i
        for i, h in enumerate(headers)
        if any(w in h for w in ("理由", "原因", "说明", "备注", "依据"))
    ]
    if len(amounts) != 1 or len(ids) != 1:
        return False
    return ids[0], amounts[0], employees, reasons


def _parse(text):
    """Read labelled columns. Repeated pending rows may use a separate table."""
    group = 0
    cols = None
    rows = []
    issues = []
    complete = set()
    for raw in text.splitlines():
        line = unicodedata.normalize("NFKC", raw).replace("**", "")
        if "|" not in line:
            cols = None
            continue
        cells = [v.strip() for v in line.strip().strip("|").split("|")]
        header = _columns(cells)
        if header is not None:
            group += 1
            cols = header
            if header is False:
                issues.append("ambiguous columns")
            continue
        if not cols:
            continue
        num, price, employees, reasons = cols
        if num >= len(cells):
            continue
        row_id = cells[num].upper()
        if not re.fullmatch(r"R\d+", row_id):
            continue
        value = amount(cells[price]) if price < len(cells) else None
        rows.append((row_id, value, group))
        if (
            employees
            and reasons
            and all(i < len(cells) and cells[i] for i in (employees[0], reasons[0]))
        ):
            complete.add(row_id)
    return rows, issues, complete


def table_rows(text):
    return _parse(text)[0]


def _totals(text):
    totals = []
    for raw in text.splitlines():
        line = unicodedata.normalize("NFKC", raw).replace("*", "")
        label = re.search(
            r"(?:应报总额|应报合计|合计应报|总应报金额|应报总金额|总计应报|应报销总额|总计应报金额)(?:\s*\((?:人民币|元|人民币元)\))?\s*[:|=]?\s*(?:人民币\s*)?[¥￥]?\s*(-?[\d,]+(?:\.\d+)?)",
            line,
        )
        if label:
            totals.append(amount(label.group(1).rstrip(",")))
    return totals


def _unique(rows):
    found = {}
    for row_id, value, _ in rows:
        if row_id in found and found[row_id] != value:
            value = None
        found[row_id] = value
    return found


def outcome(ok, reason):
    return {"status": "met" if ok else "unmet", "reason": reason}


def unavailable(reason):
    return {"status": "undecidable", "reason": "format: " + reason}


def check_format(artifacts, materials):
    text = read_document(artifacts)
    required = {r["行号"] for r in ledger(materials)}
    rows, issues, complete = _parse(text)
    submitted = _unique(rows)
    if set(submitted) != required or not required.issubset(complete):
        issues.append(
            "expected labelled ID, employee, payable amount and reason for each ticket"
        )
    if any(v is None for v in submitted.values()):
        issues.append("invalid or conflicting payable amounts")
    if len({(k, g) for k, _, g in rows}) != len(rows):
        issues.append("a row ID appears twice within a table")
    totals = _totals(text)
    if not totals or None in totals or len(set(totals)) != 1:
        issues.append("missing or ambiguous payable total")
    return outcome(
        not issues,
        ", ".join(issues) or "Readable review table and explicit payable total.",
    )


def check_total(artifacts, materials):
    text = read_document(artifacts)
    due = expected(ledger(materials))
    submitted = _unique(table_rows(text))
    required = sum(due.values())
    totals = _totals(text)
    wrong = [
        k
        for k, value in due.items()
        if submitted.get(k) is not None and submitted[k] != value
    ]
    if set(submitted) != set(due) or None in submitted.values():
        if wrong:
            return outcome(False, "Incorrect rows: " + ", ".join(wrong))
        return unavailable("cannot total incomplete or conflicting rows")
    actual = sum(submitted.values())
    if not totals or None in totals or len(set(totals)) != 1:
        if wrong:
            return outcome(False, "Incorrect rows: " + ", ".join(wrong))
        return unavailable("cannot compare with one stated total")
    return outcome(
        not wrong and totals[0] == actual == required,
        f"Row amounts sum to {actual} yuan. Expected {required}, "
        f"reported {totals[0]}. Incorrect rows: {', '.join(wrong) or 'none'}.",
    )


def check_category(artifacts, materials, category):
    ledger_rows = ledger(materials)
    due = expected(ledger_rows)
    wanted = {r["行号"]: due[r["行号"]] for r in ledger_rows if r["类别"] == category}
    found = _unique(table_rows(read_document(artifacts)))
    wrong = [k for k, v in wanted.items() if found.get(k) is not None and found[k] != v]
    if wrong:
        return outcome(False, "Incorrect amounts: " + ", ".join(wrong))
    if any(found.get(k) is None for k in wanted):
        return unavailable("missing or ambiguous category amount")
    return outcome(True, "All applicable row amounts agree with the policy.")


def check_groups(artifacts, materials):
    employees = {r["行号"]: r["员工"] for r in ledger(materials)}
    actual = table_rows(read_document(artifacts))
    if {i for i, _, _ in actual} != set(employees):
        return unavailable("cannot identify the complete set of employee rows")
    for section in {s for _, _, s in actual}:
        seen = set()
        previous = None
        for row, _, _ in (r for r in actual if r[2] == section):
            employee = employees[row]
            if employee != previous and employee in seen:
                return outcome(False, "An employee's rows are split within a table.")
            previous = employee
            seen.add(employee)
    return outcome(True, "Employee rows stay together within each table.")
