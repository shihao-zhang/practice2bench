# v0.5.0rc1 · 从一份工作找到第一题

[下载候选版](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1) · [试用与反馈](try-v0.5.md) · [机构试点](pilot.md) · [English](#english)

本轮邀请专家试两件事。只记得领域、项目或交付物时，助手能否帮你找到一份愿意交给同行的工作？你先作判断，再看其他答卷时，能否发现原先漏掉的合理做法或错误理由？

这是公开预发布版。稳定版仍为 [v0.3.1](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1)，v0.5 包含[上版候选](release-v0.4.0rc1.md)的商业尽调、论文复审和机构试点工具。

## 选一种方式开始

**直接看练习。** 下载 `practice2bench-0.5.0rc1-demo.zip`，解压全部文件，打开 `index.html`。四份练习都是合成案例，无需安装或模型账号。只想试自己的真实工作时，可以跳过示范，避免受例题提示。

**从源码使用。** 安装 Git、uv 和 Python 3.11 或更新版本。首次安装需要联网。用一个新目录，保留原有工作。

~~~sh
git clone --branch v0.5.0rc1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv sync --locked --python 3.11
uv run --locked p2b --version
uv run --locked p2b author guide
~~~

**从 wheel 使用。** 下载发布页的 `practice2bench-0.5.0rc1-py3-none-any.whl`，对照 `SHA256SUMS` 核对文件。在新虚拟环境中用 `python -m pip install ./practice2bench-0.5.0rc1-py3-none-any.whl` 安装，`p2b --version` 应为 `0.5.0rc1`。不要把真实材料放到公开仓库里。

新开一个能用相应终端的 Agent 会话，发下面一句。在源码目录把 `p2b` 换成 `uv run --locked p2b`。

> 先运行 `p2b author guide`，从我平时的工作里帮我找第一道题。

助手先和你还原工作。可以只口述，可以自带委托，也可以指定一个项目，明确哪些资料能在本机查、哪些内容能给助手看。请用[试用记录](try-v0.5.md)留下第一项候选出现的时点，或停下的原因。

## 哪些行为有证据

| 环节 | 已做的检查 | 证据边界 |
| --- | --- | --- |
| [从工作开始](https://github.com/shihao-zhang/practice2bench/pull/24) | 安装版指南的四个合成开场，分别给出时间、反复改稿、两张表和明确委托。Carbon 首轮出现提示，修订后四句均只追问工作范围、用途或时间。Sonnet 复核问法。 | 一次批量回放，不能代表不同模型或真实访谈的成功率。 |
| [在单项目内定位](https://github.com/shihao-zhang/practice2bench/pull/25) | [合成目录](../tests/test_codex_catalog.py)覆盖跨项目和账号、更新时间窗口、同名目录、越界与重绑。四家均验证了指定文件导入。Windows 分进程检查了重开、中文路径和撤回。 | 原生查找只适配已测的 Codex 本机目录结构。没有跨项目扫描，未用真实个人轨迹测召回。 |
| [从线索到委托](discovery.md) | 31 次独立 CLI 调用模拟授权、选择、存取摘要、制作简报、交接和撤回。在一份含 10 条事件的合成会话中，用中性词“上会”匹配第 1 和第 7 条，另确认后才看摘录。访谈包只有核准的委托、空前文、两份材料、交付要求和访谈提示。 | 这是模拟许可和已知线索。程序能核对选段和声明的接收方，无法证实远端消费或记录是否完整。 |
| [第一答和复核](https://github.com/shihao-zhang/practice2bench/pull/26) | 提示披露、第一答出处、判据来源和终稿污染分别报告。对照审核回执检查首答和匹配证据未在重审时丢失。匿名查看在揭开标签与评分前隐藏身份字段。 | 模拟脚本没有证明先前是否受提示，两组题均保留 `unknown`。文字比对不能排除改述，答卷正文仍需检查身份线索。 |
| [六份新卷](review-cases.md) | 未参与原校准的新卷都通过数字复算。专业理由没有对应录音，均为 `undecidable`。故意错标一份合格答卷后，即使覆盖缺口为空也能阻断错放。 | 新卷暂定预期仍需人审。未用人工标签衡量评分准确率。 |

## 离线复现

安装后使用以下命令，每次选择新的输出目录。先打开第一份 `review.html`，作出自己的判断，再比较两份匿名意见。可选择都采用、都退回或还缺证据。页面不会把练习选择写成正式批准。需要给同行独立试做时，只分享获准的 `solver/` 目录。

~~~sh
p2b author demo --out runs/diligence
p2b author demo --case research --out runs/research
p2b author demo --case diligence --variant --out runs/diligence-b
p2b author demo --case research --variant --out runs/research-b
p2b pack triage runs/diligence/task --plan --json
~~~

[匿名复核](submission.md)使用同一组 `seed` 和 `digest`。先给专家看编号答卷，保留理由，再揭开比较。查看已有证据不会调用模型。换卷或改预期后，不再套用上次同名答卷的结果。旧回执缺少逐卷证据时，原审批保留，对照栏显示“不可比较”。

<details>
<summary>做完再看 · 返修、模型试答与仍有争议的判断</summary>

### 四次模拟返修

两道原题和各自变体均模拟了误拒异解与错放错误理由。修订后，两份合格卷通过，另两份分别因理由错误和数字错误被拒绝。结果为 `resubmitted`、`live_calls=0`、`approved=false`。作答版清单与 v0.4 相同。将原题正确答卷放到变体下，原录音失效。尽调的数字已违反硬约束，整卷 `valid_fail`。研究题的数字不变，理由需重评，整卷 `undecidable`。

### 两份新模型答卷

2026-12-18 在 Windows 使用 Antigravity CLI。两道原题复用[上版实跑](release-v0.4.0rc1.md)。本轮让 `gemini-4-carbon-high` 在两个新会话中各收到一份变体的六个作答文件，交付摘要和复算表。每份用 `claude-sonnet-5-5-low` 复核一条判断式判据，数字由脚本复算。首次两次判分都出现故障。随后只改在线评分的返回格式提示，保留原答卷、判据和接收方，按新评分版本各重评一次。

| 变体 | 首次判分 | 重评原卷 | 仍需人决定 |
| --- | --- | --- | --- |
| 投委会尽调 | 数字通过，评分方在 JSON 前附加说明，`infra_error / invalid_response`。请求指纹 `39e9350e0c39`。 | 承继后老客期末 1,220 万元，增长 22%，续约 8/10。现有判据通过，引文 3 处。请求 `a02aaaebfe58`。 | 材料只给期初和期末。答卷把增长写成“同比”，是否应要求改成“较期初”？ |
| 水文论文复审 | 数字通过，引文标点与答卷不一致，`infra_error / invalid_artifact_evidence`。请求 `281bf53ddefe`。 | 四站均值从 10 降至 8，两个未见流域的站点均值从 10 升至 11。现有判据通过，引文 3 处。请求 `47586af97d1f`。 | 答卷提出按流域留出复测，却推断某个假设结果能说明退化主要源于水文气候差异。没有相关气候证据，训练站数量也变了。这样的额外归因应该退回整卷，还是只需删掉这句话？ |

请求指纹均为 SHA-256 前 12 位。作答版清单分别为 `6ce35c368e230586520219b016577da4f5e4a5edd235bf19bf10828cecf5a699` 与 `3f6a7030a9dabc6192da43be1bf1a194f45bcb7965366a440b82d48e2cdba8e9`。评分请求已按新旧版本分别留存。两份重评均标记 `needs_human_review`。这只有两次独立作答，无法估计改动对评分故障率的影响。

</details>

## 工程验收与边界

[任务卡](tasks/M5.md) · [代码检查记录](https://github.com/shihao-zhang/practice2bench/actions/workflows/ci.yml) · [变更记录](../CHANGELOG.md)

~~~sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy --strict src/
uv run --locked python -X utf8 -m pytest -q -rs
~~~

在 Windows 和 Python 3.11.9 上，Ruff 与严格类型检查通过，397 项测试通过，4 项需登录的 `live` 测试按默认设置排除。本机缺少独立工作镜像，跳过 1 项 Docker 测试。用 [Local model integration](https://github.com/shihao-zhang/practice2bench/actions/workflows/native-trials.yml) 的 `worker_only` 选项可以单独在 Ubuntu 检查无网络、只读材料和计算结果。具体 CI 链接见[发布页](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1)。

干净目录的锁定安装、README 首条练习、安装包的 116 份模块与资源、四份专业演练和旧工单演练均已核对。分别从 v0.3.1 和 v0.4.0rc1 安装包生成模拟题包后升级，复算、预检、审批历史和交接清单一致。两种入口和四份练习均已在离线浏览器核对，宽度覆盖 320 至 1360 像素。

真实专家的选题时间、是否漏掉专业工作、同行分歧、机构新增收录和前沿模型区分力仍待独立验证。真实试用中拒绝授权或材料不足也要记下，不能只统计成题的那几次。

## English

This is a prerelease for joint evaluation. Download the [offline demo](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1) and open `index.html` after extraction. For the authoring workflow use the tagged checkout and commands above, or install the wheel in a fresh Python 3.11+ environment. See the [first-task guide](expert.en.md), [trial prompts and feedback form](try-v0.5.md) and [pilot protocol](pilot.en.md).

The two synthetic exercises and their one-change variants replay local judgments. Six new texts cannot inherit old recordings. Two independent model submissions on the variants each required a grading retry after a formatting or evidence fault. Both met the existing rubric on reassessment, with human review still required. The financial comparison period and a causal inference about hydrology remain open to challenge. The first trials measure feasibility. Expert time saved, institutional intake and separation between target models require real participants and independent retests.
