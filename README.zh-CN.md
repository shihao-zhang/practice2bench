# practice2bench

把一次需要专业判断的工作做成一道能独立试做、复核和返修的题。题出好后，先用它检验自己在用的 Agent，看看换了模型、指令或工具，还能不能按你的标准交付。也可以请同行独立试做。

**[v0.3.1](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [English](README.en.md)**

[设计文章](https://zyxooo.com/practice2bench/) · [专家第一题](docs/expert.md) · [发布与验收](docs/release-v0.3.1.md)

## 五分钟体验

一张返修单恰好在交班时通过复验，另一张更早通过却又被打开。哪些能算本班完成？安装 Git 和 [uv](https://docs.astral.sh/uv/) 后，在新目录运行。首次安装需要联网，演练离线运行，无需模型账号。

~~~sh
git clone --branch v0.3.1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

打开 **`runs/first-task/review.html`**。先读材料，再展开四份答卷。你会看到一份正确答案因行序不同被误拒。取消多余的排序要求后，它通过了，算错的答卷仍被拒绝。演练使用合成工作和预录判分，停在待人复核。

## 它怎么工作

![专家带来委托或工作材料，出题 Agent 访谈并起草判据，p2b 校验、预检、分版导出，再运行和评分。](docs/images/architecture.png)

- 专家确认工作和可用材料。主持者先在看不到候选终稿的会话里访谈，记录判断依据，再审计和揭开终稿。
- 对同一套判据，既用错答检查会不会放过错误，也用不同的正确做法检查会不会误拒。
- 换配置时按模型和运行它的工具（harness）一起比较。判断式评分使用与所有被测模型不同厂商的 judge。证据不足时报告会明确写出“差异不足以判断”。

## 出你的第一道题

可以带一份委托、几份指定材料，或一段 Agent 会话。轨迹可选。把下面的话交给能调用本机终端的出题 Agent。

> 先运行 `p2b author guide`。请用业务语言复述谁委托我做什么、谁用结果、哪个决定最关键。每次只问一个会改变判断的问题。等我确认后再写题。不要擅自外发材料、批准题目或扫描其他项目。

在源码目录将 `p2b` 换成 `uv run --locked p2b`。 [出题 Skill](skills/p2b-author/SKILL.md) · [从轨迹出题](docs/authoring.md)

## 题出好之后

1. **检验自己的 Agent。** 运行 `p2b harness list` 查看本机能力。先重复同一配置估计波动（A/A），再交替试做（A/B）。若不同厂商的组合都因同一条判据失败，先复核题目。[配置与运行](docs/harness.md) · [读懂报告](docs/scoring.md)
2. **请同行或机构试做。** 运行 `p2b pack preflight TASK --json` 查看证据和缺口，`TASK` 换成冻结题包目录。首次试做只给作答版，之后向审题人单独提供评审版。机构沿用自己的选题和收录标准。[两种试做顺序与分版交接](docs/submission.md)

## 支持的工具

| Harness | 导入轨迹 | 无工具作答 | 工具题 | 担任 judge |
| --- | :---: | :---: | :---: | :---: |
| [Codex](docs/adapters/codex.md) | ✓ | ✓ | ✓ | ✓ |
| [Claude Code](docs/adapters/claude-code.md) | ✓ | ✓ | ✓ | ✓ |
| [OpenCode](docs/adapters/opencode.md) | ✓ | ✓ | ✓ | ✓ |
| [Antigravity](docs/adapters/antigravity.md) | ✓ | ✓ | ✓ | ✓ |

表中为适配器能力。实际使用需对应的 CLI、模型权限与可验证的隔离环境。OpenCode 工具题需要 WSL 或 Linux 容器。[环境和限制](docs/workspace.md)

## 数据去向与安全

| 操作 | 谁能看到什么 |
| --- | --- |
| 导入、切片、简报、审计、预检、报告、导出 | CLI 处理指定的本机文件。出题对话中提供的内容会被当前 Agent 服务看到。审题页含答案和私有笔记，不能当作题面发送。 |
| `snapshot`、`restore`、`harness list` | 可调用本机 CLI。快照可能包含私有指令和配置，请留在私有目录。 |
| `author context` | 输出到终端。转交给主持者时，其模型服务收到清单中的内容。盲访谈用 `--interview`。 |
| `run` | 选定的 harness 接收题面、冻结对话、材料和指令。工具返回的内容会进入作答上下文。 |
| `verify`、`pack calibrate` | 可信检查脚本在本机执行。所选 judge 收到单条判据、必要引文与答卷。`--judge fake` 只重放本地记录。 |
| `author demo`、`demo --offline` | 使用合成材料和本地记录。差旅演练切换到在线模式后，会调用指定的模型服务。 |

用 `--plan` 预览上下文、运行、判分和导出。judge 不可用时，报告将确定性检查与完整通过率分开列出。[快照与恢复](docs/run.md) · [检查和评分](docs/verify.md)

> **Python 检查脚本使用当前账户权限。** 收到外部题包时先审阅 `p2b/checks/` 及其依赖。确认可信后才为单次调用加 `--trust-checks`。陌生代码需要独立环境。

## 验证范围

[合成命题演练](examples/repair-handoff/README.md)、[差旅回归题](examples/travel-expense/README.md) 和 [三厂商实验](docs/release-v0.2.0.md) 可供复核。专家能否更快出题、判据能否保留关键判断、报告能否帮助决定是否回滚，需要真实案例验证。[本版记录](docs/release-v0.3.1.md)

## 兼容性

旧题包和运行记录可读，旧命令别名保留迁移提示。新题包揭开前须审计访谈。[变更记录](CHANGELOG.md)
