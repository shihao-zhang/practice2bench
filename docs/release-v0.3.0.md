# practice2bench v0.3.0 发布与验收

用一份业务委托、几份指定材料或一段会话，做出一道能交给他人独立试做的题。出题助手负责整理工作、逐步访谈和构造对照。专家确认哪些判断成立，机构决定选题、收录与难度。

[正式版与安装包](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.0) · [专家第一题](expert.md) · [试做与返修](submission.md) · [整合 PR 与 CI](https://github.com/shihao-zhang/practice2bench/pull/13) · [上一版](release-v0.2.0.md)

## 按正式标签安装 / Install the stable release

安装 Git 和 [uv](https://docs.astral.sh/uv/) 后，在新目录运行。初次下载依赖需要网络。演练使用合成材料和预录判断，安装完成后可离线运行。

~~~sh
git clone --branch v0.3.0 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv sync --locked --python 3.11
uv run --locked p2b --version
uv run --locked p2b author demo --out runs/first-task
uv run --locked p2b pack inspect runs/first-task/solver
uv run --locked p2b pack inspect runs/first-task/reviewer
~~~

如果只需要命题助手，可以从 [GitHub Release](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.0) 下载 wheel 和 `SHA256SUMS`。核对 SHA-256 后，在独立的 Python 3.11 或更新版本的虚拟环境中安装。下一次重放请使用新的输出目录。

~~~sh
python -m pip install ./practice2bench-0.3.0-py3-none-any.whl
p2b --version
p2b author demo --out runs/first-task
~~~

Both paths should report `0.3.0`. The wheel includes the authoring guide and the synthetic handoff exercise. For the original travel-expense demo, use the tagged repository checkout and run `uv run --locked p2b demo --offline`. Keep real data and your old environment separate.

## 第一题怎样验收

打开 `runs/first-task/review.html`，先看工单和交接制度，再展开判分。第一次检查多要求了一个行序，拒绝了一份判断正确的明细。修订后重跑同样三份交付。

| 样本 | 初次 | 修订后 |
| --- | --- | --- |
| 逐单说明 | 通过 | 通过 |
| 调整行序并按待办交接 | 误拒 | 通过 |
| 把所有曾通过复验的单都计入 | 拒绝 | 拒绝 |

- `receipt.json` 应显示 `resubmitted`、`approved=false` 和 `live_calls=0`。演练停在人工复核前。
- `solver/` 有 6 个内容文件，`reviewer/` 有 14 个，清单另计。请只给首次试做者作答版。评审版包含答案和判据，审题页还包含私有笔记。
- 两次 `inspect` 应报告 `verified=true`。用独立取得的清单摘要加 `--digest` 可以核对交接前后的文件是否一致。
- 升级自 v0.2.0 时，旧题仍可读。没有留存访谈审计的旧题可能在预检中出现 `missing_interview_audit`。保留原始记录，重新访谈时另建题包。旧命令别名仍会显示迁移提示。

## 已验证和待验证的范围

本版集成 [M3-1 可信度修复](https://github.com/shihao-zhang/practice2bench/pull/10)、[M3-2 命题与访谈](https://github.com/shihao-zhang/practice2bench/pull/11) 和 [M3-3 预检与交接](https://github.com/shihao-zhang/practice2bench/pull/12)。[整合检查](https://github.com/shihao-zhang/practice2bench/pull/13/checks) 覆盖 Windows 与 Ubuntu 上的 Ruff、严格类型检查和默认测试。预置容器、特定文件系统权限和真实账号的检查单独计数。

[候选阶段验收记录](release-v0.3.0rc1.md) 包含一次 Carbon 试做和 Sonnet 独立判分。正式版沿用相同的命题与评分逻辑。该次试做只检验交接，未用于比较模型。真实专家能否更快出题、机构能否获得更多有效题族、目标模型能否稳定分化，仍需真实案例和独立复测。

The release covers authoring, calibration, human review and local export. The demonstration stops before approval. Keep the review sheet private. Independent field trials are needed to measure authoring effort and discrimination between target models.
