# Review and hand off one task

The CLI writes local files. It never submits an assignment to an institution. Put real work, interview notes and review records outside version control. Use a different directory for each exported audience.

## Choose when to trial

Start from [a confirmed work brief or an incident](authoring.md). For a reference-first workflow, stage the reference with `author prepare --final DIR`. Keep it out of the interview. Preserve the original, then correct the working sample after reveal.

For a trial-first workflow, omit `--final`. Once the expert confirms a reconstructed assignment, create a solver draft before a rubric exists. Withhold the trial answers from the interviewer. Save the blind rubric and audit the conversation before reveal. Keep the first rubric and test revisions against a fresh holdout. A legacy slice needs a validated task before export.

~~~sh
p2b pack export TASK --audience solver --draft --out TRIAL --plan --json
p2b pack export TASK --audience solver --draft --out TRIAL --digest MANIFEST_SHA256
p2b pack inspect TRIAL --digest MANIFEST_SHA256 --json
~~~

Replace uppercase placeholders with local values. The last two commands use the plan's `manifest_sha256`. The digest binds the content and file list to the reviewed plan. Get it separately from the delivered directory if you need to verify it independently. Inspection without the digest checks internal consistency only. Neither method certifies who produced the task.

## Check the professional judgment

Use `p2b author guide --schema rationale`. With the expert's agreement, save `p2b/rationale.json` alongside the criteria. Explain the decision, a plausible error, its consequence, another acceptable action and the one fact whose change would reverse the decision. This is visible to reviewers. Keep private notes elsewhere. Missing rationale is reported as a warning. See the [professional exercises](practice.md) and the [standalone rationale example](../examples/repair-handoff/rationale.json).

Review the trusted Python checks and their imports. Run `pack validate` and `pack calibrate --plan` before performing calibration. Select the same judge for plan and execution. Use `--judge fake` solely for recorded examples. See [grading](verify.md) and [authoring](authoring.md) for sample origins and the independent-alternative policy.

~~~sh
p2b pack preflight TASK --html PRIVATE.html --json
p2b author status TASK --json
~~~

Preflight reads frozen evidence. It runs no checks or models. Its optional Chinese review sheet includes the private notes, task materials, source quotations and answer locations. A long document is previewed up to 24 KiB. Keep the originals. Use a new page name outside the task on each pass. An eligible pack needs an audited, completed interview, a calibrated pass and counterexample, and no unexplained result mismatches. Changes to the assignment or rubric require refreezing. Edits to answers or recordings invalidate calibration. Missing independent alternatives, one-sided coverage, recorded judges and unvalidated judgments remain visible warnings. An expert decides whether to accept these limits. A successful check alone cannot establish task difficulty.

## 先作判断，再看评分 · Review calibrated answers

先请专家读同版作答材料，保留第一答，再用 `pack triage` 复核已标注的校准答卷。三步均只读本机文件。以下示例可把 TASK 换为演练目录里的 `task`。

~~~sh
p2b pack triage TASK --plan --json
p2b pack triage TASK --seed SEED --digest DIGEST --json
p2b pack triage TASK --seed SEED --reveal DIGEST --json
~~~

1. **预览。** 省略选项也只给预览。预检在本机读取题包并核对全部校准样本的指纹。终端只列出所选答卷的编号、文件类型和字节数以及本次抽样凭据。记下 `seed` 和 `digest`。种子会随编号答卷一起显示，自选种子请避开私有信息。摘要绑定本次抽样、预检证据和审阅历史。正式评审另取最新的预检摘要。
2. **先让人判。** 确认允许查看后，以同一组 SEED 和 DIGEST 取编号答卷。按交付要求中的文件顺序阅读完整 UTF-8 文本。逐份记录采用、退回或缺证的理由，允许都通过、都退回或保留分歧。当前 Agent 会看到它取回的终端输出。正文可能包含身份线索，先在本机检查再分享。
3. **核对。** 专家记录完意见后，由作者私下用同一组参数揭开样本名、预期、实判、证据位置与未选项。只有样本名、全部交付文件的内容指纹、预期结果三项与最近一次退回记录一致，才对照上次实判。材料、判据或记录变化时重新抽样。命令不保存人的判断，也不替人批准。

优先抽一份疑似误拒和一份疑似错放。某一侧当前无冲突时，可回看上次退回时该侧有争议的原卷。再从其余预期与实判一致的答卷中抽一份，去重后打乱顺序。同一份答卷有多个样本名时只展示一次。任一别名下有当前分歧，就不把这份答卷当作一致项抽查。无可核对的分歧时只抽查一份。缺件、未校准、超时、运行故障和无法判定的答卷待另查。校准已过期时，先核对 `pack preflight`，再按上文重新校准。已确认的确定性硬失败保留 `valid_fail`，同时复核尚无结论的判据。

新版[审核回执](../schemas/submission-reviews.json)逐卷保存 `sample_evidence`。旧回执缺少这项证据时，原记录、摘要和有效批准照常保留。旧分数只供查阅，不能据此把同名答卷抽为历史争议项。换卷或改预期后，仍可按本轮结果抽查。

**限制。** 这一步在界面上隐藏标签，不能证明评审者独立，也不能估计整体误判率。预设标签本身可能有误。修订后重判旧卷，再用未参与调题的新答卷复核。

**English.** After recording an initial judgment from the solver copy, run the three commands above. Preflight reads the task and hashes all calibration samples locally. Replace SEED and DIGEST with the values from the read-only plan. Confirm the selected file types and sizes before opening the numbered UTF-8 submissions in delivery order. Record a decision and reasons for each one. Then compare labels, current results, evidence locations, the last return and unselected samples privately. An agent reading stdout sees that content. Review the text itself for identifying details before sharing. If evidence changes, start again. Approval requires a separate preflight digest.

Triage picks up to one possible false rejection and one possible false acceptance, filling empty spots with mismatches from the most recent return if available. A historical result is comparable only when the sample name, artifact digest and expected outcome all match. Older receipts without `sample_evidence` retain their history, digests and valid approvals. Their scores cannot drive historical selection. A replacement or relabelled answer remains eligible on current evidence.

One remaining agreement is spot-checked. Duplicate artifacts get one slot. An artifact disputed under any sample name is excluded from the agreement pool. The seed is visible alongside numbered answers, so keep it free of private details. There are no model calls or writes. Resolve missing, stale or unusable evidence separately. This targeted review cannot establish independence or judge accuracy. Retest revisions on fresh answers held out from calibration.

## Return, respond and decide

The reviewer's first pass should use the solver copy only. Then share the separate reviewer draft by replacing `solver` with `reviewer` and choosing a fresh output path in the trial commands. The reviewer can check the sources, reference, counterexample and accepted alternatives by hand. Both drafts are marked `draft`.

~~~sh
p2b pack review TASK --decision return --criterion reasoning --digest REVIEW_DIGEST --note "The rationale rule rewards a matching sentence even when the evidence is wrong."
p2b pack validate TASK
p2b pack calibrate TASK --judge fake --plan
p2b pack calibrate TASK --judge fake
p2b pack preflight TASK --json
p2b pack review TASK --decision revise --digest UPDATED_DIGEST --note "Checked reasoning against the claim, then replayed both valid methods and both errors."
p2b pack preflight TASK --json
~~~

The commands illustrate the review loop for a task you are authoring with a trusted check and matching recordings. The finished offline exercise already contains a return and a revision. Its original draft and sample outcomes are documented in [the walkthrough](practice.md). Between the return and validation, correct the rubric or check and increment the appropriate criterion version. For changes after reveal, record whether the requirement could have been inferred from the starting materials. Editing a confirmed instruction, material or delivery contract requires a new brief. Keep the original package for comparison. With live judge calls, preview and authorize each disclosure. The author demo isolates its disposable check registry, so subsequent calibration in a separate process requires inspecting the example check and granting `--trust-checks` for that invocation.

Use the latest preflight **digest**, which includes earlier decisions, for each review command. A return requires an explicit response. Once the human reviewer approves that exact copy, record their decision with `p2b pack review TASK --decision approve --digest LATEST_DIGEST --note "REVIEWER_WORDS"`. The CLI records a decision and a checksum, without authenticating the human or adjudicating a dispute. Editing evidence invalidates an existing approval. The unrelated `p2b task review --resolve` resolves a regression-report flag.

## Export one audience at a time

Omit `--draft` after approval. For each audience, choose a new directory, review `--plan`, pin its manifest and inspect the delivered bytes.

| Files | Solver | Reviewer |
| --- | --- | --- |
| Instruction, pre-decision context, tools and test point, delivery contract, selected materials | Yes | Yes |
| Public rubric with source quotes, rationale, derived results and named sample deliverables | No | Yes |
| Raw trace, work notes, candidate archive, scripts, private review notes, interview, judge recordings | No | No |

The manifest names every payload file with size and SHA-256. Its own digest is returned separately. A reviewer receives a non-executable evidence bundle. To run the checks, use a reviewed, trusted task pack. File lists alone cannot detect sensitive text or answers typed into a material, prompt, rationale or sample. Read the planned files before sharing.

For trial evidence and limitations, see the [release and verification notes](release-v0.3.1.md).
