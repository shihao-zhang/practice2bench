# Test a harness and model together

`p2b harness list --json` shows available adapters, installed CLI versions and declared capabilities. Select the source harness when importing a trace. The document runner and judge both use the selected harness's isolated document API. A missing capability produces a structured error.

| Harness argument | Input | Adapter guide |
| --- | --- | --- |
| `codex` | Rollout JSONL | [Codex](adapters/codex.md) |
| `claude-code` | Project session JSONL | [Claude Code](adapters/claude-code.md) |
| `opencode` | JSON from `opencode session export` | [OpenCode](adapters/opencode.md) |
| `antigravity` | Native `transcript_full.jsonl` | [Antigravity](adapters/antigravity.md) |

Use the same harness argument to audit an interview. For example, `p2b author audit-transcript TASK session.local.json --harness opencode` parses the native export and compares the pre-reveal records against the candidate markers. The audit scans the original text fields as well as normalized messages, including fields omitted from the working Episode. The source digest links the two views of the same input. Select a private transcript for this operation. Its results contain counts and a fingerprint.

## 使用自己的模型账号交替作答

下列命令适用于已登录 Codex、Antigravity 且有相应模型额度的账号。先按照[差旅演练](../examples/travel-expense/README.md)生成 `runs/replay/task`。若已完成两会话出题，把命令中的 `runs/replay/task` 换成自己的冻结题包目录。被测模型来自 OpenAI 和 Google，judge 通过 Antigravity 调用 Anthropic 模型。请用各家 CLI 实际可用的模型 ID 替换尖括号内的占位符。`p2b harness list` 只列出已安装的客户端和适配器能力。快照发现目录设为公开示例，仓库级指令也可能进入清单。先校准对照样本，预览发送内容。

~~~sh
uv run --locked p2b harness list
uv run --locked p2b pack calibrate runs/replay/task --judge fake
uv run --locked p2b snapshot --harness codex --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-A
uv run --locked p2b snapshot --harness antigravity --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-B
uv run --locked p2b combo create --harness codex --snapshot bench/snapshot-A --model "<你的 Codex 模型 ID>" --out bench/a.yaml
uv run --locked p2b combo create --harness antigravity --snapshot bench/snapshot-B --model "<你的 Antigravity 模型 ID>" --out bench/b.yaml
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:<第三家厂商的 judge 模型 ID>" --timeout 480 --budget 3600 --out runs/comparison --plan
~~~

查看接收方和输入后再运行。顺序为 A、B、A、B。若每次都完成作答，两个需要模型判断的判据共触发八次独立评分请求。每份运行记录包含组合、请求模型、实际报告模型、产物、逐项结果与数据去向。

~~~sh
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:<第三家厂商的 judge 模型 ID>" --timeout 480 --budget 3600 --out runs/comparison
uv run --locked p2b report runs/comparison --format md
~~~

每组两次只用于检验调度。要判断差异方向，先收集独立 A/A 基线，再用同一题目和判据交替运行。[比较条件](scoring.md)

## Create a combination

~~~sh
p2b import examples/travel-expense/trace/session.jsonl --harness codex --out bench/episode.json
p2b snapshot --harness codex --out bench/snapshot-A
p2b combo create --harness codex --snapshot bench/snapshot-A --model "<model ID>" --out bench/a.yaml
p2b run examples/travel-expense/task --combo bench/a.yaml --out runs/aa --runs 4 --plan
~~~

The YAML records the harness, the snapshot location, its content fingerprint and the requested model. The combination identity is portable across directory moves. Explicit `--model` overrides the snapshot model. Without that flag the harness uses its captured runtime or default selection and records `requested_model: unpinned`. If the harness reports the model it actually used, the run stores that value in `actual_model`. An unavailable actual model stays null. Each record also retains the snapshot manifest, its fingerprint, the harness version, model vendor, phase, sequence and trial number.

`p2b restore bench/snapshot-A` restores the recorded files at the original roots. Supply the same `--home`, `--project` and `--user-root` options used for capture. Use a dedicated profile for a restore rehearsal. The legacy `--agent`, `--config` and `p2b config snapshot/restore` forms still print migration hints in v0.3.1. See the [snapshot and restore procedure](run.md).

## Alternate combinations

Capture a second snapshot or select a second model and create `bench/b.yaml`. Repeat the original combination before beginning the comparison. A single-combination batch is recorded as `aa`. Two or more combinations are recorded as `ab`. With `--interleave --runs 5`, the order for two combinations is A, B, A, B … for ten subject calls in total. Without `--interleave`, each combination completes its own trials first. The budget covers the full batch, including judging. The host freezes the task and its trusted checks before any subject runs.

~~~sh
p2b run examples/travel-expense/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 5 --out runs/ab --plan
p2b report runs/ab --ab COMBO_A COMBO_B --baseline-runs runs/aa --format md
~~~

Use the `combo_sha256` values from `combo create` or `meta.json` as report identifiers. A uniquely identifying snapshot fingerprint works as a legacy alias. A report with three or more selected combinations compares each pair and explains that more comparisons increase chance findings. Each pair has its own sample counts, Fisher test and A/A spread. It lists the changed harness, model and snapshot files. Multiple simultaneous changes support an interpretation at the whole-combination level. Existing v0.1 records keep their original identifiers. See [regression gates](scoring.md).

## Select a judge

Specify `--judge HARNESS:MODEL` on `run` or `verify`. The judge uses a separate empty workspace with only the criterion, artifact and necessary material excerpt. A selected judge must come from a different model vendor than every subject in the batch. The built-in mapping identifies model families and ignores the hosting route. To identify a private alias, add an exact ID to `~/.p2b/vendors.yaml` (or `$P2B_HOME/vendors.yaml`).

~~~yaml
private/approved-judge-v3: anthropic
~~~

Unpinned models and unrecognized vendors cause `judge_vendor_unknown`. A shared vendor causes `judge_vendor_conflict`. In either case the plan lists the withheld criteria, local checks execute and judged criteria are marked `undecidable`. A report presents the reason and remedy at the top. Without an explicit judge, the same local-only policy applies. The local `--judge fake` recording replay supports offline examples without any model call.

The adapter checks the installed version against the SUT snapshot before execution. `--judge-snapshot DIR` pins the judge version without exposing the snapshot to the judge. Otherwise the runner uses a matching harness version from the selected snapshots or captures the installed version before the batch. It checks this value again before the first judge call. External scoring starts after all subject calls so reported model identities across the entire batch inform the vendor check. An unexpected model can further restrict grading. The verdict retains actual requests and reported models.

For standalone `verify`, select the original `artifacts/` directory alongside its `meta.json`, or declare the subject combinations with repeated `--combo`. For a comparison, supply every participating combination. A missing subject identity withholds external decisions. Preview the exact payload with `--plan`. See [executable check trust and judging](verify.md).

## A local judge snapshot

The Linux release trial demonstrates a pinned local judge route. The user vendor table identifies the IBM and Microsoft model IDs. The clients read their explicit endpoint from their own snapshots, while the judge uses its own version and routing settings. The following invocation uses the references generated during the trial. [Setup, source hashes and commands](release-v0.2.0.md#three-model-vendors-on-linux)

~~~sh
p2b run task --combo A/combo.yaml --combo B/combo.yaml --interleave --runs 2 --judge claude-code:phi-3-mini-4k-instruct --judge-snapshot judge/snapshot --out runs/paired --plan
~~~

## Windows acceptance for M2-2

On 2026-12-05, a temporary profile with a synthetic instruction was snapshotted using Codex CLI 0.171.0. Editing that instruction changed the SHA-256 from `a1c7dd57…` to `0d27588d…`. Restoring A replaced one file. The fresh snapshot matched A byte for byte in its full manifest fingerprint.

One live trial on the synthetic travel task requested and reported `gpt-6.2-astra` from OpenAI. It finished in 30.344 seconds. The saved plan matched the preview and the canary remained intact. Four deterministic criteria were met. With no external judge selected, the two judged criteria were marked `undecidable` and the manifest recorded zero grading requests. The trial outcome was `undecidable`.
