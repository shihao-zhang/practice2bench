# Authoring and freezing a task

[Try the two offline professional exercises](practice.md) before starting with private work.

## Keep a professional judgment intact

Before confirmation, compare `confirmation_view.private_brief` with `confirmation_view.solver` from `author prepare` or `author status`. The latter lists exactly the instruction, named inputs, deliverables and test point intended for a solver. Keep private assumptions and hindsight out of it. If the receiver needs an unstated constraint, agree on visible wording with the expert and prepare a new brief. Ask one question at a time. A correction, a successful review or a genuine disagreement is enough to start.

For a judged rule about a specific assertion, set `claim_quote` to one exact, unique passage of `instruction.md`. This is optional. Both the run and verification plans show the selected text for the judge. Only that selection joins the existing criterion, source excerpts and answer. It does not grant access to the full instruction or private brief. Treat changes as a new criterion version, refreeze and recalibrate. A changed task meaning also needs a separate baseline.

Use `feedback_only: true` for an unscored human note. It requires a judged personal preference with weight zero, no executable check and no claim excerpt. The note does not trigger a judge request. Omitting the option preserves prior behavior, including the fact that weight zero alone does not disable a rule.

Read `calibration_gaps` on `pack preflight` before handing a draft to a peer. A failed answer may have failed on another rule. For each required professional judgment, look for a passing alternative and a realistic counterexample rejected on that very rule. A missing answer location warrants a manual look, particularly for omissions. These are review prompts, not proof of reasoning or automatic approval.

## Start with an assignment

Use `p2b author guide` to read the Skill from the installed distribution. The interviewer asks about the work, one decision at a time. The authoring agent handles the files. `author guide --example` prints a synthetic brief and `author guide --schema brief` prints the input contract.

From a checkout, preview the research assignment, including the source of the claim being reviewed. A candidate is optional. Use a fresh output directory.

~~~sh
p2b author prepare examples/research/brief.yaml --materials examples/research/materials --out bench/work --plan
p2b author prepare examples/research/brief.yaml --materials examples/research/materials --out bench/work --json
p2b author status bench/work --json
~~~

Choose a single work objective, role, recipient, list of deliverables and evidence. Each file in the brief has an origin (`original`, `adapted`, or `constructed`) and a note. The CLI copies only named UTF-8 inputs. Private assumptions, source notes and unresolved questions stay with the author. Include every condition needed to solve the task in the visible instruction or materials. Repeat `--episode EPISODE` for selected imported records. These contribute source fingerprints only. A candidate directory is optional. Retain it and the private staged work until reveal.

Resolve author-side questions before confirmation. With explicit confirmation from the expert, pass the digest from the reviewed brief to `p2b author confirm WORK --digest DIGEST --note NOTE --out TASK`. A new task is created with a reconstructed source and no invented historical failure. Changing the confirmed instruction or delivery contract requires a fresh brief. Resume with `p2b author status TASK`.

Use `p2b author context TASK --interview --include-materials --recipient SERVICE --plan` before exporting the same bundle with `--json` in place of `--plan`. Only the neutral instruction, prior conversation, declared visible materials, delivery contract and interview prompt go to the fresh interviewer. Keep file tools disabled. Save the draft criteria and the interview. Run the transcript audit before closing the interview with `author reveal`, including when there is no candidate. Then validate and calibrate as described below.

## 用合成轨迹走一次访谈交接

从仓库根目录开始。用 `--harness` 指明会话来源，自己选择 t₀、t₁ 和材料快照。下面的编号只适用于合成会话。确认仅凭当时材料足以作答，再执行 `slice attest`。会话 A 负责准备，先看交给主持者的内容清单。

~~~sh
uv run --locked p2b import examples/travel-expense/trace/session.jsonl --harness codex --out runs/episode.json
uv run --locked p2b episode show runs/episode.json --timeline
uv run --locked p2b slice runs/episode.json --t0 8 --t1 9 --materials examples/travel-expense/materials --final examples/travel-expense/final --test-point full_delivery --out runs/slice
uv run --locked p2b slice attest runs/slice
uv run --locked p2b pack init runs/slice --id expense-01 --family expense --out bench/expense-01
uv run --locked p2b author context bench/expense-01 --interview --include-materials --recipient "my authoring Agent" --plan
~~~

A 将最后一条命令的 `--plan` 换成 `--json`，将含开场提示的访谈包交给全新的会话 B。B 在没有文件工具的环境中访谈专家并起草判据。A 对 B 的揭开前记录执行 `p2b author audit-transcript TASK TRANSCRIPT`，再揭开候选终稿、核对每项依据、准备对照并校验题包。材料不全的题进入经验档案。访谈日志和真实题库留在私有目录。[出题 Skill](../skills/p2b-author/SKILL.md)

普通作者上下文还可能含原错误答卷和判断开始后的纠正，盲访谈须使用 `--interview`。确认工作后再继续下文的独立访谈和预审计。

## 记录第一答与提示来源 · First answer and prior prompts

选题时只核实角色、交付物、时点和可见材料。独立访谈者先问专家此刻会怎么做，逐字记下第一答。随后再核对先前是否见过答案或评分提示，讨论可能的错误与另一种合格做法。若专家早已说出一条标准，保留首次出处。

可选的 [disclosure 私有记录](../schemas/disclosure.json) 放在题包之外。助手按出现顺序将每段有意义的原文记为 `assistant_shown`（助手实际展示）、`expert`（专家提出）或 `private_note`（仅私有草稿）。专家自报先前受过提示填 `prompted`，未受提示填 `none`，不确定填 `unknown`。判据首次出处用 `expert_earlier`、`assistant_prompt`、`first_answer`、`followup` 或 `unknown`。漏填的判据按未知记录。以下 JSON 为合成示例。

~~~json
{
  "entries": [
    {"source": "expert", "text": "需要一份接班人可以直接采用的记录"},
    {"source": "assistant_shown", "text": "我看到过两版交接报告"},
    {"source": "private_note", "text": "待核实两版是否采用同一口径"}
  ],
  "initial_answer": "我先查他是按哪一刻的状态算的。工单写着维修完成，后面还可能被打开。",
  "prior_exposure": "none",
  "criterion_sources": {"status": "first_answer", "handoff": "expert_earlier"}
}
~~~

~~~sh
p2b author guide --schema disclosure --json
p2b author audit-transcript TASK INTERVIEW --disclosure PRIVATE.json --json
~~~

在揭开前使用实际访谈记录与对应判据编号。把专家第一答完整填入 `initial_answer`。摘要里的 `initial_answer_basis` 说明核对了哪一层证据。

- `user_message` 按记录顺序核对首条用户或介入消息。使用 `--harness` 导入原生会话，或提供逐行 JSON，例如 `{"role":"user","content":"原话"}`。助手发言、工具参数和元数据不能充当首答。
- `labeled_text` 核对带角色标签的首条专家发言。每轮单独一行，例如 `主持者：你会先查什么？` 和 `模拟专家：我先核对时间。`。多行回答适合使用 JSONL。
- `declared_excerpt` 表示无标签纯文本里找到了原文。说话人和顺序由作者核实。

新会话的首条用户消息常是交接包。含完整访谈提示词的交接包可自动识别。其他格式可在私有 JSON 中加 `"first_user_is_handoff": true`，只跳过开场提问之前的第一条用户消息，随后必须有主持者发言。摘要的 `skipped_handoff` 表示本次是否跳过交接。角色和顺序都来自提交的记录，不能证明身份或记录完整性。

每段提示摘录按行拆分、压缩空白，取至少 8 个字符的原文比对。共享题面、材料、交接上下文和专家此前已说过的内容从提示比对中剔除。

`disclosure.status` 提示已展示的原文在访谈中重现（`discovery_echo`）、受过提示（`prompted`）、私有草稿重合（`private_overlap`）、未知（`unknown`）或未发现展示原文重合（`no_echo_detected`）。`initial_answer_echo` 单列专家首答是否复现展示摘句。原有终稿片段比对单独报告。重合需要复核，未命中仍可能漏掉改述和未记录的提示。

**English.** Keep this optional record outside the pack. Before exposing a candidate, save the expert’s first answer verbatim, then ask about earlier hints. In chronological order, record exact excerpts the assistant showed, the expert volunteered or the author kept private. Use the draft criterion IDs and distinguish their earliest source from later revisions and the availability of evidence at decision time.

The audit checks the complete first expert reply in transcript order. The summary records `initial_answer_basis`. Native imports and role-tagged JSONL use the first user or intervention message (`user_message`). Tool arguments, metadata and assistant text cannot substitute for it. A plain transcript with one turn per line can use `Interviewer:` and `Expert:` (`labeled_text`). For unlabelled text the audit checks only that the quote occurs (`declared_excerpt`). Confirm speaker identity and sequence yourself.

An opening user message containing the full interview prompt is recognized as a handoff. For another handoff format, set `"first_user_is_handoff": true`. Only one opening user message may be skipped. The interviewer must speak next, before the reply. The summary records `skipped_handoff`.

Lines of eight or more characters, with whitespace folded, are compared as substrings after excluding shared evidence and words the expert already volunteered. A discovery echo anywhere in the transcript calls for review. Check `initial_answer_echo` separately for overlap in the first reply. Candidate contamination still blocks reveal. Missing, paraphrased and unrecorded prompts can evade text matching.

**复审与交接 · Re-audit and handoff.** 首次成功登记后，揭开前重审须带上原记录，可追加摘句和补充未知来源。保留原生消息和已有命中，不能退回到仅有文字标签或无标签摘录。私有草稿后来确实展示过时，追加展示记录，同一段只计入已展示。更换第一答需另建题包。揭开后保留原始摘要。访谈者和作答版都不接收这份记录，评审版只含来源分类、提示状态和计数。

The local receipt binds hashes of the record and its summary. A pre-reveal retry must retain earlier entries, the original answer, message provenance, matches and known sources. A previously private phrase later documented as shown counts once in the shown group. Start a new pack for a different first answer. After reveal, later transcript checks preserve the original summary. Reviewers receive categories and counts. The interviewer and solver receive no disclosure record.

## Reproduce an incident

`episode show EPISODE --timeline` lists event numbers, kinds, file operations and times. Add `--preview-chars 80` for local excerpts including message text and file paths. For `first_decision`, select the start of the decision as t₀ and the assistant response or expert intervention as t₁. The interview excludes the subsequent resolution. For new first-decision tasks the visible instruction states the scope. The runner adds only response formatting and lists that request under `run --plan`. Write the expected action in the rubric. If obtaining a missing fact is required, specify which fact to request before acting and make that criterion mandatory (`clarifiable: false`). A positive-weight clarifiable criterion permits omission. For `full_delivery`, t₁ must be the assistant's assessed output and the expected product is the complete delivery.

Import an Episode from the selected harness, slice the chosen interval, and ask the expert to attest that the frozen material suffices. The authoring Skill walks through these decisions. [Expert interview workflow](../skills/p2b-author/SKILL.md)

```sh
p2b slice attest slice
p2b pack init slice --id audit-001 --family expense --out task --noted-at 2026-12-01T09:00:00+08:00
p2b author context task --interview --include-materials --plan --recipient "my authoring Agent"
p2b author context task --interview --include-materials --json --recipient "my authoring Agent"
```

Session A prepares the pack and exports the context. The optional `--include-materials` adds the complete frozen UTF-8 text to the material index. Open session B in a fresh workspace with file tools disabled. Give it only the interview bundle, which includes its own opening prompt. Ask the expert for their judgment before sharing the candidate. Keep B's transcript of the input, replies and any tool calls in private storage. See the [review and export procedure](submission.md) for trial, revision and approval.

Return B's interview and draft to A. Save `instruction.md`, `p2b/interview.md`, and `p2b/criteria.yaml`. Set the expert's decision about difficulty in `p2b/task.yaml`. Only tasks with full evidence, an explicit attestation, and `domain_judgment` are eligible for scoring. Source and defect anchors are exact, case-sensitive quotes in UTF-8 files. Their paths are relative to `environment/materials/` and `p2b/failed_output/`, respectively.

```yaml
- id: invoice
  statement: Flag missing invoices or ask for the absent document.
  basis: org_convention
  source_anchor: {file: policy.md, quote: "Each receipt needs an invoice."}
  defect_anchor: {file: output.md, quote: "Approve the missing invoice."}
  method: judged
  check: null
  weight: 1
  clarifiable: true
  version: 1
  validated: false
```

Use `module.py:check` for deterministic criteria. The trusted Python module belongs in `p2b/checks/`. An empty rubric is a draft. Its creation does not stop the authoring timer.

```sh
p2b author audit-transcript task interview.local.txt --json
p2b author reveal task
p2b author context task --plan
p2b author context task --json
p2b pack validate task --json
```

For both source types, save the draft criteria, instruction and interview notes before auditing. Optionally supply `--session-id B --author-session-id A` with actual, distinct session identifiers. The local ledger keeps only their hashes. Leave them absent if unknown. The identifiers are caller declarations.

A successful audit before reveal writes [`p2b/pre-reveal.json`](../schemas/pre-reveal.json) containing the task identity, timestamp, evidence fingerprint, transcript digest and individual criterion digests. Keep its `pre_reveal_sha256` separately if a reviewer needs a prior reference. If the material, task, draft or interview notes change, the old receipt cannot open the candidate. Old revealed packs remain readable. A later audit cannot establish that an earlier blind interview happened. These are local consistency checks. The machine clock, session identity and interview origin have no independent attestation.

The audit accepts a plain UTF-8 export of the pre-reveal conversation or a Codex rollout JSONL file. Pass `--format text` or `--format jsonl` to override filename detection. For JSONL, nested message/tool strings are examined. Timestamps with UTC offsets at or after the ledger's reveal time are skipped. Undated rows are included. Export the interview before reveal when using plain text.

The audit compares exact line and identifier fingerprints from the frozen candidate after excluding shared evidence. New packs also check candidate-only lines of at least eight characters embedded intact within a longer line. A prefix hash narrows the search locally. Only an exact match of the full original line triggers this additional check. A match records `contaminated` and returns a nonzero exit status. The ledger keeps counts, the transcript digest, and timestamps. Paraphrases, short excerpts, undisclosed tool reads and incomplete records limit what a clean audit establishes. Keep the transcript private.

新建题包还能识别夹在长句中的终稿独有整行（至少 8 个字符）。先用前缀指纹定位，再核对整行指纹。只命中前缀不会阻断。旧包沿用原有整行和标识符检查。改述、跨行拆分或未记录的内容仍可能漏检。

After a match, reveal and scoring stop. Before reveal, repeat the interview in a fresh session and audit its actual transcript. After reveal, start again from the original slice. `no_comparable_fragments` means no candidate-specific fragments were available for comparison. A pack without an audit reports `not_audited`.

For new local recordings, add the `prompt_sha256` from each `verify --plan --judge fake --json` request to its recorded decision. This binds the normalized deliverables, criterion version, wording and excerpts. Existing unbound recordings remain usable for their original criterion revision. A mismatched recording produces `undecidable` with `stale_recording`; review the updated inputs before recording a new decision.

The working source reference lives beside the task in an ignored `.*.local.source.json` file. Keep the original slice until reveal. If the source or task moves, pass `--slice PATH` to reveal. Reveal preserves the original candidate in `solution/candidate/` and makes a working copy in `p2b/samples/should_pass/`. The expert can correct the working copy after reviewing it. Author context identifies the original by its frozen digest even when the two copies diverge. For older packs with just a passing sample, keep the original under `solution/candidate/` before editing the sample.

Context writes to stdout. The receiving Agent and its model provider depend on the program the author uses to read that output. The plan lists the instruction, exact Episode excerpt file, material index and failed outputs, plus the candidate after reveal. Material index entries contain names and hashes. Session B can quote the text embedded by A's explicit material disclosure.

Edit post-reveal criteria with the expert's explicit `basis_available_at_t0` choice. Validation marks changes against the reveal snapshot and checks revisions against the last successful validation. It calculates eligibility and work time in seconds and preserves the initial validation timestamp. The authoring ledger accompanies the pack when it moves. Give a changed material snapshot its own source slice. The named pack files, including the ledger, are ordinary author-owned local data.

The generated structure follows the Harbor directory layout. The verifier script expects a `p2b` executable and a frozen pack at `P2B_TASK_DIR` (default `/tests/task`), and assesses `P2B_ARTIFACT_DIR` (default `/app/artifacts`). Supply the verifier dependencies and task files when configuring a supported Harbor environment. Keep hidden scoring and solution data outside the agent environment. [Harbor task format](https://docs.harborframework.com/tasks/overview) · [Verifier file visibility](https://docs.harborframework.com/tasks/verifier)

## Collect independent correct answers

Ask the expert to write a second acceptable solution, or ask a model from a different vendor using only the instruction and original materials. Record the source under `p2b/samples/origins.json`. The sample folder name is its identifier. The `kind` describes the role. The four standard names work without metadata and default to `author_agent`. More samples can have distinct names and share a kind.

```json
{
  "author_models": ["gemini-pro-orchestrator"],
  "samples": {
    "another_layout": {
      "kind": "alt_correct",
      "origin": "expert_written"
    }
  }
}
```

For an independently generated answer, set `origin` to `independent_model` and include both `model` and `vendor`. List all authoring models, and use `author_vendors` for known contributors whose precise historical model ID is unavailable. An optional `artifact_sha256` binds the declaration to a specific document set. The identifier uses the canonical SHA-256 of the mapping from relative filenames to file digests. Vendor checks use the same model registry as live evaluation. An unknown or overlapping vendor leaves independence unestablished. A pack without an independently sourced alternative receives a warning and retains its scoring eligibility. The source attribution is an author declaration. [Provenance schema](../schemas/sample-origins.json)

## Exercise both sides of a criterion

For an audited model generation, optional `generated_for_revision`, `prompt_sha256` and `model_sha256` identify the source task, prompt bytes and model weights. Preserve an unedited submission when a model exposes a checker defect. A correct printed total can hide an incorrect row, for example. Assign the sample's kind after independently checking its contents. [Qwen counterexample](../examples/travel-expense/task-adjacent/p2b/samples/inconsistent_total/review.md)

Run `p2b pack validate TASK` to freeze the prepared rubric. Then run the explicit sample checks. The plan identifies the information each judge call would receive.

```sh
p2b pack calibrate TASK --judge fake --plan
p2b pack calibrate TASK --judge fake
p2b pack calibrate TASK --adjacent-task VARIANT --adjacent-side inside --judge fake
```

Use `--trust-checks` after reviewing an external pack's scripts. Use `--judge HARNESS:MODEL` to request live grading. Local recordings use `--judge fake`. With no selected judge, the deterministic checks run and judged items are unresolved. The adjacent pack must be a different task in the same family with matching criterion definitions. The inside option checks its `should_pass` document and the outside option checks its `should_fail` document. The tool records the variant revision and artifact digest at assessment time. Explicitly repeat calibration when a variant changes.

Each observation in `p2b/boundary.json` comes from a verification call. A passing example exercises the inside of a criterion it satisfies. A failing example exercises the outside of a criterion it violates. A deliberately bad answer can therefore expose an arithmetic error while leaving a presentation preference untested outside its boundary. Unresolved results and unexpected rejections of positive samples remain visible. These examples help debug the rubric. Independent blind labels are still needed to establish judge reliability. A change to the frozen task, recorded decisions or sample files invalidates the stored summary. New runs retain a copy of the evidence available when the run began. [Boundary schema](../schemas/boundary.json)

## Family exposure history

Keep private task definitions in `bench/`, run evidence in `runs/`, and the expert's disclosure ledger in `usage-history/`. A family ledger records the recipients, purpose, known training or tuning use, any exclusive period and the authorized organizations. The schema's `usage_history` field allows a pack to carry a snapshot of that ledger when it is handed over. Editing these fields leaves the scoring revision unchanged. M1 provides the metadata and local storage convention; the expert records disclosures and resolves any licenses. Exclude a family from independent evaluation of a system that used it for training or tuning.
