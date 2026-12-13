# v0.3.1 · 发布与验收

本版把验收重点放在三个问题上。盲访谈前后，哪些内容改变了？检查器有没有把读不懂的表格误判成业务错误？报告在判分不完整时，能否说明还有哪些结论成立？

[GitHub Release](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · [审查项目对照](reviews/v0.2.0-review.md) · [专家第一题](expert.md) · [上一稳定版](release-v0.3.0.md)

## 安装和试用 / Install and try

在新目录运行以下命令。已有的真实题包和原始材料请保留在私有目录。

~~~sh
git clone --branch v0.3.1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv sync --locked --python 3.11
uv run --locked p2b --version
uv run --locked p2b author demo --out runs/first-task
uv run --locked p2b pack inspect runs/first-task/solver
uv run --locked p2b pack inspect runs/first-task/reviewer
~~~

也可以从 Release 下载 `practice2bench-0.3.1-py3-none-any.whl` 和 `SHA256SUMS`，核对摘要后安装到独立环境。

~~~sh
python -m pip install ./practice2bench-0.3.1-py3-none-any.whl
p2b --version
p2b author demo --out runs/first-task
~~~

Open `runs/first-task/review.html` and decide which tickets count before expanding the four answers. The worksheet includes private author notes. Give only the solver directory to someone attempting the task. Both install paths should report `0.3.1`. The exercise is offline after dependencies are installed. See [authoring](authoring.md) and [review and handoff](submission.md).

## 返修交接的四份答卷

| 答卷 | 最初 | 返修后 | 说明 |
| --- | --- | --- | --- |
| 参考解 | 通过 | 通过 | 按单据列出计入和跟进依据 |
| 按待办组织的另一解 | 误拒 | 通过 | 去除了多余的排序限制 |
| 独立模型试答 | 通过 | 通过 | Carbon 只看作答版，Sonnet 单独核对交接说明 |
| 见过复验通过就计入 | 拒绝 | 拒绝 | 忽略了重新打开和交接截止时间 |

独立试答来自 [v0.3.0 的合成案例试验](release-v0.3.0rc1.md)，沿用当时的作答版和两份原始交付。它与出题 Agent 来自不同厂商，来源按 `independent_model` 记录。离线演练使用预录判定，仍需人复核判断式判据。[样本来源](../examples/repair-handoff/origins.json)

作答版有 6 个内容文件，评审版有 16 个，各自另有一份清单。`receipt.json` 应显示 `independent_alternatives=["alt_carbon"]`、`resubmitted`、`approved=false` 和 `live_calls=0`。可以把回执里的清单摘要独立保存，用 `pack inspect DIR --digest SHA256` 比对。演练不替人批准或提交。

## 从复审到修订

- [M3-4 · 访谈](https://github.com/shihao-zhang/practice2bench/pull/14)　从历史轨迹或委托出题，揭开前都要审计并比对判据、题面与访谈笔记。可附会话标识摘要。清单是本地一致性记录，不提供第三方时间或身份见证。首个判断题不再暗示要追问。
- [M3-5 · 判据](https://github.com/shihao-zhang/practice2bench/pull/15)　[五个合成反例](../tests/fixtures/review-v0.2.0/README.md) 检验同义列名、含混数据、漏总额、矛盾行和真实超限。差旅题从 6 条改为 7 条判据，格式单列。请用同一版检查器复核新旧答卷。
- [M3-6 · 运行与报告](https://github.com/shihao-zhang/practice2bench/pull/16)　有证据的事前拒绝与真正隔离失效分开处理。judge 缺席时，已确认硬失败仍保留，完整通过率标为不可用。报告另列确定性结果和组间作废差异。[题目复核与原始计数](scoring.md)
- **M3-7 · 读者入口**　中文和英文首页使用同一条入门路径，保留中文兼容入口。更新默认版后运行 `python scripts/sync_readme.py`。测试检查逐字同步、双语标题顺序、版本和本地链接。

## 正式版还需要验证什么

请用获准处理的真实委托和独立同行试做，记录哪些追问让专业判断更清楚、哪里有不必要的返工、哪些本来应接受的答卷遭到误拒。模型全错时先查材料、判据和工具。真实专家耗时、机构新增的去重题族和目标模型的稳定区分力仍需试点。当前按单题报告，暂不合并不同题目的通过率。
