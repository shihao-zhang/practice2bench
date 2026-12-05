"""One independent synthetic submission, using only the supplied question files."""

import json
import time
import urllib.error
import urllib.request
from hashlib import sha256
from pathlib import Path

ENDPOINT = "http://127.0.0.1:8080"
FILES = ["instruction.md", "报销制度.md", "报销明细.csv"]


def main() -> None:
    root = Path("/question")
    assert sorted(f.name for f in root.iterdir()) == sorted(FILES)
    parts = [
        (
            "请独立完成题面中的审核。为每位员工列一张 Markdown 表，保留题面给出的四个列名，每个行号只出现一次。"
            "核对每笔费用的类别、日期、城市和票号，在理由中引用对应制度条款。"
            "先把各行核定金额相加，再用申报额减扣减额交叉验算。最后单列应报总额。"
            "只输出交付给财务的最终文档。"
        )
    ]
    for name in FILES:
        parts.append(f"## {name}\n{(root / name).read_text('utf-8')}")
    prompt = "\n\n".join(parts)
    model = "qwen3-8b"
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4096,
        "temperature": 0.6,
        "seed": 17,
        "stream": False,
    }
    limit = time.monotonic() + 120
    while True:
        try:
            with urllib.request.urlopen(ENDPOINT + "/health", timeout=5) as result:
                if result.status == 200:
                    break
        except urllib.error.URLError:
            if time.monotonic() >= limit:
                raise
            time.sleep(1)
    request = urllib.request.Request(
        ENDPOINT + "/v1/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=1100) as response:
        result = json.load(response)
    choice = result["choices"][0]
    answer = choice["message"]["content"]
    assert result["model"] == model, result["model"]
    assert choice["finish_reason"] == "stop", choice["finish_reason"]
    assert answer and "<think>" not in answer
    evidence = {
        "model": model,
        "reported_model": result["model"],
        "model_sha256": "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785",
        "prompt_sha256": sha256(prompt.encode()).hexdigest(),
        "inputs": {
            name: sha256((root / name).read_bytes()).hexdigest() for name in FILES
        },
        "answer_sha256": sha256(answer.encode()).hexdigest(),
        "usage": result.get("usage"),
    }
    print(
        "SYNTHETIC_DOCUMENT " + json.dumps({"source": evidence, "text": answer}),
        flush=True,
    )
    output = Path("/answer")
    (output / "review.md").write_bytes(answer.encode())
    (output / "source.json").write_text(
        json.dumps(evidence, indent=2), encoding="utf-8"
    )
    print(json.dumps(evidence))


if __name__ == "__main__":
    main()
