# 返修交接命题演练

安装后运行 `p2b author demo --case repair --out runs/first-task`，打开 `runs/first-task/review.html`。首次核对故意要求按单号排序，错误拒绝了调整行序的合理答卷。演练记录退回，移除这项限制，将状态判据升到第 2 版，重新校准后停在待独立复核。全程使用本机合成材料。目录中的 `fake-judge.json` 按答卷与评分请求摘要锁定判分。

本例的委托、流转记录和专家访谈均为合成。原有三份对照由出题方构造，另有一份独立模型试答。重点是检验接手人能否区分“之前通过”“截止时仍然有效”和“后来才通过”。按交班时间复算，只有 R17 计入。R23 重开，R31 的通过晚于截止时间。

`brief.yaml` 是会话 A 起草的工作简报。只把 `materials/` 中简报列出的文件和题面交给被测者。`answers/`、`criteria.yaml` 和访谈记录单独留给出题人。`alt_correct` 采用不同的行序和待办组织方式。这个演练用于检查流程和判据，尚需独立专家验证其专业价值。

## 独立试答的来源

`alt_carbon` 来自 [v0.3.0 的独立交接检查](../../docs/release-v0.3.0rc1.md)。出题方使用 OpenAI 工具，另一个全新的 Antigravity 会话只看作答版，模型报告为 `gemini-4-carbon-high`。保留其两份原样交付以及 Sonnet 对交接说明的判分。作答版清单 SHA-256 为 `3516af3c1a02a33fea227020eeb81bb90379ef780c7675b0d0b802f2143a2571`。模型输出不计作专家亲写。此次演练仅重放，判断式评分仍需人独立核验。

## English

Run `p2b author demo --case repair` to replay the synthetic shift handoff. Only R17 passed its last retest by 16:00. R23 reopened and R31 passed later. The alternative answer changes the order of rows and groups its explanation by action. Keep reference answers and grading criteria separate from the agent's materials. The example demonstrates mechanics and still requires human validation.
