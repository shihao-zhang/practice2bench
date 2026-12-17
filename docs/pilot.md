# 机构试点 · 每百专家小时能多出几道好题

先回答两个问题。助手是否减少了专家花在整理和返修上的时间？同样的机构标准下，有多少新题族在独立复测中确实能区分目标模型？[English](pilot.en.md)

## 先看一份记录

以下命令只用合成案例。换一个新目录即可再练一次。试做及审批默认都未确认。

~~~sh
p2b author demo --out runs/pilot-practice
p2b pilot record --id demo-01 --workflow assisted --task runs/pilot-practice/task --out runs/demo-01.json
p2b pilot report runs/demo-01.json
p2b pilot schema --json
~~~

报告应显示工时待补、等待机构决定、未提供独立复测。助手可以代为维护私有 JSON 文件，专家只需确认事实、分歧与实际投入。记录里不填原始答卷、姓名、机构名称或文件路径。机构决定、人员身份和工时由人提供，工具无法证明其真实性。

## 先约定怎么比

1. 在同一机构的原有命题流程 `usual` 和加入助手的流程 `assisted` 之间，交叉分配难度、领域和工作量相近的委托。先为尽调和论文复审各选两份可授权的工作。条件允许时让专家交换流程，错开同一题族，事先约定收题规则、存量题族清单、模型对和预算。
2. 每份委托单独记录。同行先只拿作答版，在看过判据或样例前独立作答。单独封存第一份答卷，再由同行说明哪一点会退回、哪种异解可用。分歧可能来自题面、缺少依据、标准过窄或真实的专业判断差异。
3. 由机构独立决定收录。冻结后另做一次未参与调题的复测。先跑同一配置的 A/A，再用两组配置交错跑 A/B。核查失败究竟出在任务、评审、工具还是模型。

~~~sh
p2b pilot record --id u01 --workflow usual --out bench/u01.json
p2b pilot record --id a01 --workflow assisted --task bench/task --solver bench/solver --answer bench/peer-answer --out bench/a01.json
p2b pilot report bench/u01.json bench/a01.json --json
p2b pilot report bench/u01.json bench/a01.json --baseline-runs runs/aa --runs runs/ab --json
~~~

两种流程都支持有题包、无题包或中途停止。已有题包时用 `--task` 读取当前冻结版本。可成对指定 `--solver` 和 `--answer`，核对导出清单和交付文件名，只保存摘要。该动作不会代替同行确认盲态。若修订了题面或判据，以最终复测版重新建立记录，保留所有轮次的总工时。原件单独存档，不将不同修订重复计入试点。

## 助手需要记录什么

| 项目 | 约定 |
|---|---|
| 人与时间 | `author` 和 `reviewer` 为不同匿名代号。分别确认 `author_minutes`、`peer_minutes`，含各自的返工，按人分钟计。没有投入时填 0，未知留空。填写返修次数 `revisions`。 |
| 试做 | 独立作答后才将 `blind_first` 设为 true，给出本地答卷摘要或 `peer_ref` 凭据代号。以 `peer_review` 区分一致、已解决、仍有分歧、缺证和题目缺陷。用 `issues` 保留历史返修原因。 |
| 收录 | `decision` 可为 pending、accepted、rejected、abandoned。收录要有 `institution_ref`，用各流程通用的 `family` 和 `novelty` 对照试点前题库。只有 new 进入新增统计。 |
| 复测 | `retest_ref` 指向人工审过的复测记录，确认未参与调题的试次、相同预算、完整运行清单、待人工判断的评分和失败依据。单填代号不会自动证明区分力。 |

代号只用英文字母、数字、短横线、下划线和点，首位用字母或数字。实际记录中缺失值用 JSON 的 `null`。演练请传 `--synthetic`，已声明合成性质的题包会自动带出标记。真实与合成记录分开报告。样例见 [JSON Schema](../schemas/pilot-entry.json)。

## 如何读数

- 同一流程内一个题族只算一次。至少一题符合收录、独立复核和复测要求才计入 `confirmed_families`。两边都有的题族单列为 `shared_families`，不归入任一方的新增产出。已知存量、返工、未成题、被拒的时间都保留。
- 每百专家小时产出等于题族数乘 6,000 再除以该流程总人分钟。分别看 `new_accepted_per_100h` 与 `confirmed_per_100h`。缺工时、工时为零或收录未定时暂不计算相应比率。已收录但还没充分复测的题族见 `awaiting_evidence`。证据完整却未观察到明确差异的题族见 `no_clear_separation`，可能得到零产出。
- 给 `--baseline-runs` 和 `--runs` 提供包含所有尝试的目录，可重复传参。只使用本轮委托。程序复用[单题报告](scoring.md)的条件，要求更早且独立的 A/A 与同一冻结版本的 A/B，两个已知且稳定的实际模型，模型以外的条件相同。每题只比较一对配置。保留五类结果。作废尝试、判分缺失或预录评审不会成为模型失败的依据，也不能支撑本轮的复测产出。保留原始失败和重试，若需重开试验应完整归档并单独报告。
- `entries` 列出每份委托缺少的证据。只按流程报告投入与产出，不合并跨题通过率。少量案例用来找问题，不能证明助手使产能提高，也不能判断某职业天然更难。
