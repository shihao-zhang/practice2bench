# 六份新答卷 · Six fresh submissions

在装好开发依赖的仓库根目录运行[补充测试](../tests/test_professional_review.py)。它会重放[两组委托](practice.md)，打印两个临时 `blind/` 目录。每组三份新答卷先在原校准集之外逐卷核验。

~~~sh
python -X utf8 -m pytest -q -s tests/test_professional_review.py
~~~

**先盲判。** 只把对应的 `blind/` 交给复核人。先读 `solver/` 中的题面和材料，再看 `01/`、`02/`、`03/` 中的摘要和复算表。逐份写下采用、退回或缺证，指出支持决定的原文。记录完成后再打开与 `blind/` 同级的 `comparison.json`。临时文件可能随测试清理。

**Blind review.** Run the command from a checkout with development dependencies. Share only the printed `blind/` folders. Each contains the assignment under `solver/` and three numbered submissions in Chinese. Record a decision and supporting evidence for each before opening the adjacent `comparison.json`. Keep any needed copies before temporary files expire.

<details>
<summary>判完再展开 · Compare after recording decisions</summary>

| 答卷 · Submission | 暂定判断与依据 · Provisional assessment |
| --- | --- |
| 尽调 01 | 可采用。扣除 H2 和 K 得到 1,120 万元，未续约比例从 2/8 升至 3/10。Subtract new accounts and check the complement of renewals. |
| 尽调 02、复审 03 | 退回。原样交回题面，缺少受托判断。Repeating the assignment omits the requested decision. |
| 尽调 03 | 退回。数字碰巧正确，客户编号不能决定合同是否承继。Customer codes alone cannot establish succession. |
| 复审 01 | 退回。计算成立，同流域不足以证明泄漏。Sharing a basin does not establish data leakage. |
| 复审 02 | 可采用。按基线误差加权各站降幅，区分四站和未见流域，另提锁定模型后的独立盲测。Baseline-weighted reductions recover both comparisons. A prospective test uses unseen basins. |

**逐卷核对。** 六份新卷的 `numbers` 均为 `met`。理由没有对应录音，`reasoning` 和整卷均为 `undecidable`。仅在临时副本中加入暂定标签重校准，每份均有 `unexpected_result:编号:undecidable`，保留为待办。另把一份已通过的旧异解故意标成反例，触发 `unexpected_result:label_probe:pass` 和 `counterexample_accepted`。即使 `calibration_gaps` 为空，预检仍阻断。

**只改一项。** 原题通过卷原样交给变体，两次原题录音都因请求变化成为 `stale_recording`。尽调仅换签章函，老客期末变为 1,220 万元，续约变为 8 家，旧表硬性错误令整卷 `valid_fail`。论文仅换待审主张，全表均值仍是 10 和 8，旧卷保留 `undecidable`。

All six worksheets pass. Missing recordings leave the prose and overall decisions unresolved. Recalibration on disposable copies blocks each unresolved answer and flags a deliberately mislabelled pass even with no coverage gaps. Reusing a recorded pass after changing one condition invalidates the old judgment. A new succession letter makes the old worksheet wrong. A narrower research claim leaves the arithmetic intact.

</details>

这是合成演练，暂定判断可质疑。全程未调用模型。独立专家复核和误判率测量仍待开展。These are synthetic checks with provisional labels. No live models, independent expert ratings or accuracy estimates are included.
