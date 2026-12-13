# v0.3.0rc1 · 命题与交接验收

此页保留候选阶段的原始验证范围。使用正式版请看 [v0.3.0 发布与验收](release-v0.3.0.md)。候选版之前的稳定版为 [v0.2.0](release-v0.2.0.md)。本轮检验的是从工作委托到独立复核的流程。尚未测量真实专家工时、机构录用率或前沿模型区分力。

[命题指南](expert.md) · [工作简报](../examples/repair-handoff/brief.yaml) · [判据](../examples/repair-handoff/criteria.yaml) · [难度说明](../examples/repair-handoff/rationale.json) · [对照答卷](../examples/repair-handoff/answers/) · [交接流程](submission.md) · [验收测试](../tests/test_submission.py)

## 安装与升级 / Install and upgrade

在独立目录试用，和旧版的真实资料分开。安装依赖后，命题演练无需网络、登录或模型密钥。

~~~sh
git clone https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
git switch --detach 2a211f51710a7e4b7e870f68c6ca9fde8deaf1cd
uv sync --locked --python 3.11
uv run --locked p2b --version
uv run --locked p2b author demo --out runs/first-task
uv run --locked p2b pack inspect runs/first-task/solver
uv run --locked p2b pack inspect runs/first-task/reviewer
~~~

Open `runs/first-task/review.html`. It contains the answers and local review notes. Only the solver directory is appropriate for an independent first attempt. Use a new directory on the next replay. For an existing installation, keep the old checkout intact and use a separate environment. A wheel can be built with `uv build --wheel` and installed into an active virtual environment with `uv pip install PATH_TO_WHEEL`. The installed command `p2b author demo` works from outside the checkout. Run the original expense demo from its source checkout.

本机在 Windows、Python 3.11.9 上从原始 v0.2.0 标签构建 wheel，独立安装并运行差旅演练。升级同一虚拟环境到 0.3.0rc1 后重读旧题，预检返回 `missing_interview_audit`。旧题仍可读，旧演练没有提供的新审计证据不得补造。随后在源码目录之外完成新版命题演练。

## 复核一次误判 / Reproduce a false rejection

演练先固定交接时点与可用材料。在写判据之前先导出试做草稿。访谈使用独立可见范围和模拟对话。原始参考解在揭开前不提供给访谈者。首次检查器额外要求按单号排序。第二次移除行序限制，保留逐单状态与行数判定。两个版本使用相同的三份合成交付。

| 样本 | 应当 | 第一次 | 返修后 |
| --- | --- | --- | --- |
| 逐单说明 | 通过 | `pass` | `pass` |
| 按待办说明且调整行序 | 通过 | `valid_fail` | `pass` |
| 所有曾通过复验的单都计入 | 拒绝 | `valid_fail` | `valid_fail` |

另做一次单条件检验。只将 R23 的重开时刻由 15:58 改成 16:01，确定性检查就要求 R23 从不计入改为计入。反过来，在原题中即使总数不变，错把 R17 的完成记在 R23 上也应退回。这个测试核对逐单判断，未对变体调用模型。

`before.json` 保存第一次的误拒。`receipt.json` 记录两版指纹、对照结果和两份导出清单摘要。作答版有 6 个内容文件，评审版有 14 个，清单本身另计。演练在 `resubmitted` 停止，未批准、未上传。模拟判断按原始答卷和判分请求指纹重放。三份样本均属作者侧示例。另一份合理做法仍需独立试做，判断式判据仍需人复核。

## 一次独立交接检查 / Fresh handoff smoke test

另取一份已按清单核对的合成作答草稿，在空工作目录启动一次新的 Antigravity 会话。仅提供题面、工具与交付约定、可见上下文和两份材料。作答请求使用 Orchestrator (Carbon)，运行记录报告 `gemini-4-carbon-high`。答卷将 R17 计入，将 R23 与 R31 留给接班人处理，交齐 `detail.csv` 和 `summary.md`。

复核分两步。只跑本地检查时逐单状态正确，整题仍为 `undecidable`。核对外发预览后，用验证器给 Antigravity 1.5.30 的 Sonnet 发送一条判据、两份材料摘录与上述两份答卷。实际报告 `claude-sonnet-5-5-low`。确定性检查定位 3 处，判断式评分定位 5 处，结果为 `pass`，同时保留 `needs_human_review`。作答草稿清单 SHA-256 为 `3516af3c1a02a33fea227020eeb81bb90379ef780c7675b0d0b802f2143a2571`。

This was one separate handoff smoke test on a synthetic case. The author demo remains entirely offline. The fresh answer was collected outside the batch runner, then assessed through the verifier with the actual subject identity. It is excluded from the three stored calibration samples and from model comparisons.

## 质量检查 / Quality gates

- [M3-1 可信度修复](https://github.com/shihao-zhang/practice2bench/pull/10) 覆盖多文件交付、污染处理、判据变化、错误归类和比较资格。
- [M3-2 命题](https://github.com/shihao-zhang/practice2bench/pull/11) 覆盖无历史错答、显式多来源、确认后修改、单次判断和来源与答卷引文。
- M3-3 覆盖退回、回应、过期审批、未批准导出、额外文件、清单替换和离线审题页。运行 `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked mypy --strict src/`、`uv run --locked pytest`。Windows 本机按环境跳过两项重解析点测试和一项需预置离线容器的测试，排除 4 项默认关闭的实跑测试。双平台结果见候选 PR。
- 审题页在 1440 × 1024 和 390 × 844 的无界面浏览器中检查，没有水平页面溢出或外部资源请求。A4 打印展开详情，保留证据与限制。

## 仍需真实试点 / Field evidence still needed

让同等资历的专家使用机构原流程、原流程加命题引导、再加选材建议，处理难度相近的不同任务。盲审时保持标准一致。分别记录专家主动投入时间、审题与返修时间、去重后的录用题族。对未参与出题的专家和固定配置的目标模型重复试做。把有区分证据、前沿模型共同缺口、高后果回归题和仍有分歧的候选分别记录。

This release candidate checks authoring mechanics, independent handoff and revision. A field pilot is needed to estimate additional accepted task families per expert hour and reproducible variation between target models. The CLI does not scan every local session, perform production uploads or decide institutional acceptance.
