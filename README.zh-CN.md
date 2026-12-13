# practice2bench

**[v0.3.0 稳定版](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.0) · Python 3.11+ · MIT**

把工作里一次需要专业判断的决定做成一道能试做、能复核、能返修的题。专家可以带着机构委托、几份材料或一段 Agent 会话开始。出题助手负责整理材料、追问依据和准备对照答卷。专家决定哪些做法合格，机构按原有流程选题、审核和收录。

[English](README.en.md) · [专家第一题](docs/expert.md) · [发布与验收](docs/release-v0.3.0.md) · [M3 任务卡](docs/tasks/M3.md) · [v0.2.0 评审](docs/review.md)

## 先审一道题

一张返修单在 16:00 刚好通过复验，另一张更早通过却被重新打开。交接时该算几张？先自己判断，再看检查器有没有错拒一份只改变行序的正确答卷。

安装 [uv](https://docs.astral.sh/uv/) 和 Git 后在新目录运行。首次安装需要下载依赖，演练本身离线运行，无需模型账号。

~~~sh
git clone --branch v0.3.0 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

打开 `runs/first-task/review.html`，读完题面和材料再展开复核记录。页面含访谈与答案，只供出题人查看。`solver/` 是试做材料，`reviewer/` 另含判据与样本，两者都是待复核草稿。重复演练请省略 `--out` 或另选新目录。

全部材料和访谈都是合成的，判断式评分使用预录结果。示例能检验命题流程。专家是否更省时、题目在同等预算下能否区分前沿模型，还需实际试点。

## 从自己的委托开始

在安装了 p2b 的环境中，给能调用终端的出题 Agent 这段话，并提供一份已获准使用的工作说明。

> 请先运行 `p2b author guide`，按里面的方法陪我出第一道题。先用业务语言复述谁委托我做什么、谁用结果、要做哪个决定。每次只问一个会改变判断的问题。等我确认后再写题。不要自动上传、批准或扫描其他项目。

在源码目录用 `uv run --locked p2b` 代替 `p2b`。可从委托直接起步，也可指定一组项目材料让助手找出值得讨论的工作。选用历史会话时由你指定来源。先给参考解和先做独立试答两种顺序都可用。[出题指南](docs/expert.md) · [预检与交接](docs/submission.md) · [安装与升级](docs/release-v0.3.0.md)

## 同一套判据也能用来做回归测试

![专家与出题 Agent 访谈，p2b CLI 校验题包、调度被测 Agent 与 judge，并在本地记录结果。](docs/images/architecture.png)

*图中右下角记录的是 v0.1.0 的接入范围。v0.2.0 已支持 Codex、Claude Code、OpenCode 和 Antigravity。*

专家先确认仅凭当时材料就能作答，再说明哪些要求必须满足。出题 Agent 据此起草判据，之后才揭开候选终稿。CLI 核对判据引用的原文，用错答和不同的合理答案检验评分边界。作答和判分通过外部 harness 调用，CLI 不内置模型 SDK。运行前可用 `--plan` 查看各方会收到什么。

[配套设计文章](https://zyxooo.com/practice2bench/)解释了为什么按这个顺序出题，文末的试用示例基于 v0.1.0。[v0.2.0 验收记录](docs/release-v0.2.0.md)使用合成案例验证流程。一次盲访谈要花多久、判据能否保留专家的判断、报告是否影响保留或回滚配置的决定，仍需用真实工作检验。

## 复现差旅回归题

在上面的源码目录运行另一个离线示例。

~~~sh
uv run --locked p2b demo --offline --out runs/replay
~~~

重放导入 15 条日志记录，选取一次报销误判，生成含 6 条判据的题包 `runs/replay/task`。里面的 `p2b/interview.md` 解释出题依据，`p2b/samples/` 保存对照。再次运行时选一个新的 `--out` 目录。省略 `--out` 时自动在 `runs/` 下新建目录。独立安装 CLI 可用 `uv tool install "git+https://github.com/shihao-zhang/practice2bench.git@v0.3.0"`。示例命令从源码仓库根目录执行。

| 样本 | 预期结果 | 可以复核的判断 |
| --- | --- | --- |
| 原错误输出 | `valid_fail` | 原报 2180 元，住宿超过实际城市上限、餐费和餐补重复、无票先报。 |
| 正确输出 | `pass` | 按制度逐行核定后应报 1740 元。 |
| 不同但正确的输出 | `pass` | R08 单列待补，本次计零元。 |
| 相邻题 | 在变体题包中通过 | R03 城市改为上海，该笔可报 600 元，总计 1940 元。 |

> **Python 检查脚本以当前账户权限执行。** 内置演示核对随包发布的脚本摘要。收到外来题包时，先审阅 `p2b/checks/` 及它们导入的文件。确认可信后，为本次调用显式加 `--trust-checks`。陌生代码需要独立的执行环境。[检查脚本与判分](docs/verify.md)

## 选一段自己的工作出题

用 `--harness` 指明会话来源，自己选择 t₀、t₁ 和材料快照。下面的编号只适用于合成会话。确认仅凭当时材料足以作答，再执行 `slice attest`。会话 A 负责准备，先看交给主持者的内容清单。

~~~sh
uv run --locked p2b import examples/travel-expense/trace/session.jsonl --harness codex --out runs/episode.json
uv run --locked p2b episode show runs/episode.json
uv run --locked p2b slice runs/episode.json --t0 8 --t1 9 --materials examples/travel-expense/materials --final examples/travel-expense/final --test-point full_delivery --out runs/slice
uv run --locked p2b slice attest runs/slice
uv run --locked p2b pack init runs/slice --id expense-01 --family expense --out bench/expense-01
uv run --locked p2b author context bench/expense-01 --interview --include-materials --recipient "my authoring Agent" --plan
~~~

A 将最后一条命令的 `--plan` 换成 `--json`，将含开场提示的访谈包交给全新的会话 B。B 在没有文件工具的环境中访谈专家并起草判据。A 对 B 的揭开前记录执行 `p2b author audit-transcript TASK TRANSCRIPT`，再揭开候选终稿、核对每项依据、准备对照并校验题包。材料不全的题进入经验档案。访谈日志和真实题库留在私有目录。[出题 Skill](skills/p2b-author/SKILL.md) · [命令与判据格式](docs/authoring.md)

## 四家 harness 与两种题

被测组合由 **harness 快照和模型**组成。快照记录指令文件、Skill、权限与相关设置来源，凭证只保留引用。运行 `p2b harness list --json` 查看本机版本和能力。每家均提供轨迹导入、快照与恢复、无工具作答及 judge 调用，实跑需要相应 CLI 和可用模型。各家的使用指南列出依赖与实测范围。

| Harness | 轨迹来源 | 文档模式 |
| --- | --- | --- |
| [Codex](docs/adapters/codex.md) | 本机 rollout JSONL | 原生 `codex exec`，受限的指令与模型请求 |
| [Claude Code](docs/adapters/claude-code.md) | 指定的项目会话 JSONL | `claude --print`，可用托管账号或显式本机服务 |
| [OpenCode](docs/adapters/opencode.md) | 官方会话导出 JSON（v2 用 `opencode session export`） | `opencode run`，模型 ID 含路由信息 |
| [Antigravity](docs/adapters/antigravity.md) | 指定会话的原生日志 | `agy` 流式调用，按调用校验工具策略 |

`tools: none` 是旧题和新题的默认值。它比较模型、支持的运行参数和选定的指令文本。只改 MCP 设置且有效输入相同时，报告会给出“差异不足以判断”。`tools: sandboxed` 让 harness 在材料的临时副本上使用受控工具，按允许的路径写入交付文件。运行前查看 `--plan` 列出的工具、写入范围、联网限制、超时与预算。环境缺少可验证的隔离能力时，运行器会返回明确原因。OpenCode 的工具题需要 WSL 或 Linux 容器。默认工作区工具可以列举文件、读取文本、通过受限 SQL 计算 CSV、写入临时草稿与指定交付物。可选 Python 工具需要预先准备本机 Docker 镜像。[工具清单与环境](docs/workspace.md) · [恢复演练](docs/run.md)

## 在 Linux 上复现三厂商实验

仓库的 GitHub Actions 工作流会在临时 Linux 主机上安装 CLI，用两次独立的模型会话演练出题，再让两个组合交替作答。Claude Code 调用阿里巴巴 Qwen，OpenCode 调用 IBM Granite，独立的 Claude Code judge 调用微软 Phi。三份权重都从各家的官方仓库下载到 runner，并核对固定版本和 SHA-256。三个推理端点仅监听同一隔离网络中的回环地址。实验结束后保存合成访谈、审计、产物、判分和报告。

可以在有写权限的仓库或自己的 fork 中，打开 Actions → **Three-vendor release trial** → **Run workflow**。完成后下载 `synthetic-trial` 查看 `report.md`、`totals.json` 与每条原始判据。也可以直接查看本版已保存的实测结论。这条路线无需模型账号。[工作流与执行步骤](.github/workflows/three-vendors.yml) · [固定权重清单](scripts/acceptance/three_models.json) · [发行证据](docs/release-v0.2.0.md)

## 使用自己的模型账号交替作答

下列命令适用于已登录 Codex、Antigravity 且有相应模型额度的账号。从离线示例继续。若已完成两会话出题，把命令中的 `runs/replay/task` 换成自己的冻结题包目录。被测模型来自 OpenAI 和 Google，judge 通过 Antigravity 调用 Anthropic 模型。请按账号可用模型替换具体 ID。快照发现目录设为公开示例，仓库级指令也可能进入清单。先校准对照样本，预览发送内容。

~~~sh
uv run --locked p2b harness list
uv run --locked p2b pack calibrate runs/replay/task --judge fake
uv run --locked p2b snapshot --harness codex --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-A
uv run --locked p2b snapshot --harness antigravity --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-B
uv run --locked p2b combo create --harness codex --snapshot bench/snapshot-A --model gpt-6.2-astra --out bench/a.yaml
uv run --locked p2b combo create --harness antigravity --snapshot bench/snapshot-B --model "Orchestrator (Carbon)" --out bench/b.yaml
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:Claude Sonnet 5.5 (Low)" --timeout 480 --budget 3600 --out runs/comparison --plan
~~~

查看接收方和输入后再运行。顺序为 A、B、A、B。若每次都完成作答，两个需要模型判断的判据共触发八次独立评分请求。每份运行记录包含组合、请求模型、实际报告模型、产物、逐项结果与数据去向。

~~~sh
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:Claude Sonnet 5.5 (Low)" --timeout 480 --budget 3600 --out runs/comparison
uv run --locked p2b report runs/comparison --format md
~~~

每组两次用于观察调度，低于方向判断所需次数。正式比较前先登记预期，重复运行 A 估计波动。每组至少 5 次有效作答、A/A 至少 4 次、双侧 Fisher 检验 p ≤ 0.05，且差异超过观察到的波动，报告才给出方向。能力分母只计通过和有效失败。关键失败单列，确定性硬约束失败与 judge 故障同时发生时，两项证据都保留。三组及以上逐对比较。[组合与交替调度](docs/harness.md) · [报告解释](docs/scoring.md)

对照样本记录来源。可计分题缺少独立的“不同但正确”样本时会提示复核。边界覆盖按判据列出能识别错误和能接受合理答案的样本。当比较覆盖至少两家已知模型厂商、每个组合都有有效作答，且所有有效作答都违反同一条判据时，报告标为 `suspect_task`，暂从能力分母中移出，供专家检查材料与判据。复核结论用 `p2b task review TASK --resolve "说明"` 记录。未经独立盲标的判据仍需人工复核。

## 数据去向与兼容性

| 命令 | 输入和接收方 |
| --- | --- |
| `import`、`episode`、`slice`、`pack init/validate`、`author reveal/audit-transcript`、`combo`、`task review`、`report` | 读写选定的本机文件。`snapshot`、`restore` 与 `harness list` 可查询本机 CLI。 |
| `author context` | 上下文输出到标准输出。交给主持者后，其模型服务会看到清单列出的材料。揭开后才加入候选终稿。 |
| `run` | 所选 harness 的模型服务收到题面、冻结对话、可见材料与选定指令。使用工作区工具时，工具返回的片段进入作答上下文。`--plan` 同时列出作答和判分接收方。 |
| `verify`、`pack calibrate` | 可信脚本在本机执行。按每条判据把必要引文与产物交给显式选定的 judge。`--plan` 列出文件、字节数和接收方。`--judge fake` 使用本地预录判定。 |
| `demo` | 重放公开合成题。`--offline` 使用预录判分。在线调用的计划存入输出目录的 `plan.json`。 |

judge 必须来自与全部被测模型不同的厂商。遇到同厂商、未锁定模型或厂商未知时，照常执行确定性检查，需要 judge 的判据标为 `undecidable` 并写明原因。`verify` 可读取产物旁的运行记录，或通过 `--combo` 显式声明来源。保持真实会话、题包、快照和运行记录私有。

`--agent`、`--config`、`p2b config snapshot` 与 `p2b config restore` 原定在 v0.3.0 移除。为兼容旧工作流，本版继续保留这些别名并显示迁移提示。分别改用 `--harness`、`--combo`、`p2b snapshot` 与 `p2b restore`。旧题包和旧运行记录仍可读取。[合成示例](examples/travel-expense/README.md) · [变更记录](CHANGELOG.md)
