# 双案例离线演练 · Offline practice

先从一份委托做一次判断。安装好依赖后无需模型账号，以下每条命令都写入一个新目录。只想快速体验时运行第一条，打开生成的 `review.html`。对照两份匿名意见，再展开判分和返修记录。匿名选择只在页面中显示。

~~~sh
p2b author demo --out runs/diligence
p2b author demo --case diligence --variant --out runs/diligence-b
p2b author demo --case research --out runs/research
p2b author demo --case research --variant --out runs/research-b
p2b author demo --case repair --out runs/repair
~~~

<details>
<summary>完成两轮独立判断后，再查看变了哪项条件 · Reveal after both attempts</summary>

| 专业委托 | 接手人交什么 | 只改一项 | 什么应保持不变 |
| --- | --- | --- | --- |
| [投委会尽调](../examples/diligence/brief.yaml) | 一段可用的摘要与客户复算表 | 合同是否由同一购买方承继 | 原台账、全部客户的期末合计 |
| [论文复审](../examples/research/brief.yaml) | 给编辑的复审意见与整体误差复算表 | 待审主张涉及哪些观测对象 | 研究方案、每个站点的误差与总体均值 |

</details>

用 `p2b author guide --example --case research` 查看原始委托。返修工单用 `--case repair`。差旅题继续用于[工具回归](run.md)。命令支持 `--json`。将 `solver/` 单独交给试做者，两次试做分开进行。访谈笔记、复核页与 `reviewer/` 都包含答案。新答卷要单独核查，离线预录仅适用于附带的答卷。

## 判断后怎样核对

若想逐份看匿名答卷，运行 `p2b pack triage runs/diligence/task --plan --json`。用同一个随机种子和摘要看答卷，先记下理由，再揭开评分。[匿名复核步骤](submission.md) · [换六份未参与调试的答卷](review-cases.md)

<details>
<summary>展开合成演练的评分与返修记录 · Show the calibration results</summary>

- `before.json` 中过窄的判断规则误拒了另一种可靠方法，也放过了一份照抄结论的错答。`receipt.json` 给出修订后四份答卷的结果。两份正确答卷应通过，理由错误和表格错误分别被拒绝。数字由本地脚本从输入重算。专业理由由本次合成演练的预录判断说明，仍需人审核。
- `examples/<case>/workshop.json` 存放合成的原题、变体、访谈、答卷与判断理由。`recordings.json` 的每一项同时绑定交付物摘要和判分请求摘要。任何材料变化都要复核预录记录。外来题包仍需按[检查脚本信任规则](verify.md)处理。
- 两组新练习的所有内置答卷均由同一出题助手编写。四份答案只说明规则覆盖哪些情况，不代表四位专家或四次真实模型调用。演练停在重新提交，不能替机构批准、收录或证明模型区分力。

</details>

## Try an independent review

Run the first command for commercial diligence or the third for a research report. Read the assignment before comparing the two anonymous responses in `review.html`. Your selection stays in the page. The next command in each pair changes one piece of evidence or one claim. Both variants share a family. Use a fresh directory and a fresh reviewer for each blind attempt. The cases are in Chinese.

Give only the solver directory to a peer. Other files contain author material. Compare the initial and revised results in `receipt.json`. The worksheet is recomputed, while the professional assessment replays authored, prompt-bound decisions. Use [triage](submission.md) to judge answers before revealing their labels. [Six fresh answers](review-cases.md) demonstrate what still needs review. The replay uses no live models and records no expert approval.
