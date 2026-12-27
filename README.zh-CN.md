# practice2bench

**从你熟悉的一份交付物，做出一道同行和 AI 都能独立试做的题。** 只记得一个项目、两张实验表，或一版交给投资经理的摘要，也可以开始。出题助手帮你找到值得委派的工作，整理材料和评分依据。你来判断哪些结果能采用，哪些还缺证据。

**[v0.5.0rc1 候选版下载](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1) · [v0.3.1 稳定版](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [English](README.en.md)**

[设计文章](https://zyxooo.com/practice2bench/) · [专家第一题](docs/expert.md) · [试用与反馈](docs/try-v0.5.md) · [机构试点](docs/pilot.md)

## 五分钟体验

**“老客户的年订阅额增长了 12%，按客户家数计算的续约率也提高了。”** 明早开投委会，你会让这句话原样进材料吗？

**想直接看？** 从[候选版](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1)下载 `practice2bench-0.5.0rc1-demo.zip`，解压后打开 `index.html`。也可以安装 Git 和 [uv](https://docs.astral.sh/uv/)，在新目录运行以下命令。首次安装需要联网，演练无需模型账号。

~~~sh
git clone --branch v0.5.0rc1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

打开 **`runs/first-task/review.html`**，先读委托和材料，记下自己的判断和理由。再比较两份匿名意见，决定各自能不能用。展开复核记录，看看换一条评分标准会改变哪些结果。

**更熟悉科研？** 用 `uv run --locked p2b author demo --case research --out runs/paper` 复审一篇水文论文。摘要声称误差降了 20%，你会给编辑什么意见？[两组练习与单条件变体](docs/practice.md)

## 它怎么工作

![专家带来委托或工作材料，出题 Agent 访谈并起草判据，p2b 校验、预检、分版导出，再运行和评分。](docs/images/architecture.png)

- 助手先还原谁在什么时间、拿什么材料做什么决定。你可以纠正、补充或放弃。需要找记录时，先限定一个项目和范围。
- 独立访谈者先记下你的第一答，再讨论模型可能错在哪里。助手起草判据，程序核对引文、版本和提示记录。数字可以用代码复算。
- 先判匿名答卷，再看机器意见。修改标准后对照旧卷，并拿新答卷复核。同行先独立试做，机构按自己的标准决定难度和收录。

## 出你的第一道题

新开一个能访问本机终端的 Agent 会话。可以暂时不提供文件，先发这一句。

> 先运行 `p2b author guide`，从我平时的工作里帮我找第一道题。

在源码目录把命令换成 `uv run --locked p2b author guide`。有委托就直接说，没有题可以先聊工作。只有当你指定可用范围后，助手才应去查记录。[出题 Skill](skills/p2b-author/SKILL.md) · [工作清单与随手记](docs/discovery.md) · [从委托到题包](docs/authoring.md)

## 题出好之后

1. **交给同行或机构。** `p2b pack triage TASK --plan` 预览匿名复核，`p2b pack preflight TASK --json` 检查缺证和阻断项。只把作答版交给试做者。`p2b pilot report` 分列专家工时、机构收录与独立复测。[分版交接](docs/submission.md) · [试点方法](docs/pilot.md)
2. **检验自己的 Agent。** 先重复相同配置估计波动（A/A），再交替比较模型或工具（A/B）。多处配置同时改变时，只比较整体表现。评分模型须与所有被测模型来自不同厂商。[配置与运行](docs/harness.md) · [读懂报告](docs/scoring.md)

## 支持的工具

| Harness | 导入轨迹 | 无工具作答 | 工具题 | 担任 judge |
| --- | :---: | :---: | :---: | :---: |
| [Codex](docs/adapters/codex.md) | ✓ | ✓ | ✓ | ✓ |
| [Claude Code](docs/adapters/claude-code.md) | ✓ | ✓ | ✓ | ✓ |
| [OpenCode](docs/adapters/opencode.md) | ✓ | ✓ | ✓ | ✓ |
| [Antigravity](docs/adapters/antigravity.md) | ✓ | ✓ | ✓ | ✓ |

四家均可指定文件导入，按项目和时段找会话目前仅支持兼容的 Codex 目录。实跑需相应 CLI、模型权限和可验证的隔离环境。OpenCode 工具题需要 WSL 或 Linux 容器。[环境和限制](docs/workspace.md)

## 数据去向与安全

| 操作 | 谁能看到什么 |
| --- | --- |
| `work` | 单项目清单和笔记以明文保存在私有目录。本机读整份记录和给助手展示选段分别确认。撤回清单不会删除已导出的副本。 |
| 导入、切片、简报、审计、预检、试点记录、报告、导出 | CLI 处理指定的本机文件。出题对话中提供的内容会被当前 Agent 服务看到。审题页含答案和私有笔记，不能当作题面发送。 |
| `snapshot`、`restore`、`harness list` | 可调用本机 CLI。快照可能包含私有指令和配置，请留在私有目录。 |
| `author context` | 输出到终端。转交给主持者时，其模型服务收到清单中的内容。盲访谈用 `--interview`。 |
| `run` | 选定的 harness 接收题面、冻结对话、材料和指令。工具返回的内容会进入作答上下文。 |
| `verify`、`pack calibrate` | 可信检查脚本在本机执行。所选 judge 收到单条判据、选定的主张、必要引文与答卷。`--judge fake` 只重放本地记录。 |
| `author demo`、`demo --offline` | 使用合成材料和本地记录。差旅演练切换到在线模式后，会调用指定的模型服务。 |

用 `--plan` 预览上下文、运行、判分和导出。judge 不可用时，报告将确定性检查与完整通过率分开列出。[快照与恢复](docs/run.md) · [检查和评分](docs/verify.md)

> **Python 检查脚本使用当前账户权限。** 收到外部题包时先审阅 `p2b/checks/` 及其依赖。确认可信后才为单次调用加 `--trust-checks`。陌生代码需要独立环境。

## 验证范围

演练使用合成材料和预录判断。两份变体另有独立模型试答与人工复核问题，首次评分故障和重评结果均保留在[验收记录](docs/release-v0.5.0rc1.md)。专家能省多少时间、机构能否多收有区分力的题，仍需真实试点。

## 兼容性

旧题包与运行记录可读。原工单演练使用 `p2b author demo --case repair`，[差旅回归题](examples/travel-expense/README.md)继续可用。旧判据的零权重仍保留原义。[变更记录](CHANGELOG.md)
