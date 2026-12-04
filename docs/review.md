# practice2bench v0.1.0 同行评审

practice2bench 把专家在工作中做过的一次判断制成评测题，用来观察 Codex 配置改动对结果的影响。源码与合成示例固定在发行标签 `v0.1.0`。导读和安装说明随主分支更新。评审时可以先读设计动机与取舍，再对照任务卡检查实现。[设计 v1 与决策记录](https://github.com/shihao-zhang/practice2bench/blob/main/docs/design-v1.md) · [M1 任务卡](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/docs/tasks/M1.md) · [中文快速上手](https://github.com/shihao-zhang/practice2bench/blob/main/README.zh-CN.md) · [本页 Raw](https://raw.githubusercontent.com/shihao-zhang/practice2bench/main/docs/review.md)

### 1. 揭开终稿前，专家能看到什么？

对照盲访谈记录和六条判据，检查每项要求能否追溯到当时的制度或明细。再看 `author context` 如何决定哪些文件可见，以及专家改过通过样本后，怎样用冻结的摘要找回原候选。这次访谈使用合成材料，Carbon 同时扮演主持人和财务专家。真实专家从工作经历中出题的效果仍待验证。[合成访谈](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/examples/travel-expense/task/p2b/interview.md) · [六条判据](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/examples/travel-expense/task/p2b/criteria.yaml) · [上下文与揭开源码 Raw](https://raw.githubusercontent.com/shihao-zhang/practice2bench/v0.1.0/src/practice2bench/taskpack/author.py)

### 2. 评分能识别原错误，也能接受另一种正确做法吗？

合成报销案例的原输出报了 2180 元。按制度更正住宿封顶、重复餐费和无票款项后，应报 1740 元。把无票款项另列待补也是正确做法。只将 R03 的城市从成都改为上海，总额应变为 1940 元。查端到端测试时，留意哪些判据由脚本实际计算，哪些使用录制的 judge 判断。两条需要 judge 判定的标准仍待独立盲标验证。[原错误输出](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/examples/travel-expense/task/p2b/samples/should_fail/review.md) · [另一种正确答案](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/examples/travel-expense/task/p2b/samples/alt_correct/review.md) · [端到端测试 Raw](https://raw.githubusercontent.com/shihao-zhang/practice2bench/v0.1.0/tests/e2e/test_public_workflow.py)

### 3. 一次真实运行的分数说明了什么？

本机用真实 Codex 重复做同一道合成题，三次均通过，三次运行的隔离标记均完好。核对验收表中的环境、次数和逐项结果，再看运行计划如何列出被测 Agent 和 judge 各自收到的内容。评审回归报告时，请检查超时与基础设施故障是否单列，以及新旧配置差异较小时报告怎样给出“差异不足以判断”。[本机验收记录](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/docs/release-v0.1.0.md) · [运行器源码 Raw](https://raw.githubusercontent.com/shihao-zhang/practice2bench/v0.1.0/src/practice2bench/run/service.py) · [评分与回归规则](https://github.com/shihao-zhang/practice2bench/blob/v0.1.0/docs/scoring.md)
