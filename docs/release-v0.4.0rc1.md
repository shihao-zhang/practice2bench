# v0.4.0rc1 · 候选版验收

本次验证三个问题。专家能否从一份专业委托开始出题？同行能否复算并识别理由站不住脚的答案？机构能否看清每一道新题消耗了多少专家时间、还有哪些证据没拿到？

[投委会与论文复审](practice.md) · [试点方法](pilot.md) · [任务卡](tasks/M4.md) · [稳定版 v0.3.1](release-v0.3.1.md)

## 试用

~~~sh
git clone --branch codex/v0.4-integration --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv sync --locked --python 3.11
uv run --locked p2b --version
uv run --locked p2b author demo --out runs/investment
uv run --locked p2b author demo --case research --out runs/paper
uv run --locked p2b author demo --case diligence --variant --out runs/contract-change
uv run --locked p2b author demo --case research --variant --out runs/claim-change
~~~

版本应为 `0.4.0rc1`。本分支供候选验收，尚未打正式版标签。每次使用新目录。打开其中的 `review.html`，先比较匿名意见。每次只把 `solver/` 交给独立试答者。对照记录、判据、评审意见保留在另一侧。开源示例全部合成。

## 离线演练核对

| 场景 | 原题 | 只改一项后 |
| --- | --- | --- |
| 投委会摘要 | 存量年订阅额从 1,000 增至 1,120 万元，增长 12%。续约率由 6/8 降至 7/10。 | 只换签章确认函，承继后增长 22%，续约率达到 8/10。原句仍须改动，这次错在另一半。 |
| 复审核对 | 全部测试站的误差均值由 10 降至 8。训练未覆盖的两条流域对应的站点从 10 升至 11。 | 只把主张改为本次四个未参与训练或调参的站点，降幅 20% 成立。数字与分组不变。 |

四次演练分别跑过原始判据与修订判据。底稿由代码根据材料复算。专业意见使用按请求和答卷锁定的合成判定。参考解两次通过，单独改错数字的答卷两次拒绝。最初按首句评分，既错拒另一种正确推导，也放过论据错误的答案。改为核对受审主张及其依据后，两份都改判。模拟返修停在 `resubmitted`，`approved=false`，`live_calls=0`。四种答卷都由出题助手编写，`independent_alternatives=[]`。

## 两次独立模型试答

2026-12-13 在 Windows 上通过 Antigravity 的新会话分别提供两道原题的作答版。每次交接限定为题面、委托元数据、空对话上下文、交付合同和两份合成材料。作答模型报告为 `gemini-4-carbon-high`。回复保留原文，先检查交付物和预览，再由 `claude-sonnet-5-5-low` 单独复核论据。独立试答没有混入内置离线录音。

| 委托 | 独立试做与复核 | 复核凭据 |
| --- | --- | --- |
| 尽调 | 分开核算金额与家数，指出单一客户扩购。复算、论据均通过，定位 4 处答卷证据。 | 作答版清单 `299908ac6f62be8b6c9a105d722ef264e975514f68c16851068fe5dc6c611d50`。判分请求摘要前缀 `77f51bd8f14f`。 |
| 复审 | 区分新站点与新流域，复算正确。首次评审返回的 6 段引文有 1 段无法逐字定位，保留 `infra_error / invalid_artifact_evidence`。原答卷原判据重评通过，定位 4 处证据。 | 作答版清单 `e7b59a035754919b61c478db914183a0580f538c149914edfea1b1376eb0f7f1`。两次判分请求摘要前缀同为 `9537bc083538`，评分版本前缀同为 `c2d35a35a8bcadf027`。 |

两个判分结果仍需人工复核。复评同一份答卷不能算作第二次独立作答。这里检验的是交接可答性和评分链路。没有开展重复模型对比，也没有声称能区分前沿模型。

## 工程复核入口

- [M4-1 · 访谈与判分](https://github.com/shihao-zhang/practice2bench/pull/19)　私有工作理解和作答材料并排核对，选段随判据冻结。个人偏好可只作反馈。用已安装的 v0.3.1 工单题包复核，题包指纹与两份原交接清单保持一致。
- [M4-2 · 双案例](https://github.com/shihao-zhang/practice2bench/pull/20)　两组作答版各只有一行发生变化。保留工单与差旅路径。演练页已按 320、390、1360 像素宽度核对，并检查了匿名选择和离线显示。
- [M4-3 · 机构试点](https://github.com/shihao-zhang/practice2bench/pull/21)　分别核对投入、首次盲审、机构收录和同条件复测。未完成、已知存量和跨流程重复均单列。示例计数来自合成数据。
- [M4-4 · 安装与入口](https://github.com/shihao-zhang/practice2bench/pull/22)　中英文首页使用同一组命令，中文兼容页与默认页逐字节同步。保留作者提供的架构图。检查候选包时运行 `uv run --locked ruff check .`、`uv run --locked ruff format --check .`、`uv run --locked mypy --strict src/` 和 `uv run --locked pytest`。

### 本机安装核对

在独立的 Python 3.11 虚拟环境安装候选 wheel，107 份模块与资源和受测源码逐字节一致，113 个包成员的清单已核对。两份原题、两份变体和旧工单演练均通过。另一个独立环境先安装 v0.3.1 生成题包，再升级到候选版。冻结版本、预检摘要、证据、返修状态和两份交接清单均未改变。

## 仍需真实验收

用获准使用的真实尽调、研究工作或同类专业判断，比较原流程和助手流程。请同行在看过标准前试做，记录误拒、错放、实际返修与工时。把目标模型和预算预先定好，再对冻结题族作独立复测。机构自行核实存量、收录和是否有价值。当前演练只用 UTF-8 文本与表格，未验证原生工作簿、整套科研计算环境或新增的四家工具题实跑。

## English

This is a release candidate. The commands above produce four offline exercises. Only the solver copy belongs with an independent reviewer on their first attempt. Code recomputes worksheet figures and authored decisions replay the professional judgments. Synthetic comparisons stop before human approval.

One separate Carbon attempt on each original task produced the expected analysis. The initial Sonnet review of the research response failed exact quotation validation. The failed review is retained as an infrastructure error. A repeat using the same answer and grading request passed. All judgments still require human review. These checks do not establish model separation, expert time savings or institutional adoption. See the [pilot protocol](pilot.en.md).
