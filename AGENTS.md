# AGENTS.md — practice2bench

本文件是写给实现方 Agent（Codex）的协作规则。设计依据见 `docs/design-v1.md`，当前要做的任务见 `docs/tasks/M1.md`，统一用语见 `CONTEXT.md`（代码标识符、文档和 PR 描述都按它命名）。这几份文件互相冲突时，以本文件和设计文档为准，并停下来提问。

## 项目一句话

practice2bench（命令 `p2b`）是一个本地优先的工具：从本地 Agent 的会话轨迹里，按"出题协议"把专家的真实工作做成可执行、可评分的评测题，并用它做 Agent 配置的回归测试。

## 角色分工

- **Codex（你）**：实现、测试、修复。一次只做一张任务卡。
- **Claude**：在任务卡开工前写好验收清单，PR 完成后逐条验收，结论只有"通过"或"退回 + 具体问题"。Claude 不改代码。
- **作者（Sean）**：拍板范围变更和 ADR 修改；在本机用真实数据做验收。

## 工作方式

1. 一张任务卡对应一个分支、一个 PR，分支名为 `m1-<编号>-<短名>`，例如 `m1-2-codex-adapter`。
2. 只做任务卡写明的范围。发现必须顺手改的东西，写进 PR 描述的"范围外改动"一节并说明理由；能拆出去的就拆出去。
3. 遇到以下情况，停下来在 PR 或对话里提问，不要自行决定：
   - 实现与 `docs/design-v1.md` 中的任何一条 ADR 冲突；
   - 任务卡的验收清单无法满足，或满足它需要改接口约定；
   - 需要新增运行时依赖。
4. PR 描述必须包含：
   - 对应的任务卡编号；
   - 验收清单逐条对照（已满足 / 未满足 + 原因）；
   - 演示命令及其实际输出（截断到关键部分）；
   - 范围外改动（如有）。

## 硬性约束

- **真实数据永不进仓库。** 作者本机的真实轨迹、工作文件、生成的私有题包，一律不提交。仓库中的轨迹和题包只能是合成的。`.gitignore` 默认忽略 `bench/`、`runs/`、`*.local.*`。
- **CLI 不内置模型 SDK（ADR-010）。** 不引入 openai、anthropic 等模型 SDK。凡需要模型的地方，只通过可插拔接口（`AgentRunner`、`Judge`）调用外部 Agent 的无头命令。
- **CLI 输出给 Agent 用。** 每个命令都支持 `--json`，输出稳定的结构化结果；面向人的输出是附加的。错误时返回非零退出码，并输出结构化错误。
- **不静默吞错。** 运行失败要区分五类结果：`pass`、`valid_fail`、`timeout`、`infra_error`、`undecidable`。基础设施故障绝不能记成模型失败。
- **被测 Agent 不得越界。** 运行时只能写临时副本目录，默认不能对外发送（详见设计文档"运行与数据契约"）。
- **数据去向可查。** 凡是会把内容交给外部 Agent 或 judge 的命令（`author context`、`run`、`verify`），都要支持 `--plan`，只列出将发送的文件或摘录及接收方、不执行。不在任何文档里承诺"数据不出本机"。

## 技术约定

- Python ≥ 3.11，用 uv 管理；包名 `practice2bench`，源码在 `src/practice2bench/`，命令入口 `p2b`。
- 运行时依赖尽量少。默认允许：`pydantic`（schema）、`pyyaml`、`typer` 或标准库 `argparse`（二选一，定下后不再换）。其余依赖先提问。
- 质量工具：`ruff`（lint + format）、`mypy`（strict 模式，针对 `src/`）、`pytest`。CI 跑这三项，必须全绿。
- 代码、标识符、注释用英文；面向用户的文档提供中英文（默认中文用 `README.md`，英文用 `README.en.md`；原中文入口 `README.zh-CN.md` 与默认版同步）。
- schema 用 pydantic 定义，并导出 JSON Schema 到 `schemas/`，供 Skill 和其他 Agent 读取。
- 测试优先使用 `examples/` 下的合成数据；不要在测试里依赖网络或真实的 Agent。需要外部 Agent 的测试用假实现（fake runner / fake judge）替代，真实调用的测试标记为 `@pytest.mark.live` 并默认跳过。

## 目录约定

```
src/practice2bench/
  cli.py                 # p2b 命令入口
  episode/               # Episode 模型与各家适配器（adapters/codex.py）
  slicing/               # 片段选择与材料快照
  taskpack/              # 题包 schema、生成、校验
  verify/                # verifier、Judge 接口与默认实现
  run/                   # AgentRunner、沙箱边界、配置清单
  report/                # 回归报告
skills/p2b-author/SKILL.md   # 出题 Skill（与具体 Agent 无关）
examples/travel-expense/     # M1 合成示例（轨迹、材料、题包、对照样本）
schemas/                     # 导出的 JSON Schema
docs/                        # 设计文档、任务卡、ADR、适配器格式说明
tests/
```

## 完成的定义

一张任务卡只有同时满足以下条件，才算可以提交验收：

1. 验收清单逐条满足，或在 PR 中说明了未满足的原因；
2. CI 全绿；
3. 新增的命令有 `--help` 说明，并在 README 或 `docs/` 中有一段用法；
4. 新增的 schema 已导出到 `schemas/`；
5. 没有提交任何真实数据。
