# practice2bench

**把一次专业判断做成一道能交给同行和 AI 独立试做的题。** 带来一份委托、几份获准使用的材料，或者一次你曾纠正的错误。出题助手帮你整理题面、核对证据、试判不同答案。哪些判断值得考，哪些做法可以接受，由专家决定。

**[v0.4.0rc1 候选版](docs/release-v0.4.0rc1.md) · [v0.3.1 稳定版](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [English](README.en.md)**

[设计文章](https://zyxooo.com/practice2bench/) · [专家第一题](docs/expert.md) · [机构试点](docs/pilot.md)

## 五分钟体验

**“老客户的年订阅额增长了 12%，按客户家数计算的续约率也提高了。”** 明早开投委会，你会让这句话原样进材料吗？

安装 Git 和 [uv](https://docs.astral.sh/uv/)，在新目录运行以下命令。首次安装需要联网，演练无需模型账号。

~~~sh
git clone --branch codex/v0.4-integration --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

打开 **`runs/first-task/review.html`**，读完台账和确认函，先在两份匿名意见中做选择。再看评分标准为何误拒了一份推导扎实的答案，却放过了结论碰巧正确的错答。

**更熟悉科研？** 用 `uv run --locked p2b author demo --case research --out runs/paper` 复审一篇水文论文。新站点上的误差下降了 20%，能把结论写到新流域吗？[两组练习与单条件变体](docs/practice.md)

## 它怎么工作

![专家带来委托或工作材料，出题 Agent 访谈并起草判据，p2b 校验、预检、分版导出，再运行和评分。](docs/images/architecture.png)

- 专家和助手先对齐工作，确认接手人真正看得到的材料。轨迹可选。独立主持人在看不到候选终稿的情况下，逐次核实会改变判断的证据。
- 助手起草判据，程序核实引文、版本和对照结果。数字可以用代码复算，专业判断要说明依据，个人偏好可以只留作反馈。
- 同行先独立试做，再看判据。题面有缺口或异解被误拒时，先返修、再复核。机构沿用自己的选题和收录标准。

## 出你的第一道题

把下面的话交给能使用本机终端的出题 Agent，附上你授权它查看的材料范围。

> 先运行 `p2b author guide`。我想从一次曾经退回、纠正或叫停的工作出题。请先复述谁需要什么成果、用它做什么决定。每次只问一个能改变判断的问题。确认题面和材料后再出题。不要代我批准、外发材料或扫描其他项目。

在源码目录用 `uv run --locked p2b` 代替 `p2b`。[出题 Skill](skills/p2b-author/SKILL.md) · [从委托或轨迹开始](docs/authoring.md)

## 题出好之后

1. **交给同行或机构。** 运行 `p2b pack preflight TASK --json` 检查证据和缺少的反例。只把作答版交给试做者。通过 `p2b pilot report` 分开看专家工时、机构收录和独立复测结果。[分版交接](docs/submission.md) · [试点方法](docs/pilot.md)
2. **检验自己的 Agent。** 先重复相同配置估计波动（A/A），再交替比较模型或工具（A/B）。多处配置同时改变时，只比较整体表现。评分模型须与所有被测模型来自不同厂商。[配置与运行](docs/harness.md) · [读懂报告](docs/scoring.md)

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
| 导入、切片、简报、审计、预检、试点记录、报告、导出 | CLI 处理指定的本机文件。出题对话中提供的内容会被当前 Agent 服务看到。审题页含答案和私有笔记，不能当作题面发送。 |
| `snapshot`、`restore`、`harness list` | 可调用本机 CLI。快照可能包含私有指令和配置，请留在私有目录。 |
| `author context` | 输出到终端。转交给主持者时，其模型服务收到清单中的内容。盲访谈用 `--interview`。 |
| `run` | 选定的 harness 接收题面、冻结对话、材料和指令。工具返回的内容会进入作答上下文。 |
| `verify`、`pack calibrate` | 可信检查脚本在本机执行。所选 judge 收到单条判据、选定的主张、必要引文与答卷。`--judge fake` 只重放本地记录。 |
| `author demo`、`demo --offline` | 使用合成材料和本地记录。差旅演练切换到在线模式后，会调用指定的模型服务。 |

用 `--plan` 预览上下文、运行、判分和导出。judge 不可用时，报告将确定性检查与完整通过率分开列出。[快照与恢复](docs/run.md) · [检查和评分](docs/verify.md)

> **Python 检查脚本使用当前账户权限。** 收到外部题包时先审阅 `p2b/checks/` 及其依赖。确认可信后才为单次调用加 `--trust-checks`。陌生代码需要独立环境。

## 验证范围

演练用合成材料和预录判断，停在待人复核。两道原题另做过独立模型试答，科研题首次评审的引文定位失败也保留在[验收记录](docs/release-v0.4.0rc1.md)。真实专家能节省多少时间、机构能多收多少道有区分力的题，需要实际试点。

## 兼容性

旧题包与运行记录可读。原工单演练使用 `p2b author demo --case repair`，[差旅回归题](examples/travel-expense/README.md)继续可用。旧判据的零权重仍保留原义。[变更记录](CHANGELOG.md)
