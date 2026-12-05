---
name: p2b-author
description: 用 practice2bench 将专家点名的一次失败或成功避错经历做成可运行的题包，主持揭开终稿前的盲访谈，追溯评分依据，并用对照样本调试判据。
---

# 从一次专业判断出题

使用已安装的 `p2b`。下文的 `TASK`、`SLICE` 和 `SESSION` 分别指题包目录、切片目录和会话文件。专家负责判断，主持者记录证据和选择。仅用合成素材做演练时，写明谁模拟了专家，以及哪些要求来自预先写好的情景。

**使用两个会话。** 会话 A 负责第 1–3 步。第 4–5 步由全新的会话 B 主持。A 先核对 `p2b author context TASK --include-materials --recipient SERVICE --plan`，将同参数去掉 `--plan`、加上 `--json` 后的输出交给 B。B 从空目录开始，关闭文件工具，只接收这份上下文和专家回答。使用下面的开场提示。

> 你是盲访谈主持者。只根据下方的上下文与专家答复提出问题、记录判断和起草判据。请勿打开切片目录、终稿、题包或其他文件。遇到证据不足时向专家追问。完成后给出访谈记录与判据草稿，由会话 A 保存。

B 结束时导出含双方消息的揭开前记录 `TRANSCRIPT`。由 A 保存访谈与草稿，运行 `p2b author audit-transcript TASK TRANSCRIPT`。若发现终稿独有片段，检查记录并重新开展盲访谈。核对后由 A 执行第 6–8 步。会话 B 的原始记录留在私有目录。审计检查已记录的文字，记录覆盖范围与文件隔离需要另行核实。

1. **点名事件。** 请专家还原一次纠错或主动避错的经历。问「这道题我愿意长期留着吗？」「它考的是真正的领域判断，还是一个陷阱？」记录点名时间、判断发生的瞬间和去留理由。运行 `p2b import SESSION --agent codex --out episode.json` 生成 Episode。专家决定是否收录。留意没有失败信号的成功避错事件。

2. **选定测试点。** 用 `p2b episode show episode.json` 辅助浏览，并与专家确定 t₀（判断之前）、t₁（被评判的输出）及 `first_decision` 或 `full_delivery`。首个决策可能是问对问题后停手。完整交付要把先前几轮对话固定下来。把选择交给下一步的 slice 命令。

3. **冻结当时材料。** 用 `p2b slice episode.json --t0 N --t1 M --materials … --final … --test-point … --out SLICE` 生成 `slice.yaml` 和材料快照。由专家逐项核对缺失材料并判断「一个人只靠这些能否作答」。得到明确同意才运行 `p2b slice attest SLICE`。用 `p2b pack init SLICE --id ID --family FAMILY --noted-at TIME --out TASK` 生成题包。确认题面、题族，并将专家给出的难点来源填入 `p2b/task.yaml`。快照不完整的题留作经验档案。

4. **盲访谈。** 会话 B 先核对交接上下文中 `revealed_at` 为空，且没有 `final_candidate`。询问专家当时想做什么、注意到哪些线索、哪一处最难、用了什么策略，以及新手容易在哪里出错。追问「如果这条线索换一下，决定会怎么变？」记录原话和可观察行为，交给 A 写入 `p2b/interview.md`。

5. **起草判据。** 会话 B 为每条判断列出被测者可做的动作、当时材料中的依据引文，以及失败输出里的缺陷引文。区分业务硬约束、机构约定和个人偏好。请专家决定权重，以及哪些其他做法同样正确。推不出的要求可改成「主动问到即可」的可澄清项，或移出计分判据。会话 A 审计记录，按 `schemas/criteria.json` 将草稿存入 `p2b/criteria.yaml`，为可执行检查写 `p2b/checks/MODULE.py` 中的 `check`。保留专家原话，新增要求留到揭开以后逐项注明。

6. **揭开并对照。** 专家结束盲访谈后运行 `p2b author reveal TASK`。先用 `author context --plan` 核对新加入的文件，再读 `p2b author context TASK --json`。候选原件存于 `solution/candidate/`，工作副本在 `p2b/samples/should_pass/`。按草稿逐条检查它；每条新增或改动的判据都问专家「这条依据在当时是否可得？」依据写入 `basis_available_at_t0`（`yes`、`no`、`unknown`），结论写入访谈记录。把事后才知道的要求移出计分或改写为合理的澄清行为。修改已冻结判据时递增其版本。CLI 根据揭开时的草稿自动标记后改项。

7. **造对照样本。** 与专家一起制作应通过、应失败、不同但正确三份产物，分别存入 `p2b/samples/should_pass/`、`should_fail/`、`alt_correct/`。候选若有错，留下判断依据并另行制作合格样本。在 `adjacent/` 写明只改哪个关键条件，以及预期行为保持还是改变。用 `p2b pack init` 为该相邻案例创建同题族的独立题包，采用新的材料快照，先写预期再看结果。

8. **先调试，再验证。** 运行 `p2b pack validate TASK --json` 检查锚点、资格、版本与工时，再对各产物运行 `p2b verify TASK ARTIFACT --plan` 和 `p2b verify TASK ARTIFACT --json`。用逐条结果找出错拒、漏判或含混的判据，修订后再次校验。请专家记录最卡的一步和仍有分歧的要求。对照样本只用于调试，独立盲标样本通过验证后才可将相应 judged 判据标为 `validated: true`，保留验证依据。
